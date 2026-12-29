@file:OptIn(com.xuncorp.spw.workshop.api.UnstableSpwWorkshopApi::class)
package vip.mystery0.spw.xiaoling.host

import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.paint
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.*
import androidx.compose.ui.graphics.drawscope.*
import androidx.compose.ui.graphics.painter.BitmapPainter
import androidx.compose.ui.graphics.painter.Painter
import androidx.compose.ui.graphics.vector.VectorPainter
import androidx.compose.ui.unit.Density
import androidx.compose.ui.unit.LayoutDirection
import com.xuncorp.spw.workshop.api.WorkshopApi
import com.xuncorp.spw.workshop.api.hook.MethodHook
import com.xuncorp.spw.workshop.api.hook.MethodHookParam
import java.lang.reflect.Field
import java.lang.reflect.Method
import java.lang.reflect.Modifier as JModifier
import java.util.WeakHashMap
import java.util.concurrent.atomic.AtomicBoolean

/**
 * 工具栏、设置项和菜单分别使用 Salt Icon、Material Icon 和 Image。
 * 在共同的画笔节点按白名单匹配小图标，不替换资源文件、文本、外层透明度与事件。
 */
internal class NativeUiIcons(
    private val loader: ClassLoader, private val tools: ImageBitmap, private val settings: ImageBitmap,
    private val extra: ImageBitmap, private val controls: ImageBitmap, private val audio: ImageBitmap
) {
    private val status = NativeDrawStatus()
    val problems: Set<String> get() = status.problems
    val degraded get() = status.degraded
    @Volatile private var enabled = true
    val available: Boolean get() = enabled && node != null &&
        (vectorName != null || sidebar != null || bitmap != null && dimensions.isNotEmpty())

    private class Binding(val method: Method, val source: Field, val alpha: Field, val filter: Field)
    private val node: Binding? = status.attempt("painter") {
        val image = BitmapPainter(ImageBitmap(3, 2))
        val tint = ColorFilter.tint(Color(0xFF79CB9B))
        val sample = NativeDrawSample.node(Modifier.paint(image, alpha = .37f, colorFilter = tint))
        Binding(NativeDrawSample.draw(sample),
            NativeDrawSample.field(sample, Painter::class.java, image),
            NativeDrawSample.field(sample, Float::class.javaPrimitiveType!!, .37f),
            NativeDrawSample.field(sample, ColorFilter::class.java, tint))
    }
    private val bitmap = status.attempt("bitmap") {
        val image = ImageBitmap(2, 3)
        NativeDrawSample.field(BitmapPainter(image), ImageBitmap::class.java, image)
    }
    private val vectorName = status.attempt("vector") {
        // 模块后缀会随 Compose 版本变化，读写同一个未挂载画笔确认名称的实际语义。
        val type = VectorPainter::class.java
        val sample = type.getDeclaredConstructor().newInstance()
        val methods = type.declaredMethods.filterNot { JModifier.isStatic(it.modifiers) || it.isBridge }
        val read = methods.single { it.name.substringBefore('$') == "getName" &&
            it.returnType == String::class.java && it.parameterCount == 0 }
        val write = methods.single { it.name.substringBefore('$') == "setName" &&
            it.returnType == Void.TYPE && it.parameterTypes.contentEquals(arrayOf(String::class.java)) }
        val marker = "XiaolingVectorProbe"
        write.invoke(sample, marker)
        check(read.invoke(sample) == marker)
        read
    }

    private val pngNames = mapOf(
        "search" to "Search", "sort_a_z" to "Sort", "back" to "Back", "player_back" to "Back",
        "close_window" to "Close", "lyrics" to "Lyrics", "audio_enigne" to "AudioEngine",
        "workshop" to "Workshop", "keyboard" to "Keyboard", "language" to "Language",
        "accessibility" to "Accessibility", "laboratory" to "Laboratory", "compact_disc" to "Disc",
        "app" to "Apps", "help" to "Help", "add" to "Add", "play" to "Play", "pause" to "Pause",
        "item_arrow" to "ChevronRight", "item_expand_arrow" to "Expand", "item_link" to "External",
        "popup_menu_item_check" to "MenuCheckmark", "import" to "Import", "open_with" to "OpenWith",
        "speed" to "Speed", "init" to "Init", "mixer" to "AudioEngine", "plugin" to "Plugin",
        "menu" to "Menu", "pin" to "Pin", "artist_small" to "Artist", "light_theme" to "Light",
        "dark_theme" to "Dark", "full_screen" to "Full", "window_full_screen" to "Full",
        "window_restore_full_screen" to "ExitFull", "delete_file" to "Delete"
    )
    // 逐张解码，缺图或歧义仅禁用受影响的指纹。尺寸从实图获得，避免读回专辑封面。
    private val dimensions = mutableSetOf<Int>()
    private val bitmapIcons = run {
        val groups = pngNames.mapNotNull { (file, key) ->
            status.attempt("png:$file") {
                val data = resource("$file.png")
                val image = org.jetbrains.skia.Image.makeFromEncoded(data).toComposeImageBitmap()
                require(image.width == image.height && image.width in 8..192) { "Invalid icon dimensions" }
                fingerprint(image) to key
            }
        }.groupBy({ it.first }, { it.second })
        NativeIconCatalog(groups.mapNotNull { (mark, keys) ->
            val key = keys.distinct().singleOrNull()
            if (key == null) {
                status.report("ambiguous:" + keys.joinToString("/"))
                null
            } else {
                dimensions += mark.width
                mark to key
            }
        })
    }

    private class Svg(val type: Class<*>, val mark: NativeIconCatalog.Fingerprint)
    private val sidebar = status.attempt("sidebar") {
        val bytes = resource("sidebar.svg")
        val decoder = listOf("ImageDecoders_skikoKt", "ImageDecodersKt").firstNotNullOf { owner ->
            val type = try { loader.loadClass("org.jetbrains.compose.resources.$owner") }
                catch (_: ClassNotFoundException) { return@firstNotNullOf null }
            type.methods.singleOrNull {
                JModifier.isStatic(it.modifiers) && it.name == "decodeToSvgPainter" &&
                    it.parameterTypes.contentEquals(arrayOf(ByteArray::class.java, Density::class.java)) &&
                    Painter::class.java.isAssignableFrom(it.returnType)
            }
        }
        val painter = decoder.invoke(null, bytes, Density(1f)) as Painter
        val mark = svgMark(painter)
        check(mark != fingerprint(ImageBitmap(48, 48))) { "Empty sidebar SVG" }
        Svg(painter.javaClass, mark)
    }

    private val cached = WeakHashMap<Painter, String?>()
    private val tiles = mutableMapOf<String, Painter>()

    private fun resource(file: String): ByteArray = requireNotNull(loader.getResourceAsStream(
        "composeResources/voxzen.composeapp.generated.resources/drawable/ic_$file")) {
        "Missing UI resource: $file"
    }.use { it.readBytes() }

    private fun fingerprint(image: ImageBitmap): NativeIconCatalog.Fingerprint {
        val pixels = IntArray(image.width * image.height)
        image.readPixels(pixels)
        return NativeIconCatalog.Fingerprint(image.width, image.height, pixels)
    }

    private fun svgMark(painter: Painter): NativeIconCatalog.Fingerprint {
        val target = ImageBitmap(48, 48)
        CanvasDrawScope().draw(Density(1f), LayoutDirection.Ltr, Canvas(target), Size(48f, 48f)) {
            with(painter) { draw(size) }
        }
        return fingerprint(target)
    }

    internal fun identify(painter: Painter): String? {
        // 向量画笔可以原地更新，名称不能跨帧缓存。
        if (painter is VectorPainter) return status.attempt("vector-read") { vectorName?.invoke(painter) as? String }
        if (painter !is BitmapPainter && painter.javaClass != sidebar?.type) return null
        synchronized(cached) {
            if (cached.containsKey(painter)) return cached[painter]
            val result = if (painter is BitmapPainter) {
                status.attempt("bitmap-read") {
                    val image = bitmap?.get(painter) as? ImageBitmap ?: return@attempt null
                    if (image.width != image.height || image.width !in dimensions ||
                        painter.intrinsicSize != Size(image.width.toFloat(), image.height.toFloat())) null
                    else bitmapIcons.resolve(fingerprint(image))
                }
            } else status.attempt("sidebar-read") { if (svgMark(painter) == sidebar?.mark) "Sidebar" else null }
            cached[painter] = result
            return result
        }
    }

    private fun tile(key: String, original: Painter): Painter? {
        fun art(sheet: ImageBitmap, index: Int, zoom: Float = 1.1f) =
            NativeThemeIntegration.IconPainter(original, sheet, index, zoom)
        return when (key) {
            "Search" -> art(tools, 0)
            "Sort" -> art(tools, 1)
            "Select", "Check" -> art(tools, 2)
            "Sidebar" -> art(tools, 3)
            "Back", "ArrowBack" -> art(tools, 4)
            "Expand" -> art(tools, 5, .92f)
            "Settings" -> art(tools, 6)
            "Reload", "Refresh" -> art(tools, 7)
            "Workshop" -> art(settings, 0)
            "Appearance" -> art(settings, 1)
            "Lyrics" -> art(settings, 2)
            "Keyboard" -> art(settings, 3)
            "Language" -> art(settings, 4)
            "Accessibility" -> art(settings, 5)
            "Laboratory" -> art(settings, 6)
            "Disc" -> art(settings, 7)
            "AudioTag" -> art(extra, 0)
            "Apps" -> art(extra, 1)
            "PowerSaving" -> art(extra, 2)
            "Help" -> art(extra, 3)
            "Info" -> art(extra, 4)
            "Copy" -> art(extra, 5)
            "Delete" -> art(extra, 6)
            "Edit" -> art(extra, 7)
            "Play" -> art(controls, 1)
            "Pause" -> art(controls, 2)
            "AudioEngine" -> art(audio, 4)
            "Headphones" -> art(audio, 5)
            "Close" -> NativeCaption.painter("\uE8BB")
            "Full" -> NativeCaption.painter("\uE92D")
            "ExitFull" -> NativeCaption.painter("\uE92C")
            else -> null
        }
    }

    // 细小的方向箭头、菜单标记沿用原路径，在原轮廓上分层着色。避免将方向、选中与未选中状态混为一谈。
    private val outlined = setOf("ChevronRight", "MenuCheckmark", "Uncheck", "External", "Artist", "Album",
        "Genre", "OpenWith", "Reorder", "Import", "Speed", "Init", "Menu", "Add", "Remove", "Folder",
        "ClearText", "Pin", "ScanFiles", "ScanFolder", "Wallpaper", "GoTo", "TreeExpandArrow", "Plugin",
        "Dark", "Light", "KaraokeLyrics", "LockFilled", "UnlockFilled", "AlignLeft", "AlignCenter", "AlignRight")
    private val ink = ColorFilter.tint(Color(0xFF102C41))
    private val mint = ColorFilter.tint(Color(0xFF58E8AE))
    private val gold = ColorFilter.tint(Color(0xFFFFC75C))
    private fun DrawScope.outline(original: Painter, key: String, opacity: Float) {
        val radius = (size.minDimension * .046f).coerceAtLeast(.6f)
        val pigment = if (key == "MenuCheckmark" || key == "Add" || key == "Light") gold else mint
        with(original) {
            for (i in 0..3) {
                val x = when (i) { 0 -> radius; 1 -> -radius; else -> 0f }
                val y = when (i) { 2 -> radius; 3 -> -radius; else -> 0f }
                translate(x, y) { draw(size, opacity, ink) }
            }
            draw(size, opacity, pigment)
        }
    }

    internal fun draw(scope: DrawScope, original: Painter, opacity: Float): Boolean = with(scope) {
        if (size.minDimension < 8 * density || size.maxDimension > 40 * density ||
            size.maxDimension > size.minDimension * 1.3f) return false
        val key = identify(original) ?: return false
        if (key in outlined) outline(original, key, opacity)
        else {
            val replacement = tiles.getOrPut(key) { tile(key, original) ?: return false }
            with(replacement) { draw(size, opacity) }
        }
        return true
    }

    fun install(onHit: () -> Unit, isActive: () -> Boolean): AutoCloseable {
        val binding = checkNotNull(node?.takeIf { available })
        val hit = AtomicBoolean(false)
        val hook = object : MethodHook() {
            override fun before(call: MethodHookParam) {
                if (!enabled || !isActive() || call.isOriginalSkipped) return
                val target = call.thisObject ?: return
                val scope = call.args.firstOrNull() as? ContentDrawScope ?: return
                val handled = status.attempt("icon-draw") {
                    val original = binding.source.get(target) as? Painter ?: return
                    val filter = binding.filter.get(target)
                    if (filter != null && filter !is BlendModeColorFilter) return
                    val opacity = binding.alpha.getFloat(target) * (filter?.color?.alpha ?: 1f)
                    if (opacity <= 0f || !opacity.isFinite()) return
                    draw(scope, original, opacity)
                }
                if (handled == true) {
                    call.setResult(null)
                    scope.drawContent()
                    if (hit.compareAndSet(false, true)) onHit()
                }
            }
        }
        val method = binding.method
        val handle = status.attempt("icon-hook") {
            WorkshopApi.hookRegistrar.hookMethod(method.declaringClass.name, method.name,
                method.parameterTypes.map { it.name }, hook)
        }
        enabled = handle != null
        checkNotNull(handle)
        return AutoCloseable { enabled = false; handle.close() }
    }
}
