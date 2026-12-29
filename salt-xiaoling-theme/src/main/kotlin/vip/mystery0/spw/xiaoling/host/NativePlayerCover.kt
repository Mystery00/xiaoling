package vip.mystery0.spw.xiaoling.host

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.FilterQuality
import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.unit.IntOffset
import androidx.compose.ui.unit.IntSize
import androidx.compose.ui.zIndex
import kotlinx.coroutines.delay
import java.lang.reflect.Method
import java.lang.reflect.ParameterizedType
import kotlin.math.roundToInt

/** 播放页的独立透明绘制层。保留共享封面的转场、封面原图和原生点击区域。 */
internal class NativePlayerCover private constructor(
    private val player: ProvidableCompositionLocal<Any?>,
    private val dimens: ProvidableCompositionLocal<Any?>,
    private val sheet: Method,
    private val current: Method,
    private val target: Method,
    private val padding: Method,
    private val title: Method,
    private val reserve: Method
) {
    companion object {
        private const val WIDTH = 112f

        /** 与宿主的两种展开布局保持一致。可用高度不足时隐藏贴纸，避开标题栏。 */
        internal fun placement(width: Float, height: Float, density: Float, pad: Float,
                               bar: Float, footer: Float, lyrics: Boolean, ratio: Float): Pair<IntOffset, IntSize>? {
            val side = minOf(.45f * height, .5f * width - 2 * pad * density)
            val top = (height - side + (bar - footer) * density) / 2
            val x = width * if (lyrics) .25f else .5f
            val w = minOf(WIDTH * density, side * .30f, (top - bar * density) * ratio)
            if (!w.isFinite() || w < 38 * density) return null
            val h = w / ratio
            return IntOffset((x - w / 2).roundToInt(), (top - h * .925f).roundToInt()) to
                IntSize(w.roundToInt(), h.roundToInt())
        }

        fun discover(h: HostReflection, cover: Class<*>): NativePlayerCover {
            @Suppress("UNCHECKED_CAST")
            fun local(key: String, type: Class<*>): ProvidableCompositionLocal<Any?> {
                val field = h.typesWithMetadata(key).flatMap { it.declaredFields.asList() }.single {
                    ProvidableCompositionLocal::class.java.isAssignableFrom(it.type) &&
                        (it.genericType as? ParameterizedType)?.actualTypeArguments?.singleOrNull() == type
                }
                field.isAccessible = true
                return field.get(null) as ProvidableCompositionLocal<Any?>
            }
            val state = h.type("com.xuncorp.voxzen.ui.component.PlayerSheetState")
            val dimensions = h.type("com.moriafly.salt.ui.SaltDimens")
            val sheetType = h.type("com.moriafly.salt.ui.BottomSheetState")
            val sheet = state.declaredMethods.single { it.parameterCount == 0 &&
                it.returnType == sheetType }.apply { isAccessible = true }
            // 两种歌词布局使用同一对高度。浮动与固定底栏的预留不同，直接读取宿主的当前值。
            val branches = h.classFile(cover).methods().map { it.instructions() }.filter { code ->
                code.any { it.operand() == "spw_cover" } &&
                    code.any { it.member()?.name()?.startsWith("getMaxHeight-") == true }
            }
            check(branches.size == 2) { "Unknown expanded cover layout" }
            val heights = branches.map { code ->
                code.filter { it.opcode() == 184 && it.member()?.descriptor() == "()F" }
                    .map { it.member() }.distinct()
            }.distinct().single().map {
                h.type(it.owner().replace('/', '.')).getDeclaredMethod(it.name()).apply { isAccessible = true }
            }
            check(heights.size == 2) { "Unknown playback chrome" }
            return NativePlayerCover(local("LocalPlayerSheetState", state), local("LocalSaltDimens", dimensions),
                sheet, sheet.returnType.getMethod("getCurrentValue"), sheet.returnType.getMethod("getTargetValue"),
                dimensions.methods.single { it.name.startsWith("getPadding-") && it.parameterCount == 0 },
                heights[0], heights[1])
        }
    }

    @Composable
    fun Content(bitmap: ImageBitmap, lyrics: Boolean, health: HookHealth) {
        val state = player.current ?: return
        val dimensions = dimens.current ?: return
        fun <T> read(block: () -> T) = health.attempt(Part.COVER, "无法读取封面布局", block)
        val bottom = read { sheet.invoke(state) } ?: return
        if (read { (target.invoke(bottom) as? Enum<*>)?.name == "Expanded" &&
            (current.invoke(bottom) as? Enum<*>)?.name == "Expanded" } != true) return
        val ratio = bitmap.width.toFloat() / bitmap.height
        val pixels = (WIDTH * LocalDensity.current.density).roundToInt().coerceIn(1, bitmap.width)
        val image = remember(bitmap, pixels) {
            NativeThemeIntegration.downsample(bitmap, IntOffset.Zero, IntSize(bitmap.width, bitmap.height),
                IntSize(pixels, (pixels / ratio).roundToInt().coerceAtLeast(1)))
        }
        var opacity by remember(lyrics) { mutableStateOf(0f) }
        LaunchedEffect(lyrics) {
            delay(220)
            val start = withFrameNanos { it }
            do {
                opacity = withFrameNanos { ((it - start) / 150_000_000f).coerceIn(0f, 1f) }
            } while (opacity < 1f)
        }
        val pad = read { padding.invoke(dimensions) as Float } ?: return
        val bar = read { title.invoke(null) as Float } ?: return
        val footer = read { reserve.invoke(null) as Float } ?: return
        Canvas(Modifier.fillMaxSize().zIndex(1f)) {
            if (opacity == 0f) return@Canvas
            val (offset, bounds) = placement(size.width, size.height, density, pad, bar, footer, lyrics, ratio)
                ?: return@Canvas
            drawImage(image, dstOffset = offset, dstSize = bounds, alpha = opacity, filterQuality = FilterQuality.Low)
            health.hit(Part.COVER)
        }
    }
}
