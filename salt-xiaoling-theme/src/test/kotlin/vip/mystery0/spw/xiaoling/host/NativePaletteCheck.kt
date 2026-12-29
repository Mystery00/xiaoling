@file:OptIn(com.xuncorp.spw.workshop.api.UnstableSpwWorkshopApi::class)
package vip.mystery0.spw.xiaoling.host

import com.xuncorp.spw.workshop.api.hook.MethodHook
import com.xuncorp.spw.workshop.api.hook.MethodHookParam
import java.lang.reflect.Method

/** 用真实字段和 getter 验证色板替换，不启动宿主。 */
class PaletteFixture(highlight: Long, text: Long, subText: Long, background: Long, subBackground: Long, popup: Long, stroke: Long, onHighlight: Long, success: Long, warning: Long, error: Long) {
    private val highlightState = androidx.compose.runtime.mutableStateOf(androidx.compose.ui.graphics.Color(highlight.toULong()))
    var highlight: Long
        get() = highlightState.value.value.toLong()
        set(value) { highlightState.value = androidx.compose.ui.graphics.Color(value.toULong()) }
    private val textState = androidx.compose.runtime.mutableStateOf(androidx.compose.ui.graphics.Color(text.toULong()))
    var text: Long
        get() = textState.value.value.toLong()
        set(value) { textState.value = androidx.compose.ui.graphics.Color(value.toULong()) }
    private val subTextState = androidx.compose.runtime.mutableStateOf(androidx.compose.ui.graphics.Color(subText.toULong()))
    var subText: Long
        get() = subTextState.value.value.toLong()
        set(value) { subTextState.value = androidx.compose.ui.graphics.Color(value.toULong()) }
    private val backgroundState = androidx.compose.runtime.mutableStateOf(androidx.compose.ui.graphics.Color(background.toULong()))
    var background: Long
        get() = backgroundState.value.value.toLong()
        set(value) { backgroundState.value = androidx.compose.ui.graphics.Color(value.toULong()) }
    private val subBackgroundState = androidx.compose.runtime.mutableStateOf(androidx.compose.ui.graphics.Color(subBackground.toULong()))
    var subBackground: Long
        get() = subBackgroundState.value.value.toLong()
        set(value) { subBackgroundState.value = androidx.compose.ui.graphics.Color(value.toULong()) }
    private val popupState = androidx.compose.runtime.mutableStateOf(androidx.compose.ui.graphics.Color(popup.toULong()))
    var popup: Long
        get() = popupState.value.value.toLong()
        set(value) { popupState.value = androidx.compose.ui.graphics.Color(value.toULong()) }
    private val strokeState = androidx.compose.runtime.mutableStateOf(androidx.compose.ui.graphics.Color(stroke.toULong()))
    var stroke: Long
        get() = strokeState.value.value.toLong()
        set(value) { strokeState.value = androidx.compose.ui.graphics.Color(value.toULong()) }
    private val onHighlightState = androidx.compose.runtime.mutableStateOf(androidx.compose.ui.graphics.Color(onHighlight.toULong()))
    var onHighlight: Long
        get() = onHighlightState.value.value.toLong()
        set(value) { onHighlightState.value = androidx.compose.ui.graphics.Color(value.toULong()) }
    private val successState = androidx.compose.runtime.mutableStateOf(androidx.compose.ui.graphics.Color(success.toULong()))
    var success: Long
        get() = successState.value.value.toLong()
        set(value) { successState.value = androidx.compose.ui.graphics.Color(value.toULong()) }
    private val warningState = androidx.compose.runtime.mutableStateOf(androidx.compose.ui.graphics.Color(warning.toULong()))
    var warning: Long
        get() = warningState.value.value.toLong()
        set(value) { warningState.value = androidx.compose.ui.graphics.Color(value.toULong()) }
    private val errorState = androidx.compose.runtime.mutableStateOf(androidx.compose.ui.graphics.Color(error.toULong()))
    var error: Long
        get() = errorState.value.value.toLong()
        set(value) { errorState.value = androidx.compose.ui.graphics.Color(value.toULong()) }
}
class DynamicFixture(val light: PaletteFixture, val dark: PaletteFixture)
data class DynamicDataFixture(val light: PaletteFixture, val dark: PaletteFixture)
class AmbiguousDynamicFixture(val light: PaletteFixture, val dark: PaletteFixture) {
    fun duplicateLight(): PaletteFixture = light
}

