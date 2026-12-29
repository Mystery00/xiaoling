@file:OptIn(com.xuncorp.spw.workshop.api.UnstableSpwWorkshopApi::class)
package vip.mystery0.spw.xiaoling.host

import androidx.compose.runtime.Composable
import androidx.compose.runtime.Composer
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.CornerRadius
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.drawscope.DrawScope
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.graphics.painter.Painter
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextDecoration
import com.xuncorp.spw.workshop.api.WorkshopApi
import com.xuncorp.spw.workshop.api.hook.ComposableHook
import com.xuncorp.spw.workshop.api.hook.UiHookCall
import java.lang.invoke.MethodType
import java.lang.reflect.Method
import java.lang.reflect.Modifier as JModifier

/** Windows 标题栏用字体绘制按钮符号。保留外层原生按钮的命中区域、系统菜单与悬停底色。 */
internal object NativeCaption {
    private enum class Glyph(val code: Char) {
        MINIMIZE('\uE921'), MAXIMIZE('\uE922'), RESTORE('\uE923'),
        CLOSE('\uE8BB'), FULLSCREEN('\uE92D'), EXIT_FULLSCREEN('\uE92C')
    }

    private val symbols = artwork(null)

    internal fun artwork(onHit: (() -> Unit)?): Map<Char, Painter> =
        Glyph.entries.associate { it.code to CaptionArt(it, onHit) }

    fun painter(text: String): Painter? = text.singleOrNull()?.let(symbols::get)

    internal data class Binding(val caller: Class<*>, val text: Method)

    private fun Method.reference() = ClassFile.MemberRef(
        declaringClass.name.replace('.', '/'), name,
        MethodType.methodType(returnType, parameterTypes.toList()).descriptorString()
    )

    /** 四个按钮入口分别提供一个或两个字形，重组闭包的返回类型不是 void。 */
    private fun checkGlyphs(file: ClassFile, button: Method) {
        val target = button.reference()
        val known = Glyph.entries.associateBy { it.code.code }
        val groups = file.methods().mapNotNull { wrapper ->
            if (!wrapper.descriptor().endsWith(")V")) return@mapNotNull null
            val calls = wrapper.instructions().filter { it.opcode() == 184 && it.member() == target }
            if (calls.isEmpty()) return@mapNotNull null
            val call = calls.single()
            wrapper.instructions().takeWhile { it.offset() < call.offset() }
                .filter { it.opcode() in 18..19 }
                .mapNotNull { (it.operand() as? Int)?.let(known::get) }
                .toSet()
        }
        val expected = setOf(
            setOf(Glyph.MINIMIZE), setOf(Glyph.CLOSE),
            setOf(Glyph.MAXIMIZE, Glyph.RESTORE), setOf(Glyph.FULLSCREEN, Glyph.EXIT_FULLSCREEN)
        )
        check(groups.size == expected.size && groups.toSet() == expected) {
            "Unexpected window button glyph groups"
        }
    }

    /** 只在标题栏语义、字符到文本的转换及唯一调用点全部吻合时允许挂载。 */
    internal fun discover(host: HostReflection): Binding {
        val caller = host.typesWithMetadata("iconGlyph", "iconFontFamily", "isFullscreen", "maximized")
            .singleOrNull() ?: error("Missing or ambiguous window caption metadata")
        val file = host.classFile(caller)
        val button = caller.declaredMethods.singleOrNull { method ->
            val p = method.parameterTypes
            JModifier.isStatic(method.modifiers) && method.returnType == Void.TYPE && p.size == 9 &&
                p[0] == Function0::class.java && p[1] == Char::class.javaPrimitiveType &&
                p[2] == FontFamily::class.java && !p[3].isPrimitive && p[4] == Modifier::class.java &&
                p[5] == Boolean::class.javaPrimitiveType && p[6] == Composer::class.java &&
                p[7] == Integer.TYPE && p[8] == Integer.TYPE
        } ?: error("Missing or ambiguous caption glyph renderer")
        checkGlyphs(file, button)

        val body = file.method(button)
        val stringValue = ClassFile.MemberRef("java/lang/String", "valueOf", "(C)Ljava/lang/String;")
        val conversion = body.instructions().single {
            it.opcode() == 184 && it.member() == stringValue
        }
        val signature = listOf(
            String::class.java, Modifier::class.java, java.lang.Long.TYPE, java.lang.Long.TYPE,
            FontStyle::class.java, FontWeight::class.java, FontFamily::class.java, java.lang.Long.TYPE,
            TextDecoration::class.java, TextAlign::class.java, java.lang.Long.TYPE, Integer.TYPE,
            Boolean::class.javaPrimitiveType, Integer.TYPE, Integer.TYPE, Function1::class.java,
            TextStyle::class.java, Composer::class.java, Integer.TYPE, Integer.TYPE, Integer.TYPE
        )
        val targets = host.typesWithMetadata("text", "fontFamily", "softWrap", "minLines", "onTextLayout")
            .flatMap { it.declaredMethods.asList() }
            .filter {
                JModifier.isStatic(it.modifiers) && it.returnType == Void.TYPE &&
                    it.parameterTypes.toList() == signature
            }.associateBy { it.reference() }
        val textCall = body.instructions().single {
            it.offset() > conversion.offset() && it.opcode() == 184 && it.member() in targets
        }
        // Workshop 以整个调用类为范围查找目标，同类的其他函数也不能再次调用。
        check(file.methods().sumOf { method ->
            method.instructions().count { it.member() == textCall.member() }
        } == 1) { "Ambiguous window caption text invocation" }
        return Binding(caller, targets.getValue(textCall.member()))
    }

