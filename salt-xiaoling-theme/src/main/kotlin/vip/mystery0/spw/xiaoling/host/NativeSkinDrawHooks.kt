@file:OptIn(com.xuncorp.spw.workshop.api.UnstableSpwWorkshopApi::class)
package vip.mystery0.spw.xiaoling.host

import androidx.compose.foundation.background
import androidx.compose.runtime.MutableState
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.CornerRadius
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.drawscope.*
import androidx.compose.ui.node.DelegatableNode
import androidx.compose.ui.node.DrawModifierNode
import androidx.compose.ui.node.ModifierNodeElement
import androidx.compose.ui.semantics.SemanticsConfiguration
import androidx.compose.ui.semantics.SemanticsProperties
import com.xuncorp.spw.workshop.api.WorkshopApi
import com.xuncorp.spw.workshop.api.hook.MethodHook
import com.xuncorp.spw.workshop.api.hook.MethodHookParam
import java.lang.reflect.Field
import java.lang.reflect.Method
import java.lang.reflect.Modifier as JModifier
import java.util.concurrent.CancellationException
import java.util.concurrent.ConcurrentHashMap
import java.util.concurrent.atomic.AtomicBoolean

/** 各绘制部位独立降级。对同类故障只记录一次，避免每帧重复写日志。 */
internal class NativeDrawStatus {
    private val failed = ConcurrentHashMap.newKeySet<String>()
    val problems: Set<String> get() = failed.toSet()
    val degraded get() = failed.isNotEmpty()

    fun report(part: String, error: Throwable? = null) {
        if (failed.add(part)) System.err.println("Xiaoling drawing unavailable: $part${error?.let { " ($it)" }.orEmpty()}")
    }

    inline fun <T> attempt(part: String, block: () -> T): T? = try {
        block()
    } catch (e: CancellationException) {
        throw e
    } catch (e: InterruptedException) {
        Thread.currentThread().interrupt()
        throw e
    } catch (e: Exception) {
        report(part, e)
        null
    } catch (e: LinkageError) {
        report(part, e)
        null
    }
}

/** 由公共 Modifier 工厂建立未挂载样本，再按绘制接口解析节点，不依赖实现类名。 */
internal object NativeDrawSample {
    fun node(modifier: Modifier): DrawModifierNode = modifier.foldIn(mutableListOf<DrawModifierNode>()) { nodes, element ->
        if (element is ModifierNodeElement<*>) (element.create() as? DrawModifierNode)?.let(nodes::add)
        nodes
    }.single()

    fun draw(node: DrawModifierNode): Method {
        val contract = DrawModifierNode::class.java.declaredMethods.single {
            it.returnType == Void.TYPE && it.parameterTypes.contentEquals(arrayOf(ContentDrawScope::class.java))
        }
        return node.javaClass.getDeclaredMethod(contract.name, *contract.parameterTypes).also {
            check(JModifier.isPublic(it.modifiers) && !JModifier.isStatic(it.modifiers) && it.returnType == Void.TYPE)
        }
    }

    fun field(sample: Any, type: Class<*>, value: Any): Field = sample.javaClass.declaredFields.single {
        !JModifier.isStatic(it.modifiers) && it.type == type && it.trySetAccessible() &&
            (if (type.isPrimitive) it.get(sample) == value else it.get(sample) === value)
    }
}

