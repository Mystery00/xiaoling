package vip.mystery0.spw.xiaoling.host

import java.awt.*
import java.awt.event.WindowAdapter
import java.awt.event.WindowEvent
import javax.swing.*
import javax.swing.border.EmptyBorder

/** 自检窗口独立于被检测的 Compose 入口，主界面挂接失败时也能打开。 */
internal class CompatibilityPanel(private val health: HookHealth, private val version: String) {
    private var dialog: JDialog? = null
    fun close() {
        health.stop()
        EventQueue.invokeLater { dialog?.dispose(); dialog = null }
    }
    fun show(art: () -> String, fallback: () -> Unit) {
        EventQueue.invokeLater {
            if (health.closed) return@invokeLater
            val previous = dialog
            if (previous?.isDisplayable == true) {
                previous.toFront()
                return@invokeLater
            }
            optionalBinding({
                System.err.println("Xiaoling diagnostics window unavailable: ${it.javaClass.simpleName}")
                fallback()
            }) { open(art) }
        }
    }
    private fun open(art: () -> String) {
        val owner = KeyboardFocusManager.getCurrentKeyboardFocusManager().activeWindow
        val window = JDialog(owner, "小零 · 兼容性自检", Dialog.ModalityType.MODELESS)
        val dark = health.dark
        fun tone(light: Int, night: Int) = Color(if (dark) night else light)
        val bg = tone(0xF6F9F6, 0x111B2C)
        val card = tone(0xFFFFFF, 0x1B283C)
        val ink = tone(0x1D3037, 0xF4F3EF)
        val muted = tone(0x52666B, 0xB4C5D6)
        val green = tone(0x116752, 0xA7E1C9)
        val amber = tone(0x955215, 0xF8C770)
        val red = tone(0xA43F40, 0xFF9999)
        fun label(value: String, size: Int = 13, color: Color = ink, bold: Boolean = false) =
            JLabel(value).apply {
                font = Font("Microsoft YaHei UI", if (bold) Font.BOLD else Font.PLAIN, size)
                foreground = color
            }
        val page = JPanel(BorderLayout(0, 12)).apply {
            background = bg
            border = EmptyBorder(18, 22, 16, 22)
        }
        val heading = JPanel(BorderLayout(12, 8)).apply { isOpaque = false }
        val title = label("零点调频   /   兼容性自检", 19, green, true)
        val info = label("", 12, muted)
        val summary = label("", 14, ink, true)
        heading.add(title, BorderLayout.WEST)
        heading.add(info, BorderLayout.EAST)
        heading.add(summary, BorderLayout.SOUTH)
        page.add(heading, BorderLayout.NORTH)
        val list = JPanel(GridLayout(0, 1)).apply { background = card }
        fun line(cells: List<JLabel>, header: Boolean = false) {
            val row = JPanel(GridBagLayout()).apply {
                background = if (header) tone(0xE1F1EA, 0x293E4C) else card
                border = EmptyBorder(0, 12, 0, 12)
            }
            val widths = intArrayOf(120, 74, 62, 76, 204)
            cells.forEachIndexed { i, cell ->
                cell.preferredSize = Dimension(widths[i], 33)
                row.add(cell, GridBagConstraints().apply {
                    gridx = i
                    weightx = if (i == 4) 1.0 else 0.0
                    fill = GridBagConstraints.HORIZONTAL
                })
            }
            list.add(row)
        }
        line(listOf("功能", "匹配", "注册", "状态", "适用界面与提示").map { label(it, 12, muted, true) }, true)
        val rows = Part.entries.map { part ->
            listOf(label(part.label, bold = true), label(""), label(""), label("", bold = true),
                label("", 12, muted)).also { line(it) }
        }
        val scroll = JScrollPane(list).apply {
            border = null
            viewport.background = card
            verticalScrollBar.unitIncrement = 32
        }
        page.add(scroll, BorderLayout.CENTER)
        page.add(label("打开对应页面后自动更新。匹配与注册按入口计数，共用入口分项显示。", 12, muted), BorderLayout.SOUTH)
        fun refresh() {
            if (health.closed) { window.dispose(); return }
            info.text = "SPW $version   ·   ${art()}"
            summary.text = health.summary()
            health.rows().forEachIndexed { index, row ->
                val cells = rows[index]
                cells[1].text = row.found.toString()
                cells[2].text = row.installed.toString()
                cells[3].text = row.state.label
                cells[3].foreground = when (row.state) {
                    HookHealth.State.ACTIVE -> green
                    HookHealth.State.LIMITED -> amber
                    HookHealth.State.SKIPPED -> red
                    else -> muted
                }
                val detail = if (row.state == HookHealth.State.LIMITED && row.hit)
                    "已命中 · ${row.detail}" else row.detail
                cells[4].text = detail
                cells[4].toolTipText = detail
            }
        }
        val timer = Timer(900) { refresh() }
        window.addWindowListener(object : WindowAdapter() {
            override fun windowClosed(event: WindowEvent) {
                timer.stop()
                if (window === dialog) dialog = null
            }
        })
        window.defaultCloseOperation = JDialog.DISPOSE_ON_CLOSE
        window.contentPane = page
        val display = GraphicsEnvironment.getLocalGraphicsEnvironment().maximumWindowBounds
        window.setSize(minOf(710, display.width), minOf(615, display.height))
        window.setLocationRelativeTo(owner)
        window.rootPane.registerKeyboardAction({ window.dispose() }, KeyStroke.getKeyStroke("ESCAPE"),
            JComponent.WHEN_IN_FOCUSED_WINDOW)
        refresh()
        if (!health.closed) {
            window.isVisible = true
            dialog = window
            timer.start()
        }
    }
}
