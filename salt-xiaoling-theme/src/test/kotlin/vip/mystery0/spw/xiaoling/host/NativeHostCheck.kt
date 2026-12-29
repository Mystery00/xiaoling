@file:OptIn(androidx.compose.ui.ExperimentalComposeUiApi::class)

package vip.mystery0.spw.xiaoling.host

import androidx.compose.foundation.Image
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.ui.graphics.Color
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.size
import androidx.compose.ui.ImageComposeScene
import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.graphics.painter.BitmapPainter
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.graphics.vector.rememberVectorPainter
import androidx.compose.ui.unit.Density
import androidx.compose.runtime.mutableStateOf
import vip.mystery0.spw.xiaoling.host.NativeTransport.Symbol
import androidx.compose.ui.graphics.toComposeImageBitmap
import androidx.compose.ui.layout.LayoutCoordinates
import androidx.compose.ui.layout.onPlaced
import androidx.compose.ui.unit.dp
import java.lang.reflect.Modifier
import java.nio.file.Path
import vip.mystery0.spw.xiaoling.XiaolingPlugin

/**
 * 以本地 SPW 归档为运行时，在独立 JVM 验证实际绑定。只操作临时色板，不启动播放器或注册 Hook。
 * 运行时类路径需包含编译后的主类、测试类、主题资源、宿主归档及对应的 Skiko 本机库。
 */
object NativeHostCheck {
    private fun Any.field(name: String): Any? =
        javaClass.getDeclaredField(name).apply { isAccessible = true }.get(this)

    /** 复现侧栏的图片与零尺寸标记，在宿主真实绘制节点上检查切换图标及还原。 */
    private fun checkSidebar(theme: NativeThemeIntegration, side: Int) {
        val resource = "/composeResources/voxzen.composeapp.generated.resources/drawable/ic_track.png"
        val bytes = requireNotNull(theme.javaClass.getResourceAsStream(resource)).use { it.readBytes() }
        val original = BitmapPainter(org.jetbrains.skia.Image.makeFromEncoded(bytes).toComposeImageBitmap())
        var anchor: LayoutCoordinates? = null
        val scene = ImageComposeScene(side, side) {
            Box {
                Image(original, null, androidx.compose.ui.Modifier.size(side.dp))
                Box(androidx.compose.ui.Modifier.size(0.dp).onPlaced { anchor = it })
            }
        }
        fun frame() = IntArray(side * side).also { scene.render().toComposeImageBitmap().readPixels(it) }
        try {
            val baseline = frame()
            val bind = theme.javaClass.declaredMethods.single { it.name == "patchPreviousImage" }
                .apply { isAccessible = true }
            val atlas = theme.field("atlas") as ImageBitmap
            val drawn = mutableListOf<IntArray>()
            repeat(8) { index ->
                val patch = checkNotNull(bind.invoke(theme, checkNotNull(anchor), original, atlas, index))
                val pixels = frame()
                check(!pixels.contentEquals(baseline) && pixels.any { it ushr 24 > 0 }) { "Missing icon $index" }
                check(drawn.none { it.contentEquals(pixels) }) { "Duplicate icon $index" }
                check(listOf(0, side - 1, side * (side - 1), side * side - 1).all { pixels[it] ushr 24 < 64 }) {
                    "Clipped icon corners at ${side}px, index $index"
                }
                drawn.add(pixels)
                patch.javaClass.getDeclaredMethod("restore").apply { isAccessible = true }.invoke(patch)
                check(frame().contentEquals(baseline)) { "Host sidebar image was not restored" }
            }
            println("PASS: eight distinct sidebar icons and pixel-exact restoration at ${side}px")
        } finally {
            scene.close()
        }
    }