object NativePaletteCheck {
    @JvmStatic
    fun main(args: Array<String>) {
        val binding = NativePaletteBinding.resolve(PaletteFixture::class.java, DynamicFixture::class.java,
            NativePaletteBinding.COLOR_NAMES, listOf("light", "dark"))
        val dataBinding = NativePaletteBinding.resolve(PaletteFixture::class.java, DynamicDataFixture::class.java,
            NativePaletteBinding.COLOR_NAMES, listOf("light", "dark"))
        check(dataBinding.lightGetter.name == "getLight" && dataBinding.darkGetter.name == "getDark")
        val original = PaletteFixture(1,2,3,4,5,6,7,8,9,10,11)
        val light = binding.palette(original, false) as PaletteFixture
        val dark = binding.palette(original, true) as PaletteFixture
        check(light.highlight == (0xFF176955L shl 32)) { "Expected packed sRGB pine green" }
        check(light.background != dark.background)
        check((light.background ushr 56) == 255L && (dark.background ushr 56) == 255L) {
            "Plugin pages must hide their underlying configuration screen"
        }
        check(original.highlight == 1L && original.background == 4L)
        check(light.success == 9L && light.warning == 10L && light.error == 11L)
        check(binding.palette(original, false) === light)
        val changed = PaletteFixture(1,2,3,4,5,6,7,8,19,20,21)
        check((binding.palette(changed, false) as PaletteFixture).success == 19L)
        check(runCatching { NativePaletteBinding.resolve(PaletteFixture::class.java, DynamicFixture::class.java,
            NativePaletteBinding.COLOR_NAMES.reversed(), listOf("light", "light")) }.isFailure)
        check(runCatching { NativePaletteBinding.resolve(PaletteFixture::class.java, AmbiguousDynamicFixture::class.java,
            NativePaletteBinding.COLOR_NAMES, listOf("light", "dark")) }.isFailure)
        check(runCatching { NativePaletteBinding.resolve(PaletteFixture::class.java, DynamicFixture::class.java,
            NativePaletteBinding.COLOR_NAMES.dropLast(1), listOf("light", "dark")) }.isFailure)
        // 模拟宿主调整构造参数次序：覆盖值按 Metadata 语义映射，而非固定下标。
        val reordered = NativePaletteBinding.resolve(PaletteFixture::class.java, DynamicFixture::class.java,
            NativePaletteBinding.COLOR_NAMES.reversed(), listOf("dark", "light"))
        val reorderedLight = reordered.palette(original, false) as PaletteFixture
        check(reorderedLight.error == (0xFF176955L shl 32) && reorderedLight.highlight == 1L)
        check(reordered.lightGetter.name == "getDark")

        val callbacks = mutableListOf<Pair<Method, MethodHook>>()
        val closed = mutableListOf<Int>()
        val hooks = NativePaletteHooks(binding)
        hooks.install { method, callback ->
            val index = callbacks.size
            callbacks += method to callback
            AutoCloseable { closed += index }
        }
        val call = FakeCall(callbacks[0].first, original)
        callbacks[0].second.after(call)
        check(call.result === original && original.highlight == (0xFF176955L shl 32))
        val darkCall = FakeCall(callbacks[1].first, original)
        callbacks[1].second.after(darkCall)
        check((darkCall.result as PaletteFixture).highlight == (0xFFA7E1C9L shl 32))
        hooks.close()
        check(closed == listOf(1,0))
        check(original.highlight == 1L && original.background == 4L)
        val late = FakeCall(callbacks[0].first, original)
        callbacks[0].second.after(late)
        check(late.result === original)
        hooks.close()
        check(closed.size == 2)
        var rolledBack = false
        var registrations = 0
        check(runCatching {
            NativePaletteHooks(binding).install { _, _ ->
                if (++registrations == 2) error("Injected registration failure")
                AutoCloseable { rolledBack = true }
            }
        }.isFailure)
        check(rolledBack)
        var closeAttempts = 0
        val retryHooks = NativePaletteHooks(binding)
        retryHooks.install { _, _ -> AutoCloseable {
            if (++closeAttempts == 1) error("Injected transient close failure")
        } }
        check(runCatching { retryHooks.close() }.isFailure)
        retryHooks.close()
        check(closeAttempts == 3) { "Failed handles must remain available for cleanup retry" }
        binding.applyNative(original, false)
        original.text = 999L
        binding.restoreNative()
        check(original.highlight == 1L && original.text == 999L)
        binding.applyNative(original, false)
        original.text = 888L
        binding.applyNative(original, false)
        binding.restoreNative()
        check(original.text == 888L)
        val outer = androidx.compose.runtime.snapshots.Snapshot.takeMutableSnapshot()
        try {
            outer.enter { binding.applyNative(original, false) }
            binding.restoreNative()
            outer.apply().check()
            check(original.highlight == 1L) { "Late composition must not resurrect theme after stop" }
        } finally { outer.dispose() }
        println("PASS: native palette state writes, semantic colors, rollback, external updates, late snapshots and hook cleanup")
    }

    private class FakeCall(override val method: Method, original: Any) : MethodHookParam() {
        private var value: Any? = original
        override val result: Any? get() = value
        override val thisObject: Any? = null
        override val args: Array<Any?> = emptyArray()
        override val throwable: Throwable? = null
        override val isOriginalSkipped = false
        override fun setResult(result: Any?) { value = result }
        override fun setThrowable(throwable: Throwable) { throw throwable }
        override fun invokeOriginal(): Any? = value
    }
}
