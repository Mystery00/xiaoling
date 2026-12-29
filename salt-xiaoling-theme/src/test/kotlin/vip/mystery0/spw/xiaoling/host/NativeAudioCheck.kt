package vip.mystery0.spw.xiaoling.host

import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Canvas
import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.graphics.drawscope.CanvasDrawScope
import androidx.compose.ui.unit.Density
import androidx.compose.ui.unit.LayoutDirection
import vip.mystery0.spw.xiaoling.host.NativeTransport.Symbol

/** 以宿主只读归档和离屏绘制验证播放按钮，不调用播放服务、读取用户设置或注册 Hook。 */
object NativeAudioCheck {
    // 字符串前故意放入占两个局部变量槽的参数，属性声明顺序也不同于 SPW 1.20。
    private class ReorderedDevice(val number: Long, val deviceName: String, val enabled: Boolean,
                                  val name: String, val id: String)
    private class AmbiguousDevice(val deviceName: String, val id: String, val name: String) {
        fun duplicateId() = id
    }

    fun run(host: HostReflection, atlas: ImageBitmap, audioAtlas: ImageBitmap) {
        val fields = NativeAudioIcons.deviceGetters(host, ReorderedDevice::class.java)
        val device = ReorderedDevice(42L, "endpoint", true, "Speakers", "host-id")
        check(fields.getValue("name").invoke(device) == "Speakers")
        check(fields.getValue("deviceName").invoke(device) == "endpoint")
        check(fields.getValue("id").invoke(device) == "host-id")
        check(runCatching { NativeAudioIcons.deviceGetters(host, AmbiguousDevice::class.java) }.isFailure) {
            "A duplicate device getter was accepted"
        }

        val loader = NativeAudioCheck::class.java.classLoader
        val play = NativeTransport.reference(loader, Symbol.PLAY)
        val volume = NativeTransport.reference(loader, Symbol.VOLUME)
        val engine = NativeTransport.reference(loader, Symbol.AUDIO_ENGINE)
        fun degraded(blocked: String, duplicate: String? = null): NativeTransport {
            val filtered = object : ClassLoader(loader) {
                override fun getResourceAsStream(name: String): java.io.InputStream? {
                    if (!name.endsWith("/$blocked")) return super.getResourceAsStream(name)
                    return duplicate?.let { super.getResourceAsStream(name.removeSuffix(blocked) + it) }
                }
            }
            return NativeTransport.prepare(filtered, host, atlas, audioAtlas)
        }
        val noPlay = degraded("ic_mini_player_play.svg")
        check(noPlay.resourceCount == 8 && noPlay.resolve(play) == null)
        check(noPlay.volumeAvailable && noPlay.outputAvailable && noPlay.resolve(volume) == Symbol.VOLUME)
        val noQueue = degraded("ic_play_queue.xml")
        check(noQueue.resourceCount == 8 && noQueue.resolve(play) == Symbol.PLAY)
        val collision = degraded("ic_volume.png", "ic_audio_enigne.png")
        check(collision.resourceCount == 7 && collision.resolve(play) == Symbol.PLAY)
        check(collision.resolve(volume) == null && collision.resolve(engine) == null)
        check(!collision.volumeAvailable && !collision.outputAvailable)

        // 命中统计应由一次成功的绘制产生，不得在识别或反复重绘时虚增。
        val hits = mutableListOf<Symbol>()
        val art = NativeTransport.ButtonArt(volume, audioAtlas, Symbol.VOLUME, 2) { hits += it }
        check(hits.isEmpty())
        val target = ImageBitmap(24, 24)
        repeat(3) {
            CanvasDrawScope().draw(Density(1f), LayoutDirection.Ltr, Canvas(target), Size(24f, 24f)) {
                with(art) { draw(size) }
            }
        }
        check(hits == listOf(Symbol.VOLUME))
        println("PASS: device getter order, ambiguity, isolated resource fallback and playback draw notifications")
    }
}