    private fun checkTransport(theme: NativeThemeIntegration) {
        val loader = theme.javaClass.classLoader
        val transport = theme.field("transport") as? NativeTransport ?: error("Playback control binding missing")
        val atlas = transport.field("atlas") as ImageBitmap
        val audioAtlas = transport.field("audioAtlas") as ImageBitmap
        val audio = checkNotNull(transport.field("audio"))
        // 只验证绑定，不读取当前用户的设备、配置和音量。
        check(audio.field("volume") != null && audio.field("output") != null) { "Missing audio state binding" }
        for (key in listOf(Symbol.PLAY, Symbol.PAUSE, Symbol.PREVIOUS, Symbol.NEXT,
                Symbol.REPEAT, Symbol.MORE, Symbol.VOLUME, Symbol.AUDIO_ENGINE)) {
            check(transport.resolve(NativeTransport.reference(loader, key)) == key) { "Wrong host icon: $key" }
        }
        check(transport.resolve(BitmapPainter(ImageBitmap(16, 16))) == null)
        val queueXml = loader.getResourceAsStream("composeResources/voxzen.composeapp.generated.resources/drawable/ic_play_queue.xml")!!
            .use { it.readBytes() }
        val queue = loader.loadClass("org.jetbrains.compose.resources.ImageDecodersKt")
            .getMethod("decodeToImageVector", ByteArray::class.java, Density::class.java)
            .invoke(null, queueXml, Density(1f)) as ImageVector
        data class Control(val symbol: Symbol, val cell: Int = symbol.cell)
        val playback = Symbol.entries.filterNot { it.isAudio }.map { Control(it) }
        val volumes = listOf(0f, .25f, .5f, 1f).map { Control(Symbol.VOLUME, NativeTransport.volumeCell(it)) }
        val outputs = listOf("USB DAC" to "USB", "耳机" to "USB", "USB" to "Speakers",
            "Bluetooth Headphones" to "Headset").map { (name, device) ->
            Control(Symbol.AUDIO_ENGINE, NativeTransport.outputCell(name, device))
        }
        check(playback.size == 10 && (volumes + outputs).map { it.cell } == (0..7).toList())
        check(NativeTransport.volumeCell(Float.NaN) == -1 && NativeTransport.volumeCell(-1f) == -1)
        check(NativeTransport.outputCell("Headset", "Speakers") == 4)
        check(NativeTransport.outputCell("follow_system", "") == 4)
        check(NativeTransport.outputCell("蓝牙音箱", "") == 7)
        val groups = listOf(Symbol.PLAY to playback, Symbol.VOLUME to volumes, Symbol.AUDIO_ENGINE to outputs)
        for (side in listOf(16, 20, 24, 32)) {
            // 三类按钮共用同一份像素记录，防止第二套图集误读成第一套的同格图标。
            val seen = mutableListOf<IntArray>()
            for ((source, variants) in groups) {
                val original = NativeTransport.reference(loader, source)
                val state = mutableStateOf<Control?>(null)
                val scene = ImageComposeScene(side, side) {
                    val vector = rememberVectorPainter(queue)
                    check(transport.resolve(vector) == Symbol.QUEUE) { "Unknown queue icon" }
                    Box {
                        Image(original, null, androidx.compose.ui.Modifier.size(side.dp),
                            colorFilter = androidx.compose.ui.graphics.ColorFilter.tint(Color.Red))
                        state.value?.let { control ->
                            val sheet = if (control.symbol.isAudio) audioAtlas else atlas
                            NativeSkinAnchor(NativeSkinStyle(NativeSkinKind.TRANSPORT, false,
                                control = NativeTransport.ButtonArt(original, sheet, control.symbol, control.cell)))
                        }
                    }
                }
                fun pixels(): IntArray {
                    scene.render().close()
                    return scene.render().use { image ->
                        IntArray(side * side).also { image.toComposeImageBitmap().readPixels(it) }
                    }
                }
                try {
                    val first = pixels()
                    check(first.any { it ushr 24 > 127 }) { "Missing host artwork: $source" }
                    for (key in variants) {
                        state.value = key
                        val frame = pixels()
                        check(frame.any { (it ushr 24) > 127 && (it ushr 8 and 255) > 100 }) { "Tint persisted: $side $key" }
                        check(seen.none { it.contentEquals(frame) }) { "Duplicate control: $side $key" }
                        seen.add(frame)
                    }
                    state.value = null
                    check(pixels().contentEquals(first)) { "Native control not restored: $side $source" }
                } finally { scene.close() }
            }
            check(seen.size == 18)
        }
        println("PASS: ten playback and eight audio states, distinct pixels and restoration at 16/20/24/32px")
    }

