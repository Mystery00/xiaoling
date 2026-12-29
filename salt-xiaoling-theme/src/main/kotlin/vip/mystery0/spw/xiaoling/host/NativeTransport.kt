@file:OptIn(com.xuncorp.spw.workshop.api.UnstableSpwWorkshopApi::class)
package vip.mystery0.spw.xiaoling.host

import androidx.compose.runtime.Composable
import androidx.compose.runtime.Composer
import androidx.compose.runtime.remember
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.*
import androidx.compose.ui.graphics.drawscope.CanvasDrawScope
import androidx.compose.ui.graphics.drawscope.DrawScope
import androidx.compose.ui.graphics.painter.BitmapPainter
import androidx.compose.ui.graphics.painter.Painter
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.graphics.vector.VectorPainter
import androidx.compose.ui.graphics.vector.VectorPath
import androidx.compose.ui.unit.Density
import androidx.compose.ui.unit.LayoutDirection
import com.xuncorp.spw.workshop.api.WorkshopApi
import com.xuncorp.spw.workshop.api.hook.ComposableHook
import com.xuncorp.spw.workshop.api.hook.UiHookCall
import java.lang.invoke.MethodType
import java.lang.reflect.Method
import java.lang.reflect.Modifier as JModifier

/** 仅在播放器 BarButton 内识别图形，不拦截整个应用的绘制或资源加载。 */
class NativeTransport private constructor(
    private val owner: String,
    private val icon: Method,
    private val known: Map<NativeIconCatalog.Fingerprint, Symbol>,
    private val queue: VectorPath?,
    private val vectorName: Method?,
    private val vectorBody: Method?,
    private val atlas: ImageBitmap,
    private val audioAtlas: ImageBitmap,
    private val audio: NativeAudioIcons
) {
    val volumeAvailable: Boolean get() = audio.volumeAvailable && Symbol.VOLUME in known.values
    val outputArtworkAvailable: Boolean get() = Symbol.AUDIO_ENGINE in known.values
    val outputAvailable: Boolean get() = audio.outputAvailable && outputArtworkAvailable
    // 八个文件图标和一份队列 XML。宿主代码直接创建的三种播放模式不计入资源数。
    val resourceCount: Int get() = known.size + if (queue != null) 1 else 0

    enum class Symbol(val cell: Int) {
        PREVIOUS(0), PLAY(1), PAUSE(2), NEXT(3), SHUFFLE(4), REPEAT(5), QUEUE(6), MORE(7),
        REPEAT_ONE(5), ONCE(-1), VOLUME(3), AUDIO_ENGINE(4);

        val isAudio get() = this == VOLUME || this == AUDIO_ENGINE
    }

    companion object {
        private const val DRAWABLE = "composeResources/voxzen.composeapp.generated.resources/drawable/"
        private val resources = mapOf(
            Symbol.PREVIOUS to "ic_round_skip_previous_24.svg",
            Symbol.PLAY to "ic_mini_player_play.svg",
            Symbol.PAUSE to "ic_mini_player_pause.svg",
            Symbol.NEXT to "ic_round_skip_next_24.svg",
            Symbol.REPEAT to "ic_play_mode_circle.png",
            Symbol.MORE to "ic_mini_player_more.png",
            Symbol.VOLUME to "ic_volume.png",
            // SPW 1.20 随包资源的实际拼写。
            Symbol.AUDIO_ENGINE to "ic_audio_enigne.png"
        )

        internal fun volumeCell(volume: Float): Int = when {
            !volume.isFinite() || volume !in 0f..1f -> -1
            volume == 0f -> 0
            volume <= 1f / 3f -> 1
            volume <= 2f / 3f -> 2
            else -> 3
        }

        internal fun outputCell(name: String, deviceName: String): Int =
            NativeAudioIcons.outputCell(name, deviceName)

        /** 按固定密度渲染再匹配，避免依赖主题颜色、提示语语言或按钮排列。 */
        private fun fingerprint(painter: Painter): NativeIconCatalog.Fingerprint {
            val side = 48
            val target = ImageBitmap(side, side)
            CanvasDrawScope().draw(Density(1f), LayoutDirection.Ltr, Canvas(target), Size(48f, 48f)) {
                with(painter) { draw(size) }
            }
            val pixels = IntArray(side * side)
            target.readPixels(pixels)
            return NativeIconCatalog.Fingerprint(side, side, pixels)
        }

        private fun resource(loader: ClassLoader, file: String) =
            requireNotNull(loader.getResourceAsStream(DRAWABLE + file)) { "Missing playback resource: $file" }
                .use { it.readBytes() }

        internal fun reference(loader: ClassLoader, symbol: Symbol): Painter {
            val file = resources.getValue(symbol)
            val data = resource(loader, file)
            if (file.endsWith(".png")) return BitmapPainter(org.jetbrains.skia.Image.makeFromEncoded(data).toComposeImageBitmap())
            return loader.loadClass("org.jetbrains.compose.resources.ImageDecoders_skikoKt")
                .getMethod("decodeToSvgPainter", ByteArray::class.java, Density::class.java)
                .invoke(null, data, Density(1f)) as Painter
        }

        /** 验证调用链 MiniPlayerControl → BarButton → Icon(Painter)，拒绝同名或多处匹配。 */
        private fun iconCall(host: HostReflection): Pair<String, Method> {
            val caller = host.typesWithMetadata("BarButton", "iconPainter", "tooltipText").single()
            val bar = host.classFile(caller)
            val wrapper = caller.declaredMethods.single {
                val params = it.parameterTypes
                JModifier.isStatic(it.modifiers) && JModifier.isPublic(it.modifiers) && it.returnType == Void.TYPE &&
                    params.getOrNull(1) == Painter::class.java && params.getOrNull(2) == String::class.java &&
                    params.getOrNull(3) == Modifier::class.java && Composer::class.java in params
            }
            val declaration = bar.method(wrapper)
            val target = ClassFile.MemberRef(bar.name(), declaration.name(), declaration.descriptor())
            val controls = host.typesWithMetadata("MiniPlayerControl").single()
            check(host.classFile(controls).methods().any { method ->
                method.instructions().any { it.opcode() == 184 && it.member() == target }
            }) { "BarButton is not used by MiniPlayerControl" }

            val signature = MethodType.methodType(Void.TYPE, Painter::class.java, String::class.java,
                Modifier::class.java, java.lang.Long.TYPE, Composer::class.java,
                Integer.TYPE, Integer.TYPE).descriptorString()
            val ref = bar.methods().flatMap { method ->
                method.instructions().filter { it.opcode() == 184 && it.member()?.descriptor() == signature }
            }.single().member()
            val icon = host.referencedMethod(ref)
            val metadata = host.classFile(icon.declaringClass).metadataStrings()
            check(JModifier.isStatic(icon.modifiers) && JModifier.isPublic(icon.modifiers) &&
                metadata.containsAll(listOf("Icon", "painter", "contentDescription", "tint"))) {
                "Unexpected playback icon target"
            }
            return caller.name to icon
        }

        private inline fun <T> optional(label: String, block: () -> T): T? = try { block() }
            catch (e: Exception) {
                System.err.println("Xiaoling playback resource unavailable: $label (${e.javaClass.simpleName})")
                null
            } catch (e: LinkageError) {
                System.err.println("Xiaoling playback resource incompatible: $label (${e.javaClass.simpleName})")
                null
            }

        fun prepare(loader: ClassLoader, host: HostReflection, atlas: ImageBitmap, audioAtlas: ImageBitmap): NativeTransport {
            val (caller, method) = iconCall(host)
            // 一项资源缺失只影响对应图标。重复像素不以遍历顺序区分，所有冲突项交还宿主。
            val table = mutableMapOf<NativeIconCatalog.Fingerprint, Symbol>()
            resources.keys.mapNotNull { symbol ->
                optional(symbol.name) { fingerprint(reference(loader, symbol)) to symbol }
            }.groupBy({ it.first }, { it.second }).forEach { (key, symbols) ->
                if (symbols.size == 1) table[key] = symbols.single()
                else System.err.println("Xiaoling ambiguous playback artwork skipped: $symbols")
            }
            val vector = VectorPainter::class.java
            val vectorName = optional("vector name") { NativeSkinComposeApi.method(vector, "getName") }
            val vectorBody = optional("vector body") { NativeSkinComposeApi.method(vector, "getVector") }
            val queue = if (vectorName == null || vectorBody == null) null else optional("queue") {
                val list = loader.loadClass("org.jetbrains.compose.resources.ImageDecodersKt")
                    .getMethod("decodeToImageVector", ByteArray::class.java, Density::class.java)
                    .invoke(null, resource(loader, "ic_play_queue.xml"), Density(1f)) as ImageVector
                (list.root.single() as VectorPath).also { check(it.pathData.isNotEmpty()) }
            }
            check(table.isNotEmpty() || vectorName != null) { "No usable playback icons" }
            return NativeTransport(caller, method, table, queue, vectorName, vectorBody,
                atlas, audioAtlas, NativeAudioIcons.prepare(host))
        }
    }

    /** 队列是无名 XML 矢量，必须再验证路径，不能把其它无名图标误当作队列。 */
    fun resolve(painter: Painter): Symbol? {
        if (painter !is VectorPainter) return known[fingerprint(painter)]
        return when (vectorName?.invoke(painter)) {
            "PlaybackModeRandom" -> Symbol.SHUFFLE
            "PlaybackModeQueueOnce" -> Symbol.ONCE
            "PlaybackModeRepeatOne" -> Symbol.REPEAT_ONE
            "" -> {
                if (queue == null || vectorBody == null) return null
                val body = vectorBody.invoke(painter)
                val root = body.javaClass.getMethod("getRoot").invoke(body)
                val children = root.javaClass.getDeclaredField("children").apply { isAccessible = true }.get(root) as List<*>
                val path = children.singleOrNull() ?: return null
                val data = path.javaClass.methods.singleOrNull { it.name == "getPathData" }?.invoke(path)
                if (data == queue.pathData) Symbol.QUEUE else null
            }
            else -> null
        }
    }

    fun install(onHit: (Symbol) -> Unit, isActive: () -> Boolean): AutoCloseable =
        WorkshopApi.hookRegistrar.afterComposable(icon.declaringClass.name, icon.name, owner,
            icon.parameterTypes.takeWhile { it != Composer::class.java }.map { it.name }, 50, object : ComposableHook() {
                @Composable override fun Content(call: UiHookCall) {
                    if (!isActive()) return
                    val painter = call.arguments.firstOrNull() as? Painter ?: return
                    val symbol = remember(painter) {
                        try { resolve(painter) }
                        catch (e: Exception) {
                            System.err.println("Xiaoling retained a native player icon: $e")
                            null
                        }
                    } ?: return
                    // 宿主仅使用一种音量画笔。直接观察它使用的状态，跨档时才重新生成小图。
                    val cell = when (symbol) {
                        Symbol.VOLUME -> audio.volumeCell().takeIf { it >= 0 } ?: return
                        Symbol.AUDIO_ENGINE -> audio.currentOutputCell()
                        else -> symbol.cell
                    }
                    val picture = remember(painter, symbol, cell) {
                        ButtonArt(painter, if (symbol.isAudio) audioAtlas else atlas, symbol, cell, onHit)
                    }
                    NativeSkinAnchor(NativeSkinStyle(NativeSkinKind.TRANSPORT, false, control = picture))
                }
            })

    /** 单曲循环在循环图形上增加 1，播完停止使用直箭头和竖线。 */
    internal class ButtonArt(original: Painter, atlas: ImageBitmap, private val symbol: Symbol,
                             cell: Int = symbol.cell, private var onHit: ((Symbol) -> Unit)? = null) : Painter() {
        private val zoom = when (symbol) {
            Symbol.PLAY, Symbol.PAUSE -> 1.43f
            Symbol.MORE -> 1.12f
            else -> 1.04f
        }
        private val art = if (cell >= 0) NativeThemeIntegration.IconPainter(original, atlas, cell, zoom) else null
        override val intrinsicSize = original.intrinsicSize
        override fun DrawScope.onDraw() {
            val s = size.minDimension
            val ink = Color(0xFF081D31)
            val gold = Color(0xFFFFD071)
            val mint = Color(0xFF7AF5C2)
            fun dot(x: Float, y: Float) = Offset(s*x, s*y)
            art?.let { tile -> with(tile) { draw(size) } }
            if (symbol == Symbol.REPEAT_ONE) {
                val c = dot(.73f, .69f)
                drawCircle(ink, .29f*s, c)
                drawCircle(gold, .245f*s, c)
                drawLine(ink, dot(.66f,.62f), dot(.75f,.555f), s*.085f, StrokeCap.Round)
                drawLine(ink, dot(.75f,.555f), dot(.75f,.83f), s*.085f, StrokeCap.Round)
            } else if (symbol == Symbol.ONCE) {
                fun arrow(color: Color, w: Float) {
                    drawLine(color, dot(.12f,.5f), dot(.64f,.5f), w*s, StrokeCap.Round)
                    drawLine(color, dot(.44f,.26f), dot(.66f,.5f), w*s, StrokeCap.Round)
                    drawLine(color, dot(.44f,.74f), dot(.66f,.5f), w*s, StrokeCap.Round)
                }
                arrow(ink,.20f)
                arrow(mint,.125f)
                drawLine(ink,dot(.88f,.2f),dot(.88f,.8f),.19f*s,StrokeCap.Round)
                drawLine(gold,dot(.88f,.2f),dot(.88f,.8f),.12f*s,StrokeCap.Round)
            }
            // 只登记成功绘制的实例，注册 Hook、识别资源或尚未挂载时不报告命中。
            onHit?.let { notify ->
                onHit = null
                notify(symbol)
            }
        }
    }
}
