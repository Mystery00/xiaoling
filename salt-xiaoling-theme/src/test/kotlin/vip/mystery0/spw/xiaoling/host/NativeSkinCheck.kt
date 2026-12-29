@file:OptIn(androidx.compose.ui.ExperimentalComposeUiApi::class)
package vip.mystery0.spw.xiaoling.host

import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.combinedClickable
import androidx.compose.foundation.hoverable
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.layout.*
import androidx.compose.runtime.*
import androidx.compose.ui.ImageComposeScene
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.toComposeImageBitmap
import androidx.compose.ui.input.pointer.*
import androidx.compose.ui.layout.onGloballyPositioned
import androidx.compose.ui.unit.dp
import androidx.compose.ui.semantics.popup
import androidx.compose.ui.semantics.semantics

/** 在真实布局中检查虚拟锚点：不能增加间距、改变点击或覆盖后来写入的原生样式。 */
object NativeSkinCheck {
    private class InternalMethodFixture {
        fun `getHead$ui`() = "legacy"
        fun `getHead$org_jetbrains_compose_ui_ui`(argument: String) = argument
        fun `getParent$ui`() = "legacy"
        fun `getParent$org_jetbrains_compose_ui_ui`() = "current"
    }

    /** 原生曲目的手势层和前景标题分属两棵子树，皮肤从前景定位手势层。 */
    private fun checkTrackRowInput() {
        var plays = 0
        var links = 0
        var foreground: Any? = null
        var gesture: Any? = null
        val scene = ImageComposeScene(320, 64) {
            Box(
                Modifier.fillMaxSize()
                    .hoverable(remember { MutableInteractionSource() })
            ) {
                Box(Modifier.matchParentSize()) {
                    Box(
                        Modifier.matchParentSize()
                            .onGloballyPositioned { gesture = NativeSkinBridge.layoutNode(it) }
                            .combinedClickable(
                                interactionSource = remember { MutableInteractionSource() },
                                indication = null,
                                onDoubleClick = { plays++ },
                                onClick = {},
                            )
                    )
                }
                Box {
                    Box(
                        Modifier.fillMaxSize().onGloballyPositioned { coordinates ->
                            foreground = NativeSkinBridge.layoutNode(coordinates)
                        }
                    ) {
                        Box(
                            Modifier.size(48.dp).clickable(
                                interactionSource = remember { MutableInteractionSource() },
                                indication = null,
                            ) { links++ }
                        )
                    }
                }
            }
        }
        fun frame() {
            scene.render().close()
        }
        fun tap(x: Float, time: Long) {
            scene.sendPointerEvent(
                PointerEventType.Press,
                Offset(x, 20f),
                timeMillis = time,
                type = PointerType.Mouse,
                buttons = PointerButtons(isPrimaryPressed = true),
                button = PointerButton.Primary,
            )
            scene.sendPointerEvent(
                PointerEventType.Release,
                Offset(x, 20f),
                timeMillis = time + 20,
                type = PointerType.Mouse,
                buttons = PointerButtons(),
                button = PointerButton.Primary,
            )
            frame()
        }
        fun doubleClick(time: Long) {
            tap(110f, time)
            tap(110f, time + 150)
        }
        val patch = NativeSkinBridge.Patch()
        try {
            repeat(3) { frame() }
            doubleClick(1000)
            check(plays == 1) { "Unstyled track row did not accept double click" }
            val style = NativeSkinStyle(NativeSkinKind.ROW, true)
            check(patch.bind(checkNotNull(foreground), style))
            frame()
            doubleClick(2000)
            check(plays == 2) { "Track skin blocked the native double click" }
            val target = checkNotNull(gesture)
            check(NativeSkinBridge.modifier(target).any { it is NativeSkinElement })
            check(!NativeSkinBridge.modifier(checkNotNull(foreground)).any { it is NativeSkinElement })
            check(patch.bind(checkNotNull(foreground), style.copy(dark = false)))
            frame()
            check(NativeSkinBridge.modifier(target).foldIn(0) { total, item ->
                total + if (item is NativeSkinElement) 1 else 0
            } == 1) { "Track skin accumulated after rebinding" }
            tap(24f, 3000)
            check(links == 1 && plays == 2) { "Track skin changed foreground link handling" }
            patch.restore()
            frame()
            check(!NativeSkinBridge.modifier(target).any { it is NativeSkinElement })
            check(!patch.bind(target, style)) { "Unrecognized row structure was decorated" }
            doubleClick(4000)
            check(plays == 3) { "Track double click failed after skin removal" }
            println("PASS: track double clicks and foreground links survive skin attachment")
        } finally {
            patch.restore()
            scene.close()
        }
    }