    fun install(binding: Binding, onHit: () -> Unit, isActive: () -> Boolean): AutoCloseable {
        val (caller, text) = binding
        val buttons = artwork {
            if (isActive()) onHit()
        }
        return WorkshopApi.hookRegistrar.afterComposable(text.declaringClass.name, text.name, caller.name,
            text.parameterTypes.takeWhile { it != Composer::class.java }.map { it.name }, 50, object : ComposableHook() {
                @Composable override fun Content(call: UiHookCall) {
                    if (!isActive()) return
                    val label = call.arguments.firstOrNull() as? String ?: return
                    val art = label.singleOrNull()?.let(buttons::get) ?: return
                    NativeSkinAnchor(NativeSkinStyle(NativeSkinKind.CAPTION, dark = false, control = art))
                }
            })
    }

    private val ink = Color(0xFF081D31)
    private val cream = Color(0xFFFFF7E4)
    private val mint = Color(0xFF7AF5C2)
    private val gold = Color(0xFFFFD071)
    private val coral = Color(0xFFFF8277)

    private class CaptionArt(private val glyph: Glyph, private val onHit: (() -> Unit)?) : Painter() {
        override val intrinsicSize = Size(20f, 20f)

        override fun DrawScope.onDraw() {
            // 原文字宽约 10sp，围绕字形中心绘制，避免改变窗口原生按钮间距。
            val u = minOf(density, size.minDimension / 10f)
            if (u <= 0f) return
            fun point(x: Float, y: Float) = center + Offset((x - 10f) * u, (y - 10f) * u)
            fun line(color: Color, width: Float, x1: Float, y1: Float, x2: Float, y2: Float) =
                drawLine(color, point(x1, y1), point(x2, y2), width * u, StrokeCap.Round)

            fun window(x: Float, y: Float, side: Float, accent: Color) {
                val start = point(x, y)
                val extent = Size(side * u, side * u)
                val corner = CornerRadius(2.2f * u)
                drawRoundRect(ink, start, extent, corner)
                drawRoundRect(ink, start, extent, corner, style = Stroke(4.2f * u))
                drawRoundRect(accent, start, extent, corner, style = Stroke(2.15f * u))
                line(cream, 1f, x + 1.8f, y - .3f, x + side * .56f, y - .3f)
            }

            when (glyph) {
                Glyph.MINIMIZE -> {
                    line(ink, 5.2f, 4f, 11f, 16f, 11f)
                    line(gold, 2.8f, 4f, 11f, 16f, 11f)
                    line(cream, 1f, 4f, 10.5f, 10f, 10.5f)
                }
                Glyph.MAXIMIZE -> window(4f, 4f, 12f, mint)
                Glyph.RESTORE -> {
                    window(7f, 3f, 10f, gold)
                    window(3f, 7f, 10f, mint)
                }
                Glyph.CLOSE -> {
                    fun cross(color: Color, width: Float) {
                        line(color, width, 4.8f, 4.8f, 15.2f, 15.2f)
                        line(color, width, 4.8f, 15.2f, 15.2f, 4.8f)
                    }
                    cross(ink, 5.2f)
                    cross(coral, 2.8f)
                    line(cream, 1.1f, 4.7f, 4.5f, 7f, 6.8f)
                }
                Glyph.FULLSCREEN, Glyph.EXIT_FULLSCREEN -> {
                    // 进出全屏时翻转四角的开口，保留统一的方形轮廓。
                    val outer = if (glyph == Glyph.FULLSCREEN) 7f else 3f
                    val inner = 10f - outer
                    for (i in 0..3) {
                        val x = if (i and 1 == 0) -1f else 1f
                        val y = if (i < 2) -1f else 1f
                        val a = 10f + outer * x
                        val b = 10f + outer * y
                        fun corner(color: Color, width: Float) {
                            line(color, width, a, b, 10f + inner * x, b)
                            line(color, width, a, b, a, 10f + inner * y)
                        }
                        corner(ink, 4f)
                        corner(if (i == 1) gold else mint, 2f)
                    }
                }
            }
            onHit?.invoke()
        }
    }
}
