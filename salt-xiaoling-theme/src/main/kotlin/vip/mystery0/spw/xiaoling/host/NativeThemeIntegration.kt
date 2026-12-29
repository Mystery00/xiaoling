@file:OptIn(com.xuncorp.spw.workshop.api.UnstableSpwWorkshopApi::class, androidx.compose.runtime.InternalComposeApi::class)

package vip.mystery0.spw.xiaoling.host

import androidx.compose.foundation.Canvas
import androidx.compose.ui.graphics.painter.BitmapPainter
import androidx.compose.ui.draw.paint
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.runtime.*
import androidx.compose.runtime.snapshots.Snapshot
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Paint
import androidx.compose.ui.graphics.Canvas as PixelCanvas
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.graphics.drawscope.clipRect
import kotlin.math.roundToInt
import androidx.compose.ui.zIndex
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.graphics.FilterQuality
import androidx.compose.ui.graphics.painter.Painter
import androidx.compose.ui.graphics.drawscope.DrawScope
import androidx.compose.ui.graphics.toComposeImageBitmap
import androidx.compose.ui.layout.Layout
import androidx.compose.ui.layout.onPlaced
import androidx.compose.ui.node.DrawModifierNode
import androidx.compose.ui.node.invalidateDraw
import androidx.compose.ui.unit.IntOffset
import androidx.compose.ui.unit.IntSize
import com.xuncorp.spw.workshop.api.WorkshopApi
import com.xuncorp.spw.workshop.api.hook.ComposableHook
import com.xuncorp.spw.workshop.api.hook.UiHookCall
import java.lang.reflect.Method
import java.lang.reflect.ParameterizedType
import java.lang.reflect.Modifier as JModifier