    private fun checkBackdrop(theme: NativeThemeIntegration) {
        for (dark in listOf(false, true)) {
            for ((w, h) in listOf(720 to 760, 1080 to 878, 1680 to 720)) {
                fun pixels(underlay: Color, overlay: Boolean): IntArray {
                    val scene = ImageComposeScene(w, h) {
                        Canvas(androidx.compose.ui.Modifier.fillMaxSize()) {
                            drawRect(underlay)
                            theme.drawBackdrop(this, dark, overlay)
                        }
                    }
                    return try {
                        IntArray(w * h).also { scene.render().toComposeImageBitmap().readPixels(it) }
                    } finally { scene.close() }
                }
                theme.artwork = NativeThemeIntegration.Artwork.LISTEN
                val layer = pixels(Color.Black, true)
                check(layer.contentEquals(pixels(Color.White, true))) { "Page background leaked lower content" }
                val original = pixels(Color.Black, false)
                theme.artwork = NativeThemeIntegration.Artwork.QUIET
                val quiet = pixels(Color.Black, false)
                theme.artwork = NativeThemeIntegration.Artwork.HIDDEN
                val plain = pixels(Color.Black, false)
                check(plain.all { it == plain[0] }) { "Hidden mode was not a solid color" }
                check(!original.contentEquals(quiet) && !quiet.contentEquals(plain))
            }
        }
        theme.artwork = NativeThemeIntegration.Artwork.LISTEN
        println("PASS: day and night artwork, three strengths, opaque overlay and three window sizes")
    }

