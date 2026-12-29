package vip.mystery0.spw.xiaoling.host

import java.lang.reflect.Constructor
import java.lang.reflect.Method
import java.lang.reflect.Modifier
import java.lang.reflect.Field
import java.lang.ref.WeakReference
import androidx.compose.runtime.MutableState
import androidx.compose.runtime.snapshots.Snapshot
import androidx.compose.ui.graphics.Color

/** 语义解析原生色板，使用可回滚的状态写入兼容宿主返回值 Hook 缺陷。 */
class NativePaletteBinding private constructor(
    private val constructor: Constructor<*>,
    private val colorNames: List<String>,
    private val getters: List<Method>,
    val lightGetter: Method,
    val darkGetter: Method,
    private val stateFields: List<Field>,
) {
    private data class Saved(val owner: WeakReference<Any>, val originals: MutableMap<Int, Any?>,
        val applied: MutableMap<Int, Any?>)
    private val saved = mutableListOf<Saved>()

    @Suppress("UNCHECKED_CAST")
    private fun state(owner: Any, index: Int) = stateFields[index].get(owner) as MutableState<Any?>

    @Synchronized
    fun applyNative(original: Any, dark: Boolean) {
        val overrides = if (dark) DARK else LIGHT
        saved.removeAll { it.owner.get() == null }
        val record = saved.firstOrNull { it.owner.get() === original }
            ?: Saved(WeakReference(original), mutableMapOf(), mutableMapOf()).also(saved::add)
        val originals = record.originals.toMutableMap()
        val applied = record.applied.toMutableMap()
        Snapshot.global { Snapshot.withMutableSnapshot {
            colorNames.forEachIndexed { index, name ->
                val argb = overrides[name] ?: return@forEachIndexed
                val target = state(original, index)
                val current = target.value
                if (!applied.containsKey(index) || current != applied[index]) {
                    originals[index] = current
                }
                val next = Color((argb shl 32).toULong())
                target.value = next
                applied[index] = next
            }
        }
        }
        record.originals.clear(); record.originals.putAll(originals)
        record.applied.clear(); record.applied.putAll(applied)
    }

    @Synchronized
    fun restoreNative() {
        Snapshot.global { Snapshot.withMutableSnapshot {
            saved.forEach { record -> record.owner.get()?.let { owner ->
                record.originals.forEach { (index, value) ->
                    val target = state(owner, index)
                    // 宿主在最后一次 Hook 后更新了颜色时保留其新值。
                    if (target.value == record.applied[index]) target.value = value
                }
            } }
        }
        }
        saved.clear()
    }
    private data class Cached(val source: List<Long>, val palette: Any)
    private var lightCache: Cached? = null
    private var darkCache: Cached? = null

    @Synchronized
    fun palette(original: Any, dark: Boolean): Any {
        require(constructor.declaringClass.isInstance(original)) { "Unexpected native palette type" }
        val source = getters.map { it.invoke(original) as Long }
        val cached = if (dark) darkCache else lightCache
        if (cached?.source == source) return cached.palette
        val overrides = if (dark) DARK else LIGHT
        val values = colorNames.mapIndexed { index, name -> overrides[name]?.let { it shl 32 } ?: source[index] }
        val result = constructor.newInstance(*values.toTypedArray())
        val next = Cached(source, result)
        if (dark) darkCache = next else lightCache = next
        return result
    }

    @Synchronized
    fun clear() { lightCache = null; darkCache = null }

    companion object {
        val COLOR_NAMES = listOf("highlight", "text", "subText", "background", "subBackground", "popup", "stroke", "onHighlight", "success", "warning", "error")
        // 白天用松石色确保浅底上的文字对比，夜间改用发夹的薄荷色。状态色留给宿主。
        const val DAY_POPUP = 0xFFFFFCF6L
        const val NIGHT_POPUP = 0xFF222D41L
        const val DAY_PAGE = 0xFFF8FAF6L
        const val NIGHT_PAGE = 0xFF111B2CL
        private val LIGHT = mapOf("highlight" to 0xFF176955L, "text" to 0xFF222C3CL,
            "subText" to 0xFF475862L, "background" to DAY_PAGE,
            "subBackground" to 0xDFEDF4F1L, "popup" to DAY_POPUP,
            "stroke" to 0xFFCDDCD7L, "onHighlight" to 0xFFFFFFFFL)
        private val DARK = mapOf("highlight" to 0xFFA7E1C9L, "text" to 0xFFF4F3EFL,
            "subText" to 0xFFC1CCD8L, "background" to NIGHT_PAGE,
            "subBackground" to 0xD91A2639L, "popup" to NIGHT_POPUP,
            "stroke" to 0xFF38495BL, "onHighlight" to 0xFF102C2AL)

        fun discover(reflection: HostReflection): NativePaletteBinding {
            val colors = reflection.type("com.moriafly.salt.ui.SaltColors")
            val dynamic = reflection.type("com.moriafly.salt.ui.SaltDynamicColors")
            val count = colors.declaredConstructors.filter { it.parameterCount >= COLOR_NAMES.size &&
                it.parameterTypes.all { type -> type == Long::class.javaPrimitiveType }
            }.single().parameterCount
            return resolve(colors, dynamic, reflection.constructorParameterNames(colors, count),
                reflection.constructorParameterNames(dynamic, 2))
        }

        fun resolve(colors: Class<*>, dynamic: Class<*>, colorNames: List<String>, dynamicNames: List<String>): NativePaletteBinding {
            require(colorNames.size == colorNames.toSet().size && colorNames.containsAll(COLOR_NAMES)) { "Unexpected palette semantics" }
            require(dynamicNames.size == 2 && dynamicNames.toSet() == setOf("light", "dark")) { "Unexpected dynamic palette semantics" }
            val constructor = colors.declaredConstructors.filter {
                it.parameterCount == colorNames.size && it.parameterTypes.all { p -> p == Long::class.javaPrimitiveType }
            }.single().apply { isAccessible = true }
            val sentinelValues = colorNames.indices.map { (0xFF000001L + it * 0x10101L) shl 32 }
            val lightProbe = constructor.newInstance(*sentinelValues.toTypedArray())
            val darkProbe = constructor.newInstance(*sentinelValues.map { it xor (0x00010100L shl 32) }.toTypedArray())
            val methods = colors.declaredMethods.filter {
                !Modifier.isStatic(it.modifiers) && it.parameterCount == 0 && it.returnType == Long::class.javaPrimitiveType
            }.onEach { it.isAccessible = true }
            val getters = sentinelValues.map { value -> methods.filter { it.invoke(lightProbe) == value }.single() }
            val dynamicConstructor = dynamic.declaredConstructors.filter {
                it.parameterTypes.toList() == listOf(colors, colors)
            }.single().apply { isAccessible = true }
            val probe = dynamicConstructor.newInstance(*dynamicNames.map { if (it == "light") lightProbe else darkProbe }.toTypedArray())
            val paletteGetters = dynamic.declaredMethods.filter {
                // 1.20 的 SaltDynamicColors 还暴露数据类解构函数，它们并非属性读取入口。
                !Modifier.isStatic(it.modifiers) && it.parameterCount == 0 && it.returnType == colors &&
                    it.name != "component1" && it.name != "component2"
            }.onEach { it.isAccessible = true }
            val light = paletteGetters.filter { it.invoke(probe) === lightProbe }.single()
            val dark = paletteGetters.filter { it.invoke(probe) === darkProbe }.single()
            val fields = colors.declaredFields.filter { MutableState::class.java.isAssignableFrom(it.type) }
                .onEach { it.isAccessible = true }
            val states = sentinelValues.map { value -> fields.filter {
                ((it.get(lightProbe) as MutableState<*>).value as? Color)?.value?.toLong() == value
            }.single() }
            return NativePaletteBinding(constructor, colorNames.toList(), getters, light, dark, states)
        }
    }
}
