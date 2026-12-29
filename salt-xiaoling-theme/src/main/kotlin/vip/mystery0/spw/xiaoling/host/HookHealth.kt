package vip.mystery0.spw.xiaoling.host

import java.util.concurrent.atomic.AtomicBoolean

internal enum class Part(val label: String, val hint: String) {
    COLORS("原生色板", "浅色与深色"),
    BACKDROP("背景插画", "主界面"),
    SIDEBAR("侧栏图标", "歌曲、歌单等"),
    TRANSPORT("播放控制", "显示底部播放条"),
    VOLUME("音量图标", "显示底部播放条"),
    OUTPUT("音频输出", "跟随系统时显示调音推杆"),
    COVER("封面小零", "展开播放页并显示原画或柔和背景"),
    CAPTION("窗口按钮", "标题栏"),
    ICONS("通用图标", "设置、搜索、菜单等"),
    CONTROLS("控件装饰", "开关、滑块、卡片等"),
    PLAYER("迷你播放条", "收起播放页"),
    DRAW("绘制增强", "进度条、弹层等")
}

/** 每次启用一个会话。后台发现、界面绘制和自检窗口分别运行在不同线程。 */
internal class HookHealth {
    private class Slot {
        var found = 0
        var installed = 0
        val hit = AtomicBoolean()
        val notes = linkedSetOf<String>()
    }
    private val slots = Part.entries.map { Slot() }
    @Volatile var scanning = true
        private set
    @Volatile var closed = false
        private set
    @Volatile var dark = false
    private operator fun get(part: Part) = slots[part.ordinal]

    @Synchronized fun matched(part: Part, count: Int = 1) { this[part].found += count }
    @Synchronized fun installed(part: Part, count: Int = 1) { this[part].installed += count }
    @Synchronized fun registered(part: Part): Boolean = this[part].installed > 0
    fun hit(part: Part) {
        val seen = this[part].hit
        if (!closed && !seen.get() && seen.compareAndSet(false, true))
            println("Xiaoling first confirmed hook: $part")
    }

    @Synchronized fun issue(part: Part, note: String, cause: Throwable? = null) {
        if (!closed && this[part].notes.add(note))
            System.err.println("Xiaoling compatibility fallback: $part (${cause?.javaClass?.simpleName ?: "partial"})")
    }
    inline fun <T> attempt(part: Part, note: String, block: () -> T): T? =
        optionalBinding({ issue(part, note, it) }, block)

    enum class State(val label: String) {
        MATCHING("检查中"), READY("待触发"), ACTIVE("已命中"), LIMITED("已降级"), SKIPPED("已跳过")
    }
    data class Row(val part: Part, val found: Int, val installed: Int, val hit: Boolean,
                   val state: State, val detail: String)

    @Synchronized fun rows() = Part.entries.map { part ->
        val slot = this[part]
        val hit = slot.installed > 0 && slot.hit.get()
        val state = when {
            slot.installed == 0 && scanning -> State.MATCHING
            slot.installed == 0 -> State.SKIPPED
            slot.installed < slot.found || slot.notes.isNotEmpty() -> State.LIMITED
            hit -> State.ACTIVE
            else -> State.READY
        }
        val note = slot.notes.joinToString("，").ifEmpty {
            if (state == State.SKIPPED) "未找到兼容入口" else part.hint
        }
        Row(part, slot.found, slot.installed, hit, state, note)
    }
    fun finish() {
        scanning = false
        println("Xiaoling session bindings: " + rows().joinToString { "${it.part}=${it.installed}/${it.found}" })
    }
    fun stop() { closed = true }
    fun summary(): String {
        if (scanning) return "正在检查兼容性…"
        val rows = rows()
        val affected = rows.count { it.state == State.SKIPPED || it.state == State.LIMITED }
        return "已命中 ${rows.count { it.state == State.ACTIVE }} 项  ·  待触发 ${rows.count { it.state == State.READY }} 项  ·  降级或跳过 $affected 项"
    }
}
