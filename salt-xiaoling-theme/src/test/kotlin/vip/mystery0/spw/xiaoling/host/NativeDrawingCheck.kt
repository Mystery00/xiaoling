package vip.mystery0.spw.xiaoling.host

import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.graphics.painter.BitmapPainter
import androidx.compose.ui.graphics.toComposeImageBitmap
import androidx.compose.ui.unit.IntSize
import java.io.IOException
import java.io.InputStream

/** 只在当前测试的资源读取器中注入故障，原宿主资源和加载器保持不变。 */
internal object NativeDrawingCheck {
    fun run(loader: ClassLoader) {
        val root = "composeResources/voxzen.composeapp.generated.resources/drawable/ic_"
        val partial = object : ClassLoader(loader) {
            override fun getResourceAsStream(name: String): InputStream? = when (name) {
                root + "sort_a_z.png" -> super.getResourceAsStream(root + "search.png")
                root + "speed.png", root + "sidebar.svg" -> null
                root + "help.png" -> throw IOException("Injected resource failure")
                else -> super.getResourceAsStream(name)
            }
        }
        val sheet = ImageBitmap(32, 16)
        val icons = NativeUiIcons(partial, sheet, sheet, sheet, sheet, sheet)
        check(icons.available && icons.degraded)
        check(icons.problems.containsAll(setOf("png:speed", "png:help", "sidebar")))
        check(icons.problems.any { it.startsWith("ambiguous:") })

        fun image(file: String): ImageBitmap {
            val bytes = checkNotNull(loader.getResourceAsStream(root + file)).use { it.readBytes() }
            return org.jetbrains.skia.Image.makeFromEncoded(bytes).toComposeImageBitmap()
        }
        check(icons.identify(BitmapPainter(image("search.png"))) == null) { "Ambiguous icon accepted" }
        check(icons.identify(BitmapPainter(image("speed.png"))) == null) { "Missing icon misidentified" }
        val unaffected = image("keyboard.png")
        check(icons.identify(BitmapPainter(unaffected)) == "Keyboard") { "Unrelated icon unavailable" }
        check(icons.identify(BitmapPainter(unaffected, srcSize = IntSize(12, 12))) == null) {
            "Cropped image mistaken for an icon"
        }
        println("PASS: missing, failed, ambiguous and cropped artwork leave other icons available")
    }
}
