@file:OptIn(androidx.compose.ui.ExperimentalComposeUiApi::class)

package vip.mystery0.spw.xiaoling.host

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.ui.ImageComposeScene
import androidx.compose.ui.Modifier

/** 使用宿主的标题栏字节码和离屏画布，不调用真实窗口操作。 */
internal object NativeCaptionCheck {
    fun run(host: HostReflection) {
        val binding = NativeCaption.discover(host)
        check(binding.caller != binding.text.declaringClass)
        check(binding.text.parameterTypes.first() == String::class.java)
        val missing = HostReflection(javaClass.classLoader, emptyList())
        check(runCatching { NativeCaption.discover(missing) }.exceptionOrNull() is IllegalStateException)

        var hits = 0
        val art = NativeCaption.artwork { hits++ }
        check(art.size == 6 && hits == 0)
        check(NativeCaption.painter("\uE900") == null)
        val scene = ImageComposeScene(20, 20) {
            Canvas(Modifier.fillMaxSize()) {
                // 其他控件也会借用这些图形，不应把它们算成窗口标题栏命中。
                val before = hits
                with(checkNotNull(NativeCaption.painter("\uE8BB"))) { draw(size) }
                check(hits == before)
                for ((index, painter) in art.values.withIndex()) {
                    with(painter) { draw(size) }
                    check(hits == before + index + 1)
                }
            }
        }
        try {
            scene.render()
            check(hits >= art.size)
        } finally {
            scene.close()
        }
        println("PASS: caption binding, missing metadata rejection and six draw callbacks")
    }
}
