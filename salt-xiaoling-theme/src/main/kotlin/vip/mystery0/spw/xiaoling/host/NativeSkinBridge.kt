package vip.mystery0.spw.xiaoling.host

import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.foundation.background
import androidx.compose.foundation.combinedClickable
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.ui.draw.paint
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.graphics.painter.BitmapPainter
import androidx.compose.ui.layout.LayoutCoordinates
import java.lang.reflect.Method
import java.lang.reflect.Modifier as JModifier
import java.util.concurrent.atomic.AtomicInteger

/** SPW 1.20 更新了 Compose 的模块名。使用语义前缀和参数，并拒绝多义入口。 */
internal object NativeSkinComposeApi {
    fun method(type: Class<*>, base: String, vararg params: Class<*>): Method {
        // Compose 更改模块后缀时保留语义前缀，只接受唯一、参数也一致的实例方法。
        return type.methods.single {
            it.name.substringBefore('$') == base && !it.isBridge &&
                !JModifier.isStatic(it.modifiers) && it.parameterTypes.contentEquals(params)
        }.also { it.isAccessible = true }
    }
}

/** 虚拟节点不参与测量，也不成为 Row/Column 的额外间距项目。 */
@Composable
fun NativeSkinAnchor(style: NativeSkinStyle, onBound: (() -> Unit)? = null, onFailure: ((Throwable) -> Unit)? = null) {
    val anchor = remember { NativeSkinBridge.virtualNode() }
    val patch = remember { NativeSkinBridge.Patch() }
    val failed = remember { java.util.concurrent.atomic.AtomicBoolean(false) }
    fun bind() {
        if (failed.get()) return
        optionalBinding({ error ->
            failed.set(true)
            runCatching { patch.restore() }
            onFailure?.invoke(error)
            System.err.println("Xiaoling local skin node skipped: ${error.javaClass.simpleName}")
        }) { if (patch.bind(NativeSkinBridge.previous(anchor), style)) onBound?.invoke() }
    }
    ComposeNode<Any, Applier<Any>>(factory = { anchor }, update = {})
    SideEffect { bind() }
    LaunchedEffect(anchor, style) {
        withFrameNanos { }
        bind()
    }
    DisposableEffect(Unit) { onDispose { patch.restore() } }
}

/** 仅依赖 Compose 固定类的结构，不使用任何宿主混淆名称。 */
object NativeSkinBridge {
    private fun Modifier.elementClass() = foldIn(emptyList<Class<*>>()) { types, element ->
        types + element.javaClass
    }.single()
    private val combinedClickElement by lazy {
        Modifier.combinedClickable(
            interactionSource = MutableInteractionSource(),
            indication = null,
            onClick = {},
        ).elementClass()
    }
    private val painterElement by lazy { Modifier.paint(BitmapPainter(ImageBitmap(2, 3))).elementClass() }
    private val backgroundElement by lazy { Modifier.background(Color.Black).elementClass() }
    private val enabledField = object : ClassValue<java.util.Optional<java.lang.reflect.Field>>() {
        override fun computeValue(type: Class<*>): java.util.Optional<java.lang.reflect.Field> =
            java.util.Optional.ofNullable(type.declaredFields.singleOrNull { it.name == "enabled" && it.type == Boolean::class.javaPrimitiveType }
                ?.apply { isAccessible = true })
    }
    private val type = Class.forName("androidx.compose.ui.node.LayoutNode")
    private val constructor = type.constructors.single { it.parameterCount == 4 && it.parameterTypes.last().name == "kotlin.jvm.internal.DefaultConstructorMarker" }
    private val parent = type.getDeclaredField("_foldedParent").apply { isAccessible = true }
    private val children = NativeSkinComposeApi.method(type, "getFoldedChildren")
    private val getModifier = type.getMethod("getModifier")
    private val setModifier = type.getMethod("setModifier", Modifier::class.java)
    private val width = type.getMethod("getWidth")
    private val height = type.getMethod("getHeight")
    private val virtual = type.getMethod("isVirtual")
    private val attached = type.getMethod("isAttached")
    private val deactivated = type.getMethod("isDeactivated")
    private val applying = ThreadLocal.withInitial { false }
    private val watchers = java.util.Collections.synchronizedMap(java.util.WeakHashMap<Any, java.lang.ref.WeakReference<Patch>>())
    val bindings = AtomicInteger()

