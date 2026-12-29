package vip.mystery0.spw.xiaoling.host

import androidx.compose.runtime.withFrameNanos
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.CornerRadius
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.*
import androidx.compose.ui.graphics.painter.Painter
import androidx.compose.ui.graphics.drawscope.*
import androidx.compose.ui.input.pointer.*
import androidx.compose.ui.node.*
import androidx.compose.ui.platform.InspectorInfo
import androidx.compose.ui.unit.IntSize
import kotlinx.coroutines.Job
import kotlinx.coroutines.launch
import java.util.concurrent.atomic.AtomicBoolean
import kotlin.math.*

enum class NativeSkinKind { PANEL, ROW, NAV, BUTTON, SWITCH, SLIDER, PLAYER, COVER, POPUP, EMPTY, LOADING, TRANSPORT, JACKET, CAPTION }
data class NativeSkinStyle(val kind: NativeSkinKind, val dark: Boolean,
    val selected: Boolean = false, val enabled: Boolean = true, val fraction: Float = 0f,
    val mascot: ImageBitmap? = null, val selectedBackgrounds: Set<Long> = emptySet(),
    val control: Painter? = null)

/** 绘制与被动指针观察不提供测量、语义或点击处理。 */
data class NativeSkinElement(val style: NativeSkinStyle, val owner: AtomicBoolean) : ModifierNodeElement<NativeSkinNode>() {
    override fun create() = NativeSkinNode(style, owner)
    override fun update(node: NativeSkinNode) { node.owner = owner; node.updateStyle(style) }
    override fun InspectorInfo.inspectableProperties() { name = "xiaolingNativeSkin" }
}