    @JvmStatic fun main(args: Array<String>) {
        checkTrackRowInput()
        val fixture = InternalMethodFixture()
        check(NativeSkinComposeApi.method(fixture.javaClass, "getHead").invoke(fixture) == "legacy")
        check(NativeSkinComposeApi.method(fixture.javaClass, "getHead", String::class.java)
            .invoke(fixture, "current") == "current")
        check(runCatching { NativeSkinComposeApi.method(fixture.javaClass, "getParent") }.isFailure)
        check(runCatching { NativeSkinComposeApi.method(fixture.javaClass, "getUnknown") }.isFailure)
        var enabled by mutableStateOf(false)
        var dark by mutableStateOf(false)
        var nativeColor by mutableStateOf(Color.White)
        var clicks = 0
        val positions = mutableListOf<Offset>()
        var firstNode: Any? = null
        val scene = ImageComposeScene(320, 160) {
            Row(horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                Box(Modifier.size(80.dp, 48.dp).background(nativeColor).clickable(
                    interactionSource = remember { MutableInteractionSource() }, indication = null) { clicks++ }
                    .onGloballyPositioned { c -> firstNode = NativeSkinBridge.layoutNode(c) })
                if (enabled) NativeSkinAnchor(NativeSkinStyle(NativeSkinKind.BUTTON, dark))
                Box(Modifier.size(80.dp, 48.dp).onGloballyPositioned { positions += it.localToRoot(Offset.Zero) })
            }
        }
        fun frame() { repeat(4) { scene.render() } }
        fun click() {
            scene.sendPointerEvent(PointerEventType.Press, Offset(30f, 20f), buttons = PointerButtons(isPrimaryPressed = true))
            scene.sendPointerEvent(PointerEventType.Release, Offset(30f, 20f), buttons = PointerButtons())
            frame()
        }
        try {
            frame()
            val native = NativeSkinBridge.modifier(checkNotNull(firstNode))
            check(positions.last() == Offset(92f, 0f))
            enabled = true; frame()
            check(positions.last() == Offset(92f, 0f)) { "Virtual anchor changed native spacing" }
            check(NativeSkinBridge.modifier(firstNode) != native) { "Skin was not attached" }
            click(); check(clicks == 1) { "Decoration consumed native click" }
            dark = true; nativeColor = Color.Yellow; frame()
            check(positions.last() == Offset(92f, 0f))
            click(); check(clicks == 2)
            enabled = false; frame()
            check(NativeSkinBridge.modifier(firstNode).foldIn(false) { found, e -> found || e is NativeSkinElement }.not())
            val pixels = IntArray(320 * 160)
            scene.render().toComposeImageBitmap().readPixels(pixels)
            check(pixels[30 * 320 + 40] == 0xFFFFFF00.toInt()) { "Disable overwrote the latest native background: ${pixels[30 * 320 + 40].toUInt().toString(16)} ${NativeSkinBridge.modifier(firstNode)}" }
            val patch = NativeSkinBridge.Patch()
            patch.bind(firstNode, NativeSkinStyle(NativeSkinKind.BUTTON, false))
            val external = Modifier.size(80.dp, 48.dp).background(Color.Magenta)
            firstNode.javaClass.getMethod("setModifier", Modifier::class.java).invoke(firstNode, external)
            patch.restore()
            check(NativeSkinBridge.modifier(firstNode) === external) { "Rollback overwrote external modification" }
            patch.bind(firstNode, NativeSkinStyle(NativeSkinKind.BUTTON, false))
            val appended = NativeSkinBridge.modifier(firstNode).then(Modifier.background(Color.Cyan))
            firstNode.javaClass.getMethod("setModifier", Modifier::class.java).invoke(firstNode, appended)
            patch.bind(firstNode, NativeSkinStyle(NativeSkinKind.BUTTON, true))
            check(NativeSkinBridge.modifier(firstNode).foldIn(0) { count, element -> count + if (element is NativeSkinElement) 1 else 0 } == 1) { "Skin accumulated after external append" }
            patch.restore()
            check(!NativeSkinBridge.modifier(firstNode).any { it is NativeSkinElement }) { "Skin remained after external append" }
            patch.bind(firstNode, NativeSkinStyle(NativeSkinKind.BUTTON, true))
            val lease = NativeSkinBridge.modifier(firstNode).foldIn<NativeSkinElement?>(null) { found, element -> if (element is NativeSkinElement) element else found }!!.owner
            patch.restore()
            check(!lease.get()) { "Detached cached skin lease remained active" }
            patch.bind(firstNode, NativeSkinStyle(NativeSkinKind.NAV, true,
                selectedBackgrounds = setOf(Color.Magenta.value.toLong())))
            firstNode.javaClass.getMethod("setModifier", Modifier::class.java).invoke(firstNode, external)
            NativeSkinBridge.onNativeModifierChanged(firstNode)
            val refreshed = NativeSkinBridge.modifier(firstNode).foldIn<NativeSkinElement?>(null) { found, element -> if (element is NativeSkinElement) element else found }
            check(refreshed?.style?.selected == true) { "Native self-recomposition lost the selected skin" }
            patch.restore()
            println("PASS: virtual skin preserves native spacing, click, rebind and disable restoration")
        } finally { scene.close() }

        val padded = ImageComposeScene(200, 100) {
            Box {
                Box(Modifier.padding(16.dp).size(100.dp, 50.dp).background(Color.White))
                NativeSkinAnchor(NativeSkinStyle(NativeSkinKind.PANEL, false))
            }
        }
        try {
            repeat(4) { padded.render() }
            val pixels = IntArray(200 * 100)
            padded.render().toComposeImageBitmap().readPixels(pixels)
            check(pixels[25 * 200 + 1] == 0) { "Skin painted over native outer padding" }
            check(pixels[25 * 200 + 17] != 0xFFFFFFFF.toInt()) { "Skin did not follow the native panel boundary" }
            println("PASS: panel border stays inside native outer padding")
        } finally { padded.close() }

        var popup by mutableStateOf(false)
        var box: Any? = null
        val virtual = ImageComposeScene(200, 100) {
            Box(if (popup) Modifier.semantics { popup() } else Modifier) {
                Box(Modifier.size(100.dp, 50.dp).background(Color.White).onGloballyPositioned { box = NativeSkinBridge.layoutNode(it) })
                NativeSkinAnchor(NativeSkinStyle(NativeSkinKind.PANEL, false))
                NativeSkinAnchor(NativeSkinStyle(NativeSkinKind.PANEL, false))
            }
        }
        try {
            repeat(4) { virtual.render() }
            val nodeChain = NativeSkinComposeApi.method(box!!.javaClass, "getNodes").invoke(box)
            var drawNode = NativeSkinComposeApi.method(nodeChain.javaClass, "getHead").invoke(nodeChain)
            while (drawNode != null && drawNode.javaClass.name != "androidx.compose.foundation.BackgroundNode")
                drawNode = NativeSkinComposeApi.method(drawNode.javaClass, "getChild").invoke(drawNode)
            check(drawNode != null)
            check(!NativeSkinDrawHooks.isPopupNode(drawNode)) { "Ordinary white panel was mistaken for a popup" }
            popup = true; repeat(4) { virtual.render() }
            check(NativeSkinDrawHooks.isPopupNode(drawNode)) { "Popup subtree was not recognized" }
            println("PASS: virtual neighbors are ignored and popup scope excludes normal white panels")
        } finally { virtual.close() }

        var selected by mutableStateOf(false)
        var toggles = 0
        val switch = ImageComposeScene(100, 50) {
            Box {
                Box(Modifier.size(44.dp, 24.dp).background(Color.Gray).clickable(
                    interactionSource = remember { MutableInteractionSource() }, indication = null) {
                    selected = !selected; toggles++
                })
                NativeSkinAnchor(NativeSkinStyle(NativeSkinKind.SWITCH, false, selected))
            }
        }
        try {
            var time = System.nanoTime()
            repeat(5) { switch.render(time); time += 16_000_000 }
            switch.sendPointerEvent(PointerEventType.Press, Offset(20f, 12f), buttons = PointerButtons(isPrimaryPressed = true))
            switch.sendPointerEvent(PointerEventType.Release, Offset(20f, 12f), buttons = PointerButtons())
            repeat(25) { switch.render(time); time += 16_000_000 }
            val pixels = IntArray(100 * 50)
            switch.render(time).toComposeImageBitmap().readPixels(pixels)
            check(selected && toggles == 1) { "Styled switch changed the native click contract" }
            check(pixels[17 * 100 + 32] == 0xFFFFFFFF.toInt()) { "Switch thumb animation did not reach the native selected end" }
            println("PASS: native switch click and animated thumb reach the selected endpoint")
        } finally { switch.close() }
    }
}