    // 语义 ID 必须由 Compose 原生默认参数生成。固定为 0 会破坏 Owner 的节点注册表。
    fun virtualNode(): Any = constructor.newInstance(true, 0, 2, null)
    fun layoutNode(coordinates: LayoutCoordinates): Any = coordinates.javaClass.getMethod("getLayoutNode").invoke(coordinates)
    fun modifier(node: Any): Modifier = getModifier.invoke(node) as Modifier
    private fun writeModifier(node: Any, modifier: Modifier) {
        val previous = applying.get()
        applying.set(true)
        try { setModifier.invoke(node, modifier) } finally { applying.set(previous) }
    }
    /** 原生组件自身重组不经过外部调用点；仅刷新已登记的局部节点。 */
    fun onNativeModifierChanged(node: Any) {
        if (applying.get()) return
        val patch = watchers[node]?.get() ?: return
        try { patch.refresh() } catch (error: Exception) {
            runCatching { patch.restore() }
            System.err.println("Xiaoling native skin refresh skipped: $error")
        }
    }
    fun previous(anchor: Any): Any? {
        val owner = parent.get(anchor) ?: return null
        val siblings = children.invoke(owner) as List<*>
        val index = siblings.indexOfFirst { it === anchor }
        return if (index > 0) siblings[index - 1]?.takeUnless { virtual.invoke(it) == true } else null
    }
    /** 图标已按原生资源精确识别，只在该图标的祖先中找背景与原生点击同时存在的菜单行。 */
    fun navigationAncestor(coordinates: LayoutCoordinates): Any? {
        var candidate: Any? = parent.get(layoutNode(coordinates))
        while (candidate != null) {
            val chain = modifier(candidate)
            val background = chain.any { it.javaClass == backgroundElement }
            val clickable = chain.any { it.javaClass.simpleName.contains("ClickableElement") }
            if (background && clickable && virtual.invoke(candidate) != true) return candidate
            candidate = parent.get(candidate)
        }
        return null
    }

    /**
     * SPW 1.20.0 把曲目内容和手势分放在兄弟容器中。前景即使只监听悬停也会挡住
     * 底层双击和右键。沿用原有手势节点，找不到唯一匹配时跳过这一行的装饰。
     */
    private fun trackGesture(source: Any): Any? {
        val foreground = parent.get(source) ?: return null
        val row = parent.get(foreground) ?: return null
        val layers = children.invoke(row) as List<*>
        if (layers.size != 2 || layers.last() !== foreground) return null
        val input = layers.singleOrNull { it !== foreground } ?: return null
        val targets = (children.invoke(input) as List<*>).filterNotNull()
        return targets.singleOrNull { target ->
            virtual.invoke(target) != true && modifier(target).any { it.javaClass == combinedClickElement }
        }
    }

    /** 只在已经唯一定位的原生 MiniPlayer 子树中找实际胶囊绘制节点。 */
    private fun capsule(root: Any): Any? {
        val rootWidth = width.invoke(root) as Int
        val rootHeight = height.invoke(root) as Int
        if (rootHeight <= 0 || rootWidth <= rootHeight * 3) return null
        val pending = ArrayDeque<Any>()
        pending.add(root)
        while (pending.isNotEmpty()) {
            val candidate = pending.removeFirst()
            val w = width.invoke(candidate) as Int
            val h = height.invoke(candidate) as Int
            val painted = modifier(candidate).any { element -> element.javaClass.simpleName in setOf("DrawBackgroundElement", "DrawBehindElement", "DrawWithCacheElement", "BackgroundElement") }
            if (candidate !== root && painted && h > 0 && w > h * 3) return candidate
            (children.invoke(candidate) as List<*>).filterNotNull().forEach(pending::addLast)
        }
        return null
    }