class NativeSkinNode(var style: NativeSkinStyle, var owner: AtomicBoolean) : Modifier.Node(), DrawModifierNode, PointerInputModifierNode {
    private var hover = 0f
    private var pressed = false
    private var animation: Job? = null
    private var checked = if (style.selected) 1f else 0f
    private var checkAnimation: Job? = null
    fun updateStyle(next: NativeSkinStyle) {
        val changed = style.selected != next.selected
        style = next
        if (changed && next.kind == NativeSkinKind.SWITCH) {
            checkAnimation?.cancel()
            val from = checked
            val to = if (next.selected) 1f else 0f
            checkAnimation = coroutineScope.launch {
                val began = withFrameNanos { it }
                do {
                    val t = withFrameNanos { ((it - began) / 180_000_000f).coerceIn(0f, 1f) }
                    checked = from + (to - from) * (t * t * (3f - 2f * t))
                    invalidateDraw()
                } while (t < 1f)
            }
        }
        if (!next.enabled) { animation?.cancel(); hover = 0f; pressed = false }
        invalidateDraw()
    }
    override fun onPointerEvent(pointerEvent: PointerEvent, pass: PointerEventPass, bounds: IntSize) {
        if (pass != PointerEventPass.Final || !style.enabled || !owner.get()) return
        when (pointerEvent.type) {
            PointerEventType.Enter -> transition(1f)
            PointerEventType.Exit -> { pressed = false; transition(0f) }
            PointerEventType.Press -> { pressed = true; invalidateDraw() }
            PointerEventType.Release -> { pressed = false; invalidateDraw() }
        }
        // 故意不调用 consume；原生手势、焦点、双击和拖动照常执行。
    }
    override fun onCancelPointerInput() { pressed = false; transition(0f) }
    private fun transition(target: Float) {
        animation?.cancel()
        val start = hover
        animation = coroutineScope.launch {
            val began = withFrameNanos { it }
            do {
                val t = withFrameNanos { ((it - began) / 150_000_000f).coerceIn(0f, 1f) }
                hover = start + (target - start) * (1f - (1f - t).pow(3))
                invalidateDraw()
            } while (t < 1f)
        }
    }
    override fun ContentDrawScope.draw() {
        // 插在原生画笔之前，保留外层尺寸、悬停缩放、透明度和所有点击处理。
        val control = style.control
        if (owner.get() && (style.kind == NativeSkinKind.TRANSPORT || style.kind == NativeSkinKind.CAPTION)
            && control != null && size.minDimension >= 8f) {
            with(control) { draw(size) }
            return
        }
        drawContent()
        if (!owner.get()) return
        if (size.minDimension < 2f) return
        val accent = accent(style.dark)
        val white = if (style.dark) Color(0xFFEEF9F3) else Color.White
        val unit = density
        val inset = unit.coerceAtMost(size.minDimension / 4f)
        val radius = when (style.kind) {
            NativeSkinKind.PLAYER -> size.height / 2f
            NativeSkinKind.SWITCH -> size.height / 2f
            NativeSkinKind.ROW, NativeSkinKind.NAV -> 7f * unit
            else -> 12f * unit
        }.coerceAtMost(size.minDimension / 2f)
        fun frame(alpha: Float, width: Float = 1f) {
            drawRoundRect(accent.copy(alpha = alpha), Offset(inset, inset), Size(size.width - inset * 2, size.height - inset * 2),
                CornerRadius(radius), style = Stroke(width * unit))
            drawLine(white.copy(alpha = if (style.dark) .35f else .85f), Offset(radius, inset * 2),
                Offset((size.width - radius).coerceAtLeast(radius), inset * 2), unit * .7f)
        }
        when (style.kind) {
            NativeSkinKind.TRANSPORT, NativeSkinKind.JACKET, NativeSkinKind.CAPTION -> Unit
            NativeSkinKind.PANEL, NativeSkinKind.POPUP -> {
                drawPanel(this, style.dark)
            }
            NativeSkinKind.ROW, NativeSkinKind.NAV -> {
                if (hover > .01f || pressed) drawRoundRect(accent.copy(alpha = if (pressed) .14f else hover * .065f), cornerRadius = CornerRadius(radius))
                if (style.selected) {
                    frame(.32f)
                    // 折叠侧栏时仅保留宿主指示条，避免信号纹样压到头像。
                    if (size.width > 130 * unit) {
                        val base = size.height / 2 + 5 * unit
                        repeat(4) { i ->
                            val height = (4 + 2 * i) * unit
                            drawRoundRect(if (i == 3) gold(style.dark) else accent,
                                Offset(size.width - (24 - 4 * i) * unit, base - height),
                                Size(2.4f * unit, height), CornerRadius(unit))
                        }
                    }
                }
            }
            NativeSkinKind.BUTTON -> {
                frame(if (style.enabled) .23f + hover * .45f else .1f)
                if (pressed) drawRoundRect(accent.copy(alpha = .12f), cornerRadius = CornerRadius(radius))
            }
            NativeSkinKind.SWITCH -> {
                val off = if (style.dark) Color(0xFF3D4B5E) else Color(0xFFCFDCD9)
                val on = if (style.dark) Color(0xFF398C74) else Color(0xFF21705D)
                drawRoundRect(lerp(off, on, checked), cornerRadius = CornerRadius(size.height / 2f))
                frame(if (style.selected) .75f else .28f, .8f)
                val thumbX = size.height / 2f + (size.width - size.height) * checked
                drawCircle(if (style.dark) Color(0xFFF9F7ED) else Color.White,
                    size.height * .34f, Offset(thumbX, size.height / 2f))
                // 复用发夹的中空长环轮廓。
                val r = size.height * .12f
                rotate(-29f, Offset(thumbX, size.height / 2)) {
                    drawRoundRect(Color(0xFF397968), Offset(thumbX - .75f * r, size.height / 2 - 1.3f * r),
                        Size(1.5f * r, 2.6f * r), CornerRadius(.75f * r), style = Stroke(unit))
                }
            }
            NativeSkinKind.SLIDER -> {
                val x = (8 * unit + (size.width - 16 * unit) * style.fraction.coerceIn(0f, 1f)).coerceIn(0f, size.width)
                crystal(Offset(x, size.height / 2), 4 * unit, accent)
                crystal(Offset(x, size.height / 2), 1.8f * unit, white)
            }
            NativeSkinKind.PLAYER -> {
                frame(.42f)
                // 月牙与星点只画在播放条边缘，避开原生控件。
                if (size.width > 130 * unit) {
                    val p = Offset(size.width / 2, size.height - 6 * unit)
                    crescent(p, 3.8f * unit, gold(style.dark))
                    drawCircle(accent, 1.3f * unit, p + Offset(9 * unit, 0f))
                    drawCircle(accent, 1.3f * unit, p - Offset(9 * unit, 0f))
                }
            }
            NativeSkinKind.COVER -> frame(.26f)
            NativeSkinKind.EMPTY -> {
                style.mascot?.let { bitmap ->
                    val side = min(76 * unit, min(size.width * .3f, size.height * .3f)).toInt().coerceAtLeast(1)
                    drawImage(bitmap, srcSize = IntSize(bitmap.width / 4, bitmap.height / 2),
                        dstOffset = androidx.compose.ui.unit.IntOffset(((size.width - side) / 2).toInt(), (size.height / 2 - side - 20 * unit).toInt().coerceAtLeast(0)),
                        dstSize = IntSize(side, side), alpha = .85f, filterQuality = FilterQuality.Medium)
                }
            }
            NativeSkinKind.LOADING -> {
                crystal(Offset(size.width / 2, size.height / 2), min(size.minDimension * .16f, 4 * unit), accent)
            }
        }
    }
    companion object {
        fun accent(dark: Boolean) = if (dark) Color(0xFFA7E1C9) else Color(0xFF267862)
        fun gold(dark: Boolean) = if (dark) Color(0xFFF3C487) else Color(0xFFAA702F)
        /** 共用原生分组的边缘绘制，既供局部节点使用，也供已登记的原生背景使用。 */
        fun drawPanel(scope: DrawScope, dark: Boolean) = with(scope) {
            if (size.minDimension < 2f) return@with
            val u = density
            val accent = accent(dark)
            val white = if (dark) Color(0xFFEEF9F3) else Color.White
            val radius = (6 * u).coerceAtMost(size.minDimension / 2f)
            drawRoundRect(accent.copy(alpha = if (dark) .26f else .22f), Offset(u, u),
                Size(size.width - 2 * u, size.height - 2 * u), CornerRadius(radius), style = Stroke(u))
            drawLine(white.copy(alpha = if (dark) .12f else .56f), Offset(radius, 2 * u),
                Offset((size.width - radius).coerceAtLeast(radius), 2 * u), u * .7f)
        }
    }
    private fun DrawScope.crescent(p: Offset, r: Float, color: Color) {
        val path = Path().apply {
            moveTo(-.15f, -1f)
            cubicTo(-1.43f, -.67f, -1.11f, 1f, 0f, 1f)
            cubicTo(.58f, 1f, .95f, .62f, 1f, .18f)
            cubicTo(.02f, .81f, -.7f, -.25f, -.15f, -1f)
            close()
        }
        translate(p.x, p.y) { scale(r, r, Offset.Zero) { drawPath(path, color) } }
    }
    private fun DrawScope.crystal(center: Offset, radius: Float, color: Color) {
        val path = Path().apply {
            moveTo(center.x, center.y - radius); lineTo(center.x + radius * .7f, center.y)
            lineTo(center.x, center.y + radius); lineTo(center.x - radius * .7f, center.y); close()
        }
        drawPath(path, color)
    }
}