/** 在原生页面底层绘制背景，并局部替换侧栏图像节点。 */
class NativeThemeIntegration private constructor(
    private val backgrounds: Map<Boolean, ImageBitmap>,
    private val catalog: NativeIconCatalog,
    private val mode: ThemeMode?,
    private val binding: Binding,
    private val palette: NativePaletteBinding?,
    private val health: HookHealth,
    private val skinTargets: List<NativeSkinTargets.Target>,
    private val atlas: ImageBitmap,
    private val drawHooks: NativeSkinDrawHooks?,
    private val transport: NativeTransport?,
    private val uiIcons: NativeUiIcons?,
    private val coverState: NativePlayerCover?,
    private val peek: ImageBitmap
) : AutoCloseable {
    private var active by mutableStateOf(true)
    enum class Artwork(val label: String, val opacity: Float) {
        LISTEN("原画", 1f), QUIET("柔和", .32f), HIDDEN("纯色", 0f)
    }
    var artwork by mutableStateOf(Artwork.LISTEN)
    internal val backgroundResolved get() = binding.background != null && mode != null
    val hasBackground get() = health.registered(Part.BACKDROP)
    internal fun syncHealth() {
        if (uiIcons?.degraded == true) health.issue(Part.ICONS, "部分画笔不可用")
        if (drawHooks?.degraded == true) health.issue(Part.DRAW, "部分绘制入口不可用")
    }

    // 窄窗将人物限定在右侧，超宽屏向左渐隐。保留完整发梢，避开中央空状态和顶部工具栏。
    @Composable
    private fun backdrop(dark: Boolean) {
        Canvas(Modifier.fillMaxSize().zIndex(-100f)) {
            drawBackdrop(this, dark, false)
            if (artwork != Artwork.HIDDEN) health.hit(Part.BACKDROP)
        }
    }

    fun drawBackdrop(scope: DrawScope, dark: Boolean, overlay: Boolean) = with(scope) {
        val picture = backgrounds.getValue(dark)
        val base = if (dark) Color(0xFF101A2B) else Color(0xFFF6F9F6)
        val clear = base.copy(alpha = 0f)
        val opacity = artwork.opacity * if (overlay) .18f else 1f
        drawRect(base)
        if (opacity <= 0f || size.minDimension < 1f) return@with
        val ratio = picture.width.toFloat() / picture.height
        val width = minOf(size.height * ratio, size.width * (if (overlay) 1.22f else .93f)).roundToInt().coerceAtLeast(1)
        val height = (width / ratio).roundToInt().coerceAtLeast(1)
        val x = size.width.roundToInt() - width
        val y = ((size.height - height) * .60f).roundToInt()
        clipRect {
            drawImage(picture, dstOffset = IntOffset(x, y), dstSize = IntSize(width, height),
                alpha = opacity, filterQuality = FilterQuality.Low)
            if (x > 0) drawRect(Brush.horizontalGradient(listOf(base, clear), x.toFloat(), x + .30f * width))
            drawRect(Brush.verticalGradient(0f to base, .10f to clear, .79f to clear, 1f to base,
                startY = y.toFloat(), endY = (y + height).toFloat()))
            if (overlay) return@clipRect
            // 侧栏底部刻出浅浅的唱片凹槽。作为背景绘制，不占用或拦截任何歌单行。
            val center = Offset(27f * density, size.height - 45f * density)
            val ink = NativeSkinNode.accent(dark)
            for (groove in 0..15) {
                val major = groove % 5 == 0
                drawCircle(ink.copy(alpha = (if (major) .14f else .065f) * opacity),
                    (46 + groove * 7) * density, center, style = Stroke(density * if (major) 1f else .75f))
            }
            drawCircle(ink.copy(alpha = .085f * opacity), 37 * density, center)
            drawCircle(NativeSkinNode.gold(dark).copy(alpha = .6f * opacity), 4 * density, center)
        }
    }
    private val handles = mutableListOf<AutoCloseable>()
    /** 仅替换已定位节点，保持原始固有尺寸，不更改布局或输入。 */
    internal class IconPainter(original: Painter, val bitmap: ImageBitmap, val index: Int, val zoom: Float = 1f) : Painter() {
        override val intrinsicSize: Size = original.intrinsicSize
        private var cached: ImageBitmap? = null

        // 宿主会剪裁超出槽位的像素。按实际槽位逐级缩小图集中的一格，避免一次缩小二十倍造成锯齿。
        private fun rasterize(side: Int): ImageBitmap {
            val left = bitmap.width * (index % 4) / 4
            val top = bitmap.height * (index / 4) / 2
            val right = bitmap.width * (index % 4 + 1) / 4
            val bottom = bitmap.height * (index / 4 + 1) / 2
            return downsample(bitmap, IntOffset(left, top), IntSize(right - left, bottom - top), IntSize(side, side))
        }
        override fun DrawScope.onDraw() {
            val side = (size.minDimension * zoom).roundToInt().coerceIn(1, 192)
            val tile = cached?.takeIf { it.width == side } ?: rasterize(side).also { cached = it }
            drawImage(tile, topLeft = Offset((size.width - side) / 2, (size.height - side) / 2))
        }
    }

    private class NodePatch(val node: DrawModifierNode, val field: java.lang.reflect.Field,
                            val original: Painter, val replacement: Painter) {
        fun refresh(): Boolean {
            if (!node.node.isAttached) return false
            val current = field.get(node)
            if (current === replacement) return true
            if (current != original) return false
            field.set(node, replacement)
            node.invalidateDraw()
            return true
        }
        fun restore() {
            if (field.get(node) === replacement) {
                field.set(node, original)
                if (node.node.isAttached) node.invalidateDraw()
            }
        }
    }

    private fun uiGetter(target: Any, base: String): Any? =
        NativeSkinComposeApi.method(target.javaClass, base).invoke(target)

    private fun patchPreviousImage(coordinates: Any, painter: Painter, image: ImageBitmap, index: Int): NodePatch? {
        val marker = coordinates.javaClass.getMethod("getLayoutNode").invoke(coordinates) ?: return null
        val parent = uiGetter(marker, "getParent") ?: return null
        val children = uiGetter(parent, "getChildren") as List<*>
        val markerIndex = children.indexOfFirst { it === marker }
        if (markerIndex < 1) return null
        val previous = children[markerIndex - 1] ?: return null
        val nodes = uiGetter(previous, "getNodes") ?: return null
        var node = uiGetter(nodes, "getHead")
        while (node != null) {
            val field = painterField
            if (field.declaringClass.isInstance(node)) {
                val original = field.get(node) as Painter
                if (original != painter) return null
                val replacement = IconPainter(original, image, index)
                field.set(node, replacement)
                (node as DrawModifierNode).invalidateDraw()
                return NodePatch(node, field, original, replacement)
            }
            node = uiGetter(node, "getChild")
        }
        return null
    }

    override fun close() {
        Snapshot.global { Snapshot.withMutableSnapshot { active = false } }
        var failure: Throwable? = null
        handles.toList().asReversed().forEach {
            try { it.close(); handles.remove(it) } catch (error: Throwable) {
                if (failure == null) failure = error else failure.addSuppressed(error)
            }
        }
        failure?.let { throw it }
    }

    data class Target(val method: Method, val caller: Class<*>) {
        val parameters get() = method.parameterTypes.takeWhile { it != Composer::class.java }.map { it.name }
    }
    data class Binding(val background: Target?, val icon: Target?)
    companion object {
        /** 先逐级减半再落到目标尺寸，避免宿主在没有多级纹理时丢失细线和透明边缘。 */
        internal fun downsample(bitmap: ImageBitmap, start: IntOffset, area: IntSize, dest: IntSize): ImageBitmap {
            require(dest.width > 0 && dest.height > 0)
            var source = bitmap
            var origin = start
            var bounds = area
            val paint = Paint().apply { filterQuality = FilterQuality.Low }
            var step = 1
            while (dest.width * step * 2 < area.width && dest.height * step * 2 < area.height) step *= 2
            while (step >= 1) {
                val size = IntSize(dest.width * step, dest.height * step)
                val target = ImageBitmap(size.width, size.height)
                PixelCanvas(target).drawImageRect(source, origin, bounds, IntOffset.Zero, size, paint)
                source = target
                origin = IntOffset.Zero
                bounds = size
                step /= 2
            }
            return source
        }

        private fun background(reflection: HostReflection): Target {
            val main = reflection.typesWithMetadata("MainSurface", "MainSurfaceContent").single()
            val chrome = reflection.type("com.xuncorp.voxzen.ui.player.PlaybackChromeVisibilityState")
            val video = reflection.type("com.xuncorp.voxzen.ui.player.video.MusicVideoPlaybackUiState")
            val surface = main.declaredMethods.single { method ->
                val params = method.parameterTypes.toList()
                val before = params.takeWhile { it != Composer::class.java }
                JModifier.isPublic(method.modifiers) && JModifier.isStatic(method.modifiers) &&
                    method.returnType == Void.TYPE && before.count { it == chrome } == 1 &&
                    before.count { it == video } == 1 && Boolean::class.javaPrimitiveType in before &&
                    params.size > before.size + 1 && params.drop(before.size + 1).all { it == Int::class.javaPrimitiveType }
            }
            val caller = reflection.externalCallSites(surface).single()
            check(caller.count() == 1) { "Ambiguous main surface caller" }
            return Target(surface, Class.forName(caller.caller(), false, main.classLoader))
        }

        private fun sidebar(reflection: HostReflection): Target {
            val sidebar = reflection.typesWithMetadata("Sidebar", "SidebarRouteItem", "SidebarPlaylistItem").single()
            val calls = reflection.classFile(sidebar).methods().flatMap { it.instructions() }.filter {
                val ref = it.member()
                it.opcode() == 184 && ref != null && ref.owner().startsWith("androidx/compose/foundation/") &&
                    ref.descriptor().startsWith("(Landroidx/compose/ui/graphics/painter/Painter;Ljava/lang/String;") &&
                    ref.descriptor().contains("Landroidx/compose/runtime/Composer;")
            }
            val image = reflection.referencedMethod(calls.single().member())
            check(image.returnType == Void.TYPE && image.parameterTypes.first() == Painter::class.java)
            return Target(image, sidebar)
        }

        private val ICON_RESOURCES = linkedMapOf(
            "ic_track" to "songs", "ic_genre" to "genres", "ic_album" to "albums",
            "ic_artist" to "artists", "ic_nav_folder" to "folders", "ic_media_source" to "library",
            "ic_settings" to "settings", "ic_nav_playlist" to "playlist"
        )
        private const val HOST_RESOURCES = "composeResources/voxzen.composeapp.generated.resources/drawable/"

        private fun decode(bytes: ByteArray): ImageBitmap =
            org.jetbrains.skia.Image.makeFromEncoded(bytes).toComposeImageBitmap()

        private fun fingerprint(bitmap: ImageBitmap): NativeIconCatalog.Fingerprint {
            val pixels = IntArray(bitmap.width * bitmap.height)
            bitmap.readPixels(pixels)
            return NativeIconCatalog.Fingerprint(bitmap.width, bitmap.height, pixels)
        }

        // 直接从独立的 Compose 样本识别画笔与位图字段，不依赖内部字段名。
        private val painterField by lazy {
            val image = BitmapPainter(ImageBitmap(3, 2))
            val node = NativeDrawSample.node(Modifier.paint(image))
            NativeDrawSample.field(node, Painter::class.java, image)
        }
        private val bitmapField by lazy {
            val image = ImageBitmap(2, 3)
            NativeDrawSample.field(BitmapPainter(image), ImageBitmap::class.java, image)
        }
        private fun hostPainterImage(painter: Painter): ImageBitmap? =
            if (painter is BitmapPainter) bitmapField.get(painter) as? ImageBitmap else null

        private class ThemeMode(val local: ProvidableCompositionLocal<Any?>, val isDark: Method,
            val dynamic: ProvidableCompositionLocal<Any?>?, val sidebar: ProvidableCompositionLocal<Any?>?,
            val sidebarColor: Method?)

        @Suppress("UNCHECKED_CAST")
        private fun discoverMode(reflection: HostReflection, health: HookHealth): ThemeMode {
            val configs = reflection.type("com.moriafly.salt.ui.SaltConfigs")
            val theme = reflection.typesWithMetadata("SaltTheme", "LocalSaltConfigs").single()
            fun findLocal(owner: Class<*>, type: Class<*>) = owner.declaredFields.single { f ->
                ProvidableCompositionLocal::class.java.isAssignableFrom(f.type) &&
                    (f.genericType as? ParameterizedType)?.actualTypeArguments?.singleOrNull() == type
            }.apply { isAccessible = true }.get(null) as ProvidableCompositionLocal<Any?>
            val isDark = configs.declaredMethods.single { !JModifier.isStatic(it.modifiers) &&
                it.parameterCount == 0 && it.returnType == Boolean::class.javaPrimitiveType }
                .apply { isAccessible = true }
            val dynamic = optionalBinding { findLocal(theme, reflection.type("com.moriafly.salt.ui.SaltDynamicColors")) }
            val sidebar = health.attempt(Part.SIDEBAR, "选中样式沿用原生") {
                val type = reflection.type("com.xuncorp.voxzen.ui.main.sidebar.SidebarItemStyle")
                val owner = reflection.typesWithMetadata("LocalSidebarItemStyle", "SidebarItemLayout").single()
                val color = type.declaredMethods.single {
                    it.parameterTypes.toList() == listOf(Boolean::class.javaPrimitiveType, Boolean::class.javaPrimitiveType) &&
                        it.returnType == Long::class.javaPrimitiveType
                }.apply { isAccessible = true }
                findLocal(owner, type) to color
            }
            return ThemeMode(findLocal(theme, configs), isDark, dynamic, sidebar?.first, sidebar?.second)
        }

        internal fun prepare(loader: ClassLoader, host: HostReflection, palette: NativePaletteBinding?,
                             health: HookHealth): NativeThemeIntegration {
            fun asset(name: String) = decode(requireNotNull(
                NativeThemeIntegration::class.java.getResourceAsStream("/art/$name.png")) { "Missing asset: $name" }
                .use { it.readBytes() })
            val mode = health.attempt(Part.BACKDROP, "无法确认深浅色") { discoverMode(host, health) }
            val background = health.attempt(Part.BACKDROP, "主界面入口不唯一或缺失") { background(host) }
            if (background != null) health.matched(Part.BACKDROP)
            val sidebar = health.attempt(Part.SIDEBAR, "侧栏图片入口不兼容") { sidebar(host) }
            if (sidebar != null) health.matched(Part.SIDEBAR)
            val backgrounds = mapOf(false to asset("background-light"), true to asset("background-dark"))
            val entries = ICON_RESOURCES.mapNotNull { (resource, key) ->
                optionalBinding {
                    val bytes = loader.getResourceAsStream("$HOST_RESOURCES$resource.png")?.use { it.readBytes() }
                    fingerprint(decode(requireNotNull(bytes))) to key
                }
            }.groupBy { it.first }.values.mapNotNull { it.singleOrNull() }
            if (entries.size != ICON_RESOURCES.size) health.issue(Part.SIDEBAR, "可识别 ${entries.size} / ${ICON_RESOURCES.size} 个图标")
            val catalog = NativeIconCatalog(entries)
            val skin = health.attempt(Part.CONTROLS, "控件结构不兼容") { NativeSkinTargets.discover(host) }.orEmpty()
            val cover = health.attempt(Part.COVER, "封面布局或参数不兼容") {
                NativePlayerCover.discover(host, skin.single { it.kind == NativeSkinKind.JACKET }.method.declaringClass)
            }
            if (cover != null) health.matched(Part.COVER)
            for (part in listOf(Part.CONTROLS, Part.PLAYER)) {
                val items = skin.filter { it.part() == part }
                health.matched(part, items.size)
                if (part == Part.CONTROLS) {
                    val missing = expectedControls.filterKeys { kind -> items.none { it.kind == kind } }
                    if (missing.isNotEmpty()) health.issue(part, "缺少" + missing.values.joinToString("、"))
                }
            }
            val controls = asset("transport-atlas")
            val audio = asset("audio-atlas")
            val transport = health.attempt(Part.TRANSPORT, "无法确认播放按钮") {
                NativeTransport.prepare(loader, host, controls, audio)
            }
            if (transport != null) {
                health.matched(Part.TRANSPORT)
                if (transport.resourceCount < 9) health.issue(Part.TRANSPORT, "可识别 ${transport.resourceCount} / 9 个资源")
                if (transport.volumeAvailable) health.matched(Part.VOLUME)
                else health.issue(Part.VOLUME, "无法确认音量读取入口")
                if (transport.outputArtworkAvailable) health.matched(Part.OUTPUT)
                else health.issue(Part.OUTPUT, "缺少输出图标资源")
                if (transport.outputArtworkAvailable && !transport.outputAvailable) health.issue(Part.OUTPUT, "沿用通用输出图标")
            }
            val ui = health.attempt(Part.ICONS, "通用画笔不兼容") {
                NativeUiIcons(loader, asset("tools-atlas"), asset("settings-atlas"),
                    asset("extra-atlas"), controls, audio).also { check(it.available) }
            }
            if (ui != null) health.matched(Part.ICONS)
            val drawing = health.attempt(Part.DRAW, "绘制节点不兼容") {
                NativeSkinDrawHooks.prepare(loader, host).also { check(it.available) }
            }
            if (drawing != null) {
                health.matched(Part.DRAW)
                if (!drawing.seekAvailable) health.issue(Part.DRAW, "进度条保留原样")
            }
            return NativeThemeIntegration(backgrounds, catalog, mode, Binding(background,
                sidebar.takeIf { entries.isNotEmpty() }), palette, health, skin, asset("icon-atlas"), drawing,
                transport, ui, cover, asset("cover-peek"))
        }

        internal val expectedControls = mapOf(NativeSkinKind.PANEL to "卡片", NativeSkinKind.BUTTON to "按钮",
            NativeSkinKind.SWITCH to "开关", NativeSkinKind.SLIDER to "滑块", NativeSkinKind.ROW to "曲目",
            NativeSkinKind.POPUP to "浮层", NativeSkinKind.EMPTY to "空页", NativeSkinKind.COVER to "封面",
            NativeSkinKind.LOADING to "加载")
        private fun NativeSkinTargets.Target.part() = when (kind) {
            NativeSkinKind.JACKET -> Part.COVER
            NativeSkinKind.PLAYER -> Part.PLAYER
            else -> Part.CONTROLS
        }
    }

    @Composable private fun readDark(): Boolean? {
        val mode = mode ?: return null
        val config = mode.local.current ?: return null
        return health.attempt(Part.BACKDROP, "外观状态读取失败") { mode.isDark.invoke(config) as Boolean }
            ?.also { health.dark = it }
    }

    private fun register(part: Part, install: () -> AutoCloseable) {
        val handle = health.attempt(part, "注册失败，保留原样", install) ?: return
        handles += handle
        health.installed(part)
    }

    internal fun install(host: HostReflection) {
        val session = this
        if (backgroundResolved) register(Part.BACKDROP) {
            val bg = checkNotNull(binding.background)
            WorkshopApi.hookRegistrar.afterComposable(bg.method.declaringClass.name,
                bg.method.name, bg.caller.name, bg.parameters, 50, object : ComposableHook() {
                    @Composable override fun Content(call: UiHookCall) {
                        if (!session.active) return
                        val dark = session.readDark() ?: return
                        val dynamic = session.mode?.dynamic?.current
                        val palette = session.palette
                        if (dynamic != null && palette != null && health.registered(Part.COLORS)) health.attempt(Part.COLORS, "刷新色板失败") {
                            (if (dark) palette.darkGetter else palette.lightGetter).invoke(dynamic)
                        }
                        session.backdrop(dark)
                    }
                })
        }
        binding.icon?.let { icon -> register(Part.SIDEBAR) { sidebarHook(icon) } }
        val bridgeReady = optionalBinding { NativeSkinBridge.virtualNode() } != null
        if (bridgeReady) {
            transport?.let { controls ->
                register(Part.TRANSPORT) {
                    val handle = controls.install({ symbol ->
                        health.hit(when (symbol) {
                            NativeTransport.Symbol.VOLUME -> Part.VOLUME
                            NativeTransport.Symbol.AUDIO_ENGINE -> Part.OUTPUT
                            else -> Part.TRANSPORT
                        })
                    }) { session.active }
                    if (controls.volumeAvailable) health.installed(Part.VOLUME)
                    if (controls.outputArtworkAvailable) health.installed(Part.OUTPUT)
                    handle
                }
            }
            register(Part.CAPTION) {
                val caption = NativeCaption.discover(host)
                health.matched(Part.CAPTION)
                NativeCaption.install(caption, { health.hit(Part.CAPTION) }) { session.active }
            }
        } else for (part in listOf(Part.TRANSPORT, Part.CAPTION, Part.CONTROLS, Part.PLAYER)) {
            health.issue(part, "控件节点不兼容")
        }
        uiIcons?.let { ui -> register(Part.ICONS) {
            ui.install({ health.hit(Part.ICONS) }) { session.active }
        } }
        for (target in skinTargets) {
            if (target.kind == NativeSkinKind.JACKET && coverState == null) continue
            if (target.kind != NativeSkinKind.JACKET && !bridgeReady) continue
            register(target.part()) { skinHook(target) }
        }
        drawHooks?.let { draw -> register(Part.DRAW) {
            draw.install({ health.hit(Part.DRAW) }) { scope, dark -> session.drawBackdrop(scope, dark, true) }
        } }
        syncHealth()
    }

    private fun sidebarHook(icon: Target): AutoCloseable {
        val session = this
        return WorkshopApi.hookRegistrar.afterComposable(icon.method.declaringClass.name,
            icon.method.name, icon.caller.name, icon.parameters, 50, object : ComposableHook() {
            @Composable override fun Content(call: UiHookCall) {
                if (!session.active) return
                val painter = call.arguments.firstOrNull() as? Painter ?: return
                val key = remember(painter) {
                    health.attempt(Part.SIDEBAR, "图片节点不兼容") {
                        hostPainterImage(painter)?.let { session.catalog.resolve(fingerprint(it)) }
                    }
                } ?: return
                val bitmap = session.atlas
                val index = ICON_RESOURCES.values.indexOf(key)
                val patches = remember(painter) { mutableListOf<NodePatch>() }
                val navigation = remember(painter) { NativeSkinBridge.Patch() }
                val dark = readDark() ?: false
                val sidebar = mode?.sidebar?.current
                val color = mode?.sidebarColor
                val selectedColors = if (color == null || sidebar == null) emptySet() else
                    health.attempt(Part.SIDEBAR, "无法读取选中颜色") {
                        setOf(color.invoke(sidebar, true, false) as Long,
                            color.invoke(sidebar, true, true) as Long)
                    }.orEmpty()
                val navigationStyle = NativeSkinStyle(NativeSkinKind.NAV, dark,
                    selectedBackgrounds = selectedColors)
                val anchor = remember { arrayOfNulls<androidx.compose.ui.layout.LayoutCoordinates>(1) }
                fun bind(coordinates: androidx.compose.ui.layout.LayoutCoordinates) {
                    if (!coordinates.isAttached) return
                    health.attempt(Part.SIDEBAR, "侧栏节点更新失败") {
                        patches.removeAll { patch ->
                            if (patch.refresh()) false else { patch.restore(); true }
                        }
                        if (patches.isEmpty()) {
                            session.patchPreviousImage(coordinates, painter, bitmap, index)?.let {
                                patches.add(it)
                                health.hit(Part.SIDEBAR)
                            }
                        }
                    }
                    health.attempt(Part.SIDEBAR, "菜单装饰不兼容") {
                        navigation.bind(NativeSkinBridge.navigationAncestor(coordinates), navigationStyle)
                    }
                }
                SideEffect { anchor[0]?.let(::bind) }
                DisposableEffect(painter) {
                    onDispose { navigation.restore(); patches.asReversed().forEach { it.restore() }; patches.clear() }
                }
                // 无尺寸、无绘制、无输入的定位标记，与原生 Image 同属原来的图标 Box。
                Layout(content = {}, modifier = Modifier.onPlaced { coordinates ->
                    anchor[0] = coordinates
                    bind(coordinates)
                }) { _, _ -> layout(0, 0) {} }
            }
        })
    }

    private fun skinHook(target: NativeSkinTargets.Target): AutoCloseable {
        val session = this
        return WorkshopApi.hookRegistrar.afterComposable(target.method.declaringClass.name,
            target.method.name, target.caller, target.parameters, 40, object : ComposableHook() {
            @Composable override fun Content(call: UiHookCall) {
                if (!session.active) return
                val args = call.arguments
                if (target.kind == NativeSkinKind.JACKET) {
                    val enabled = target.coverArgs.getValue("enabled")
                    val lyrics = target.coverArgs.getValue("isLyricsVisible")
                    if (args.getOrNull(enabled) == true && session.artwork != Artwork.HIDDEN)
                        session.coverState?.Content(session.peek, args.getOrNull(lyrics) == true, health)
                    return
                }
                val dark = session.readDark() ?: false
                val selected = when (target.kind) {
                    NativeSkinKind.SWITCH -> args.firstOrNull() == true
                    NativeSkinKind.NAV -> args.getOrNull(1) == true
                    else -> false
                }
                // 默认参数掩码不进入 UiHookCall，禁用状态从实际节点读取。
                val enabled = true
                val fraction = if (target.kind == NativeSkinKind.SLIDER) {
                    val value = args.firstOrNull() as? Float ?: 0f
                    @Suppress("UNCHECKED_CAST")
                    val range = args.filterIsInstance<ClosedFloatingPointRange<*>>().singleOrNull() as? ClosedFloatingPointRange<Float>
                    if (range != null && range.endInclusive > range.start)
                        (value - range.start) / (range.endInclusive - range.start) else value.coerceIn(0f, 1f)
                } else 0f

                NativeSkinAnchor(NativeSkinStyle(target.kind, dark, selected, enabled, fraction,
                    when {
                        target.kind == NativeSkinKind.EMPTY && session.artwork != Artwork.LISTEN -> session.atlas
                        else -> null
                    },
                    emptySet()), onBound = { health.hit(target.part()) },
                    onFailure = { health.issue(target.part(), "部分控件无法绑定", it) })
            }
        })
    }
}