    class Patch {
        private var nodeRef: java.lang.ref.WeakReference<Any>? = null
        private var node: Any?
            get() = nodeRef?.get()
            set(value) { nodeRef = value?.let { java.lang.ref.WeakReference(it) } }
        private var owner = java.util.concurrent.atomic.AtomicBoolean(true)
        private var lastStyle: NativeSkinStyle? = null
        private fun strip(current: Modifier): Modifier = current.foldIn(Modifier as Modifier) { result, element ->
            if (element is NativeSkinElement && element.owner === owner) result else result.then(element)
        }
        fun bind(source: Any?, style: NativeSkinStyle): Boolean {
            val target = when {
                source == null -> null
                style.kind == NativeSkinKind.ROW -> trackGesture(source)
                style.kind == NativeSkinKind.PLAYER -> capsule(source)
                else -> source
            }
            if (target == null) { restore(); return false }
            if (virtual.invoke(target) == true || deactivated.invoke(target) == true ||
                attached.invoke(target) != true) { restore(); return false }
            if (target !== node) restore()
            lastStyle = style
            return apply(target, style)
        }
        fun refresh() {
            val target = node ?: return
            if (!owner.get() || attached.invoke(target) != true || deactivated.invoke(target) == true) return
            lastStyle?.let { apply(target, it) }
        }
        private fun apply(target: Any, style: NativeSkinStyle): Boolean {
            val current = modifier(target)
            // 宿主重组或其他模组已经更新时，以最新值为基底，禁止累积旧装饰。
            val base = strip(current)
            val elements = base.foldIn(mutableListOf<Modifier.Element>()) { list, element -> list.apply { add(element) } }
            // 原生外边距必须先执行；描边贴合第一个原生背景，而不是整行的占位范围。
            val background = elements.indexOfFirst { it.javaClass == backgroundElement }
            val nativeEnabled = elements.none { element -> enabledField.get(element.javaClass).orElse(null)?.getBoolean(element) == false }
            val state = style.copy(enabled = style.enabled && nativeEnabled)
            val resolved = if (style.kind == NativeSkinKind.NAV && background >= 0 && style.selectedBackgrounds.isNotEmpty()) {
                val element = elements[background]
                val color = element.javaClass.getDeclaredField("color").apply { isAccessible = true }.getLong(element)
                state.copy(selected = color in style.selectedBackgrounds)
            } else state
            val insertion = if (style.kind == NativeSkinKind.TRANSPORT) {
                val index = elements.indexOfFirst { it.javaClass == painterElement }
                if (index < 0) return false
                index
            } else if (style.kind == NativeSkinKind.CAPTION) 0
            else if (background >= 0) background else elements.size
            var next: Modifier = Modifier
            elements.forEachIndexed { index, element ->
                if (index == insertion) next = next.then(NativeSkinElement(resolved, owner))
                next = next.then(element)
            }
            if (insertion == elements.size) next = next.then(NativeSkinElement(resolved, owner))
            node = target
            watchers[target] = java.lang.ref.WeakReference(this)
            if (current != next) writeModifier(target, next)
            bindings.incrementAndGet()
            return true
        }
        fun restore() {
            // 缓存中的已停用节点不能调用 setModifier；令旧租约失效，即使宿主稍后复用也不绘制。
            owner.set(false)
            node?.let {
                if (watchers[it]?.get() === this) watchers.remove(it)
                val latest = modifier(it)
                if (latest.any { element -> element is NativeSkinElement && element.owner === owner } && deactivated.invoke(it) != true)
                    writeModifier(it, strip(latest))
            }
            node = null
            lastStyle = null
            owner = java.util.concurrent.atomic.AtomicBoolean(true)
        }
    }
}