    @JvmStatic fun main(args: Array<String>) {
        val loader = NativeHostCheck::class.java.classLoader
        // 独立测试不能把开发用的原生库与 SPW 自带的 Skiko 运行时混用，二者的 ABI 可能不同。
        val host = com.xuncorp.spw.workshop.api.WorkshopApi::class.java
        val appDir = Path.of(host.protectionDomain.codeSource.location.toURI()).parent
        check(appDir.resolve("skiko-windows-x64.dll").toFile().isFile) { "Missing SPW native graphics library" }
        System.setProperty("skiko.library.path", appDir.toString())
        for (callback in listOf("showStatus", "switchArtwork")) {
            check(Modifier.isStatic(XiaolingPlugin::class.java.getMethod(callback).modifiers)) {
                "The preference button must call a static method: $callback"
            }
        }
        val index = NativeHost.discover(loader)
        NativeCaptionCheck.run(index)
        val palette = NativePaletteBinding.discover(index)
        val type = palette.lightGetter.returnType
        val ctor = type.declaredConstructors.single { it.parameterCount == NativePaletteBinding.COLOR_NAMES.size }
            .apply { isAccessible = true }
        val source = 0xFF445566L shl 32
        val sample = ctor.newInstance(*Array(ctor.parameterCount) { source })
        val getters = type.declaredMethods.filter {
            !Modifier.isStatic(it.modifiers) && it.parameterCount == 0 &&
                it.returnType == Long::class.javaPrimitiveType
        }.onEach { it.isAccessible = true }
        for (dark in listOf(false, true)) {
            palette.applyNative(sample, dark)
            check(getters.any { it.invoke(sample) != source }) { "Host palette remained unchanged" }
            palette.restoreNative()
            check(getters.all { it.invoke(sample) == source }) { "Host palette restoration failed" }
        }
        println("PASS: status button, host light and dark palette mutation and restoration")

        // 使用宿主自带的 Compose 再测一次交互，同时完成 1.20 图形后端初始化。
        NativeSkinCheck.main(emptyArray())
        NativeDrawingCheck.run(loader)
        fun classOf(name: String) = Class.forName("androidx.compose.ui.$name", false, loader)
        val layout = classOf("node.LayoutNode")
        val node = NativeSkinBridge.virtualNode()
        check(layout.isInstance(node))
        val chain = NativeSkinComposeApi.method(layout, "getNodes").invoke(node)
        NativeSkinComposeApi.method(layout, "getParent")
        NativeSkinComposeApi.method(layout, "getChildren")
        NativeSkinComposeApi.method(layout, "attach", classOf("node.Owner"))
        NativeSkinComposeApi.method(chain.javaClass, "getHead")
        NativeSkinComposeApi.method(classOf("Modifier\$Node"), "getChild")
        NativeSkinComposeApi.method(classOf("graphics.vector.VectorPainter"), "getName")
        // 画笔由构造的 Compose 样本逐项验证。
        println("PASS: host Compose node, painter and modifier APIs")

        val health = HookHealth()
        NativeThemeIntegration.prepare(loader, index, palette, health).use { theme ->
            val transport = theme.field("transport") as NativeTransport
            NativeAudioCheck.run(index, transport.field("atlas") as ImageBitmap, transport.field("audioAtlas") as ImageBitmap)
            check(theme.backgroundResolved && !theme.hasBackground)
            check((theme.field("binding") as NativeThemeIntegration.Binding).icon != null)
            checkTransport(theme)
            checkUiIcons(checkNotNull(theme.field("uiIcons") as? NativeUiIcons), loader)
            check(theme.field("coverState") != null) { "Missing expanded cover metadata" }
            val peek = theme.field("peek") as ImageBitmap
            val ratio = peek.width.toFloat() / peek.height
            for (lyrics in listOf(true, false)) for (scale in listOf(1f, 1.5f, 2f)) {
                val (at, size) = checkNotNull(NativePlayerCover.placement(1080f * scale, 878f * scale,
                    scale, 16f, 40f, 104f, lyrics, ratio))
                val centerX = (if (lyrics) 270f else 540f) * scale
                check(kotlin.math.abs(at.x + size.width / 2f - centerX) <= 1)
                check(at.y >= 40 * scale && (at.y + size.height) / scale in 209f..219f)
            }
            check(NativePlayerCover.placement(600f, 300f, 1f, 16f, 40f, 104f, true, ratio) == null)
            println("PASS: cover placement with and without lyrics, display scaling and title bar clearance")
            checkBackdrop(theme)
            val icons = (theme.field("catalog") as NativeIconCatalog).field("icons") as Map<*, *>
            check(icons.size == 8) { "Unexpected host icon count: ${icons.size}" }
            for (side in listOf(20, 24, 32)) checkSidebar(theme, side)
            val targets = (theme.field("skinTargets") as List<*>).filterIsInstance<NativeSkinTargets.Target>()
            val missing = NativeThemeIntegration.expectedControls.keys + NativeSkinKind.PLAYER +
                NativeSkinKind.JACKET - targets.map { it.kind }.toSet()
            check(missing.isEmpty()) { "Missing skin targets: $missing" }
            check(transport.volumeAvailable && transport.outputAvailable && transport.resourceCount == 9)
            val ui = theme.field("uiIcons") as NativeUiIcons
            check(ui.available && !ui.degraded) { "UI degradation: ${ui.problems}" }
            check(health.rows().all { it.part == Part.COLORS || it.part == Part.CAPTION || it.found > 0 })
            val baseline = mapOf("PANEL" to 3, "SWITCH" to 2, "BUTTON" to 4, "SLIDER" to 1, "ROW" to 3,
                "EMPTY" to 5, "POPUP" to 1, "COVER" to 4, "PLAYER" to 1, "JACKET" to 1, "LOADING" to 2)
            val counts = targets.groupingBy { it.kind.name }.eachCount()
            val regressions = baseline.filter { (name, count) -> (counts[name] ?: 0) < count }
            check(regressions.isEmpty()) { "Fewer targets than SPW 1.20.0: $regressions, found $counts" }
            check(targets.count { it.kind == NativeSkinKind.JACKET } == 1) { "Playback cover entry missing" }
            println("PASS: host skin targets ${targets.groupingBy { it.kind }.eachCount()}")
            val draw = theme.field("drawHooks") as NativeSkinDrawHooks
            check(draw.available && draw.seekAvailable && !draw.degraded) { "Draw degradation: ${draw.problems}" }
            println("PASS: main surface, sidebar, theme mode, ${icons.size} icons, ${targets.size} local targets and seek geometry")
        }
    }
}
