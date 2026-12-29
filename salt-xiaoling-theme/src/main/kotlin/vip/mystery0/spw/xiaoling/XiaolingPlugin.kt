@file:OptIn(com.xuncorp.spw.workshop.api.UnstableSpwWorkshopApi::class)

package vip.mystery0.spw.xiaoling

import vip.mystery0.spw.xiaoling.host.*
import java.util.concurrent.CancellationException
import com.xuncorp.spw.workshop.api.PluginContext
import com.xuncorp.spw.workshop.api.PluginPermission
import com.xuncorp.spw.workshop.api.SpwPlugin
import com.xuncorp.spw.workshop.api.WorkshopApi
import com.xuncorp.spw.workshop.api.config.ConfigHelper
import vip.mystery0.spw.xiaoling.host.NativeThemeIntegration.Artwork
import java.util.concurrent.Executors

/** 定制原生视觉；页面、导航和播放行为全部由宿主管理。 */
class XiaolingPlugin(context: PluginContext) : SpwPlugin(context) {
    private val lock = Any()
    private var running = false
    private var hooks: NativePaletteHooks? = null
    @Volatile private var mascot: NativeThemeIntegration? = null
    private var worker: java.util.concurrent.ExecutorService? = null
    private var health = HookHealth()
    private var panel: CompatibilityPanel? = null
    private var preferences: ConfigHelper? = null

    override fun start() = synchronized(lock) {
        check(!running) { "Xiaoling is already running" }
        // 上次清理失败时先回收残留句柄，禁止新会话覆盖旧会话。
        hooks?.close()
        hooks = null
        mascot?.close()
        mascot = null
        if (!WorkshopApi.manager.isPermissionGranted(PluginPermission.CLASS_TRANSFORM)) {
            WorkshopApi.ui.toast("请先为小零勾选「允许修改应用行为与界面」再启用主题。", WorkshopApi.Ui.ToastType.Warning)
            return@synchronized
        }
        running = true
        current = this
        preferences = runCatching { WorkshopApi.manager.createConfigManager().getConfig() }
            .onFailure { System.err.println("Xiaoling preferences unavailable: $it") }.getOrNull()
        val saved = runCatching {
            val name = preferences?.get("artwork", Artwork.LISTEN.name)
            Artwork.entries.firstOrNull { it.name == name }
        }.getOrNull() ?: Artwork.LISTEN
        val report = HookHealth()
        health = report
        panel = CompatibilityPanel(report, pluginContext.spwVersion)
        val executor = Executors.newSingleThreadExecutor { task ->
            Thread(task, "xiaoling-palette-discovery").apply { isDaemon = true }
        }
        worker = executor
        executor.execute {
            try {
                val loader = javaClass.classLoader
                val host = NativeHost.discover(loader)
                val binding = report.attempt(Part.COLORS, "未能确认原生色板") {
                    NativePaletteBinding.discover(host)
                }
                if (binding != null) report.matched(Part.COLORS, 2)
                val prepared = optionalBinding({ failure ->
                    Part.entries.filter { it != Part.COLORS }.forEach {
                        report.issue(it, "无法准备界面资源", failure)
                    }
                }) { NativeThemeIntegration.prepare(loader, host, binding, report) }
                synchronized(lock) {
                    if (!running || worker !== executor) return@synchronized
                    val paletteActive = if (binding == null) false else report.attempt(Part.COLORS, "注册失败") {
                        val session = NativePaletteHooks(binding)
                        hooks = session
                        session.install({ report.hit(Part.COLORS) }, { report.issue(Part.COLORS, "色板更新失败", it) }) { method, callback ->
                            WorkshopApi.hookRegistrar.hookMethod(method.declaringClass.name,
                                method.name, method.parameterTypes.map { it.name }, callback)
                        }
                        report.installed(Part.COLORS, 2)
                        true
                    } == true
                    if (prepared != null) {
                        prepared.artwork = saved
                        mascot = prepared
                        prepared.install(host)
                    }
                    if (!paletteActive || prepared?.hasBackground != true) {
                        WorkshopApi.ui.toast("部分功能不可用，请在主题配置中查看「兼容性自检」。", WorkshopApi.Ui.ToastType.Warning)
                    }
                }
            } catch (_: CancellationException) {
                // 用户停用时结束扫描，旧会话不得更新新会话的状态。
            } catch (failure: Throwable) {
                if (failure !is Exception && failure !is LinkageError) throw failure
                if (!report.closed) {
                    report.rows().filter { it.installed == 0 }.forEach { report.issue(it.part, "宿主解析中断", failure) }
                    WorkshopApi.ui.toast("小零兼容性检查未完成，请查看自检结果。", WorkshopApi.Ui.ToastType.Warning)
                }
            } finally {
                if (!report.closed) report.finish()
                executor.shutdown()
            }
        }
    }

    override fun stop(): Unit = synchronized(lock) {
        running = false
        panel?.close()
        panel = null
        preferences = null
        if (current === this) current = null
        worker?.shutdownNow()
        worker = null
        val previous = hooks
        var mascotFailure: Throwable? = null
        try { mascot?.close(); mascot = null } catch (failure: Throwable) { mascotFailure = failure }
        try {
            // 清理失败保留句柄；先重试一次，持续失败交由宿主停用流程报告。
            try { previous?.close() } catch (first: Exception) {
                try { previous?.close() } catch (second: Exception) {
                    second.addSuppressed(first)
                    throw second
                }
            }
            hooks = null
            println("Xiaoling native palette hooks removed")
            mascotFailure?.let { throw it }
        } finally {
            health.stop()
        }
    }

    override fun delete() = stop()

    private fun showNativeStatus() = synchronized(lock) {
        val report = health
        panel?.show({
            val visual = if (report.closed) null else mascot
            visual?.syncHealth()
            if (visual?.hasBackground == true) "${visual.artwork.label}背景" else "原生背景"
        }) { WorkshopApi.ui.toast(report.summary(), WorkshopApi.Ui.ToastType.Warning) }
        Unit
    }

    private fun cycleBackground() = synchronized(lock) {
        val visual = mascot ?: return@synchronized showNativeStatus()
        if (!visual.hasBackground) return@synchronized showNativeStatus()
        val choices = Artwork.entries
        val next = choices[(visual.artwork.ordinal + 1) % choices.size]
        visual.artwork = next
        val saved = runCatching {
            preferences?.let { it.set("artwork", next.name); it.save() } == true
        }.onFailure { System.err.println("Xiaoling preference save failed: $it") }.getOrDefault(false)
        val suffix = if (saved) "" else "（仅本次有效）"
        WorkshopApi.ui.toast("已切换至${next.label}背景$suffix", WorkshopApi.Ui.ToastType.Success)
    }

    companion object {
        @Volatile private var current: XiaolingPlugin? = null
        @JvmStatic fun showStatus() { current?.showNativeStatus() }
        @JvmStatic fun switchArtwork() { current?.cycleBackground() }
    }
}
