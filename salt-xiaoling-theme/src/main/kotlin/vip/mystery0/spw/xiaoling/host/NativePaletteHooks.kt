@file:OptIn(com.xuncorp.spw.workshop.api.UnstableSpwWorkshopApi::class)
package vip.mystery0.spw.xiaoling.host

import com.xuncorp.spw.workshop.api.hook.MethodHook
import com.xuncorp.spw.workshop.api.hook.MethodHookParam
import java.lang.reflect.Method
import java.util.concurrent.atomic.AtomicLong

/** 两个普通 getter Hook；通过原生状态通知重绘，停用时回滚。 */
class NativePaletteHooks(private val binding: NativePaletteBinding) : AutoCloseable {
    private val handles = mutableListOf<AutoCloseable>()
    private var active = false
    private var stopped = false
    val lightCalls = AtomicLong()
    val darkCalls = AtomicLong()

    @Synchronized
    fun install(onHit: () -> Unit = {}, onFailure: (Throwable) -> Unit = {}, register: (Method, MethodHook) -> AutoCloseable) {
        check(!stopped && !active && handles.isEmpty()) { "Palette hook session cannot be reused" }
        active = true
        try {
            listOf(binding.lightGetter to false, binding.darkGetter to true).forEach { (method, dark) ->
                handles += register(method, object : MethodHook() {
                    override fun after(call: MethodHookParam) {
                        synchronized(this@NativePaletteHooks) {
                            if (!active || call.throwable != null) return
                            val original = call.result ?: return
                            optionalBinding(onFailure) { binding.applyNative(original, dark) } ?: return
                            onHit()
                            (if (dark) darkCalls else lightCalls).incrementAndGet()
                        }
                    }
                })
            }
        } catch (failure: Throwable) {
            runCatching { close() }.exceptionOrNull()?.let(failure::addSuppressed)
            throw failure
        }
    }

    @Synchronized
    override fun close() {
        active = false
        stopped = true
        var failure: Throwable? = null
        handles.toList().asReversed().forEach { handle ->
            try {
                handle.close()
                handles.remove(handle)
            } catch (error: Throwable) {
                if (failure == null) failure = error else failure.addSuppressed(error)
            }
        }
        binding.restoreNative()
        binding.clear()
        failure?.let { throw it }
    }
}
