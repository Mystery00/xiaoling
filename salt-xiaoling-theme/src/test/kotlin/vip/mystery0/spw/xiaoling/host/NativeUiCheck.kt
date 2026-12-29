package vip.mystery0.spw.xiaoling.host

import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Canvas
import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.graphics.drawscope.CanvasDrawScope
import androidx.compose.ui.graphics.painter.BitmapPainter
import androidx.compose.ui.graphics.painter.Painter
import androidx.compose.ui.graphics.toComposeImageBitmap
import androidx.compose.ui.unit.Density
import androidx.compose.ui.unit.LayoutDirection

/** 使用真实 SPW 的图像资源逐项校验，覆盖菜单小尺寸和未识别的原生图。 */
internal fun checkUiIcons(icons: NativeUiIcons, loader: ClassLoader) {
    fun host(file: String): Painter {
        val bytes = checkNotNull(loader.getResourceAsStream(
            "composeResources/voxzen.composeapp.generated.resources/drawable/ic_$file")).use { it.readBytes() }
        return if (file.endsWith(".svg"))
            loader.loadClass("org.jetbrains.compose.resources.ImageDecoders_skikoKt")
                .getMethod("decodeToSvgPainter", ByteArray::class.java, Density::class.java)
                .invoke(null, bytes, Density(1f)) as Painter
        else BitmapPainter(org.jetbrains.skia.Image.makeFromEncoded(bytes).toComposeImageBitmap())
    }
    fun render(side: Int, action: androidx.compose.ui.graphics.drawscope.DrawScope.() -> Unit): IntArray {
        val target = ImageBitmap(side, side)
        CanvasDrawScope().draw(Density(1f), LayoutDirection.Ltr, Canvas(target),
            Size(side.toFloat(), side.toFloat()), action)
        return IntArray(side * side).also { target.readPixels(it) }
    }
    val files = mapOf("search.png" to "Search", "sort_a_z.png" to "Sort", "back.png" to "Back",
        "sidebar.svg" to "Sidebar", "workshop.png" to "Workshop", "lyrics.png" to "Lyrics",
        "language.png" to "Language", "app.png" to "Apps", "audio_enigne.png" to "AudioEngine",
        "item_arrow.png" to "ChevronRight", "item_expand_arrow.png" to "Expand",
        "accessibility.png" to "Accessibility", "laboratory.png" to "Laboratory",
        "compact_disc.png" to "Disc", "speed.png" to "Speed", "init.png" to "Init")
    val resources = files.map { (file, expected) ->
        host(file).also { check(icons.identify(it) == expected) { "Unrecognized UI resource: $file" } }
    }
    check(icons.identify(host("album.png")) == null)
    check(icons.identify(BitmapPainter(ImageBitmap(48,48))) == null)
    check(NativeCaption.painter("A") == null && NativeCaption.painter("AB") == null)
    val captions = "\uE921\uE922\uE923\uE8BB\uE92D\uE92C".map {
        checkNotNull(NativeCaption.painter(it.toString()))
    }
    for (side in listOf(12, 16, 20, 24, 32)) {
        val frames = resources.map { p -> render(side) { check(icons.draw(this, p, 1f)) } } +
            captions.map { p -> render(side) { with(p) { draw(size) } } }
        frames.forEachIndexed { index, frame ->
            check(frame.any { it ushr 24 > 100 }) { "Empty symbol at $side px, index $index" }
            check(frames.take(index).none { it.contentEquals(frame) }) { "Duplicate symbol at $side px, index $index" }
        }
    }
    render(64) { check(!icons.draw(this, resources.first(), 1f)) }
    println("PASS: 16 native UI resources and six caption glyphs at 12/16/20/24/32px, unknown and oversized images ignored")
}