/** 背景、弹出层、修饰符更新与进度条相互独立，缺失的入口不影响其它绘制。 */
class NativeSkinDrawHooks private constructor(
    private val status: NativeDrawStatus,
    private val modifier: Method?,
    private val background: Background?,
    private val page: Method?,
    private val popup: Method?,
    private val seek: Seek?
) : AutoCloseable {
    private class Background(val draw: Method, val color: Field)
    private class Seek(val draw: Method, val stateIndex: Int, val path: Method, val point: Method)
    private val handles = mutableListOf<AutoCloseable>()
    @Volatile private var active = false
    @Volatile private var installed = false
    @Volatile private var visualHooks = 0
    @Volatile private var seekInstalled = false
    val available: Boolean get() = if (installed) visualHooks > 0 else page != null || popup != null || seek != null
    val seekAvailable: Boolean get() = if (installed) seekInstalled else seek != null
    val problems: Set<String> get() = status.problems
    val degraded: Boolean get() = status.degraded

    companion object {
        /** 语义树只读。优先使用语义接口，历史版本回退到具有相同两个读取操作的布局节点。 */
        private class PopupTree(val first: Method, val configuration: Method, val parent: Method)
        private val tree by lazy {
            val base = DelegatableNode::class.java
            val ext = base.classLoader.loadClass(base.name + "Kt")
            val candidates = ext.methods.filter {
                JModifier.isStatic(it.modifiers) && it.parameterTypes.contentEquals(arrayOf(base))
            }
            val first = listOf("requireSemanticsInfo", "requireLayoutNode").firstNotNullOf { name ->
                candidates.singleOrNull { it.name == name }
            }
            val type = first.returnType
            val configuration = type.methods.single {
                it.parameterCount == 0 && it.returnType == SemanticsConfiguration::class.java &&
                    !JModifier.isStatic(it.modifiers) && !it.isBridge
            }
            val parent = type.methods.single {
                it.parameterCount == 0 && it.returnType == type && !JModifier.isStatic(it.modifiers) &&
                    it.name.substringBefore('$') in setOf("getParentInfo", "getParent")
            }
            PopupTree(first, configuration, parent)
        }

        fun isPopupNode(node: Any): Boolean {
            if (node !is DelegatableNode || !node.node.isAttached) return false
            val api = tree
            var current = api.first.invoke(null, node)
            while (current != null) {
                val config = api.configuration.invoke(current) as? SemanticsConfiguration
                if (config?.contains(SemanticsProperties.IsPopup) == true ||
                    config?.contains(SemanticsProperties.IsDialog) == true) return true
                current = api.parent.invoke(current)
            }
            return false
        }

        private fun background(): Background {
            val color = Color(0xFF3F856D)
            val sample = NativeDrawSample.node(Modifier.background(color))
            val field = NativeDrawSample.field(sample, Long::class.javaPrimitiveType!!, color.value.toLong())
            val second = Color(0xFF1B2C53)
            check(field.getLong(NativeDrawSample.node(Modifier.background(second))) == second.value.toLong())
            return Background(NativeDrawSample.draw(sample), field)
        }

        /** 只识别先读取背景颜色再调用 DrawScope.drawRect 的分支，不能在完整正文画完后叠图。 */
        private fun rectangle(host: HostReflection, bg: Background): Method {
            val type = bg.draw.declaringClass
            val file = host.classFile(type)
            val body = file.method(bg.draw).instructions()
            val scope = DrawScope::class.java.name.replace('.', '/')
            val target = file.methods().single { part ->
                if (part.descriptor() != file.method(bg.draw).descriptor() || !JModifier.isPrivate(part.access()))
                    return@single false
                val calls = part.instructions().mapNotNull { it.member() }
                val read = calls.indexOfFirst { it.owner() == file.name() && it.name() == bg.color.name && it.descriptor() == "J" }
                val paint = calls.indexOfFirst { it.owner() == scope && it.name().substringBefore('-') == "drawRect" }
                read >= 0 && paint > read && body.count {
                    it.member() == ClassFile.MemberRef(file.name(), part.name(), part.descriptor())
                } == 1
            }
            return host.method(type, target)
        }

        /** 进度条必须同时引用轨道几何、预览点和坐标读取，拒绝其它旧版同名函数。 */
        private fun seek(host: HostReflection): Seek {
            fun type(vararg tokens: String) = host.typesWithMetadata(*tokens).single()
            val owner = type("MiniTimeSeekbar", "MiniTimeHoverPopup")
            val geometry = type("horizontalY", "leftArcTopLeft", "rightArcTopLeft")
            val preview = type("position", "pathPosition", "getPathPosition")
            val position = type("fraction", "point", "distance", "getFraction", "getDistance")
            val file = host.classFile(owner)
            val draw = owner.declaredMethods.single {
                JModifier.isStatic(it.modifiers) && it.parameterTypes.lastOrNull() == ContentDrawScope::class.java &&
                    it.parameterTypes.count { p -> p == geometry } == 1 &&
                    it.parameterTypes.count { p -> p == MutableState::class.java } == 1
            }
            val calls = file.method(draw).instructions().mapNotNull { it.member() }
            fun getter(type: Class<*>, result: Class<*>): Method {
                val target = type.name.replace('.', '/')
                val signature = "()" + result.descriptorString()
                val name = calls.filter { it.owner() == target && it.descriptor() == signature }.map { it.name() }.distinct().single()
                return type.getDeclaredMethod(name).apply {
                    check(!JModifier.isStatic(modifiers) && returnType == result)
                    isAccessible = true
                }
            }
            val path = getter(preview, position)
            val point = getter(position, Long::class.javaPrimitiveType!!)
            return Seek(draw, draw.parameterTypes.indexOf(MutableState::class.java), path, point)
        }

        fun prepare(loader: ClassLoader, host: HostReflection): NativeSkinDrawHooks {
            val status = NativeDrawStatus()
            val setter = status.attempt("modifier") {
                val type = NativeSkinBridge.virtualNode().javaClass
                check(loader.loadClass(type.name) == type)
                type.declaredMethods.single {
                    JModifier.isPublic(it.modifiers) && !JModifier.isStatic(it.modifiers) &&
                        it.parameterTypes.contentEquals(arrayOf(Modifier::class.java)) && it.returnType == Void.TYPE
                }
            }
            val bg = status.attempt("background") { background() }
            val rect = bg?.let { status.attempt("page") { rectangle(host, it) } }
            val popup = bg?.let { status.attempt("popup") { tree; it.draw } }
            return NativeSkinDrawHooks(status, setter, bg, rect, popup, status.attempt("seek") { seek(host) })
        }

        fun popupMode(color: Long): Boolean? = when (color) {
            (NativePaletteBinding.DAY_POPUP shl 32) -> false
            (NativePaletteBinding.NIGHT_POPUP shl 32) -> true
            else -> null
        }

        fun drawPopup(scope: DrawScope, dark: Boolean): Boolean = with(scope) {
            if (size.width < 90 * density || size.height < 24 * density) return false
            val accent = NativeSkinNode.accent(dark)
            val u = density
            drawRoundRect(accent.copy(alpha = .32f), Offset(u, u), Size(size.width - 2 * u, size.height - 2 * u),
                CornerRadius(8 * u), style = Stroke(.8f * u))
            true
        }
    }

    fun install(onHit: () -> Unit, overlay: (DrawScope, Boolean) -> Unit): AutoCloseable {
        check(!active && handles.isEmpty()) { "Drawing hooks already installed" }
        active = true
        val hit = AtomicBoolean(false)
        fun register(part: String, method: Method?, afterDraw: (MethodHookParam) -> Boolean): Boolean {
            if (method == null) return false
            val hook = object : MethodHook() {
                override fun after(call: MethodHookParam) {
                    if (!active || call.throwable != null || call.isOriginalSkipped) return
                    status.attempt(part) {
                        if (afterDraw(call) && hit.compareAndSet(false, true)) onHit()
                    }
                }
            }
            val handle = status.attempt(part) {
                WorkshopApi.hookRegistrar.hookMethod(method.declaringClass.name, method.name,
                    method.parameterTypes.map { it.name }, hook)
            } ?: return false
            handles += handle
            return true
        }
        try {
            register("modifier", modifier) { call ->
                call.thisObject?.let { NativeSkinBridge.onNativeModifierChanged(it) }
                false
            }
            if (register("page", page) { call ->
                val mode = when (background!!.color.getLong(call.thisObject)) {
                    NativePaletteBinding.DAY_PAGE shl 32 -> false
                    NativePaletteBinding.NIGHT_PAGE shl 32 -> true
                    else -> return@register false
                }
                val scope = call.args.firstOrNull() as? ContentDrawScope ?: return@register false
                if (scope.size.width < 320 * scope.density || scope.size.height < 240 * scope.density) return@register false
                overlay(scope, mode)
                true
            }) visualHooks++
            if (register("popup", popup) { call ->
                val mode = popupMode(background!!.color.getLong(call.thisObject)) ?: return@register false
                val node = call.thisObject ?: return@register false
                val scope = call.args.firstOrNull() as? ContentDrawScope ?: return@register false
                isPopupNode(node) && drawPopup(scope, mode)
            }) visualHooks++
            seekInstalled = register("seek", seek?.draw) { call ->
                val binding = seek ?: return@register false
                val preview = (call.args[binding.stateIndex] as? MutableState<*>)?.value ?: return@register false
                if (!binding.path.declaringClass.isInstance(preview)) return@register false
                val packed = binding.point.invoke(binding.path.invoke(preview)) as Long
                val center = Offset(Float.fromBits((packed ushr 32).toInt()), Float.fromBits(packed.toInt()))
                val scope = call.args.lastOrNull() as? ContentDrawScope ?: return@register false
                if (!center.x.isFinite() || !center.y.isFinite()) return@register false
                with(scope) {
                    val r = 4 * density
                    val path = Path().apply {
                        moveTo(center.x, center.y - r); lineTo(center.x + r * .7f, center.y)
                        lineTo(center.x, center.y + r); lineTo(center.x - r * .7f, center.y); close()
                    }
                    drawPath(path, Color(0xFFDAA358))
                    drawPath(path, Color.White.copy(alpha = .9f), style = Stroke(.6f * density))
                }
                true
            }
            if (seekInstalled) visualHooks++
            installed = true
            check(available) { "No active draw hook" }
            return this
        } catch (failure: Throwable) {
            runCatching { close() }.exceptionOrNull()?.let(failure::addSuppressed)
            throw failure
        }
    }

    override fun close() {
        active = false
        installed = true
        visualHooks = 0
        seekInstalled = false
        var failure: Throwable? = null
        handles.toList().asReversed().forEach { handle ->
            try { handle.close(); handles.remove(handle) } catch (error: Throwable) {
                if (failure == null) failure = error else failure.addSuppressed(error)
            }
        }
        failure?.let { throw it }
    }
}
