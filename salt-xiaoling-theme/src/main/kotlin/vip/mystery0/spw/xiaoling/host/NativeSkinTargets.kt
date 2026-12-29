package vip.mystery0.spw.xiaoling.host

import androidx.compose.runtime.Composer
import androidx.compose.ui.Modifier
import java.lang.reflect.Method
import java.lang.reflect.Modifier as JModifier

/** 语义、参数和单个调用者内唯一调用三重匹配；不保存宿主混淆名。 */
object NativeSkinTargets {
    data class Target(val method: Method, val caller: String, val kind: NativeSkinKind,
                      val coverArgs: Map<String, Int> = emptyMap()) {
        val parameters get() = method.parameterTypes.takeWhile { it != Composer::class.java }.map { it.name }
    }
    fun discover(h: HostReflection): List<Target> {
        val methods = linkedMapOf<Method, NativeSkinKind>()
        fun add(kind: NativeSkinKind, vararg tokens: String, predicate: (List<Class<*>>) -> Boolean) {
            val candidates = optionalBinding { h.typesWithMetadata(*tokens) }.orEmpty()
            val matches = candidates.flatMap { owner -> optionalBinding { owner.declaredMethods.toList() }.orEmpty() }.filter {
                JModifier.isPublic(it.modifiers) && JModifier.isStatic(it.modifiers) &&
                    it.returnType == Void.TYPE && Composer::class.java in it.parameterTypes &&
                    predicate(it.parameterTypes.takeWhile { t -> t != Composer::class.java })
            }
            if (matches.size == 1) methods[matches.single().apply { isAccessible = true }] = kind
            else System.err.println("Xiaoling skin target skipped: ${tokens.toList()}, matches=${matches.size}")
        }
        // 仅装饰可唯一定位的卡片。通用分组沿用宿主边框，避免在每次重组时追溯调用栈。
        add(NativeSkinKind.PANEL, "Card", "io.github.moriafly:ui2") { it.size == 5 }
        add(NativeSkinKind.SWITCH, "Switcher", "BasicSwitcher") { it.size == 2 && it.first() == Boolean::class.javaPrimitiveType }
        add(NativeSkinKind.BUTTON, "BasicButton", "TextButton") { it.size == 10 }
        add(NativeSkinKind.BUTTON, "BasicButton", "TextButton") { it.size == 9 && it.getOrNull(1) == String::class.java }
        add(NativeSkinKind.SLIDER, "Slider", "SliderImpl", "io.github.moriafly:ui2") { it.size == 8 && it.first() == Float::class.javaPrimitiveType }
        add(NativeSkinKind.ROW, "TrackItem", "TrackItemContent") { it.size == 3 }
        add(NativeSkinKind.EMPTY, "EmptyPage", "Voxzen:composeApp") { it.size == 1 }
        add(NativeSkinKind.POPUP, "Surface", "io.github.moriafly:ui2") { it.size == 3 }
        add(NativeSkinKind.COVER, "AudioCoverImage", "Voxzen:composeApp") { it.size == 6 }
        add(NativeSkinKind.PLAYER, "MiniPlayer", "miniPlayerCapsuleSurface") { it.size == 5 }
        add(NativeSkinKind.JACKET, "FullScreenCover", "CoverContentExpandShowLyrics",
            "CoverContentExpandHideLyrics", "Voxzen:composeApp") {
            it.count { p -> p == Modifier::class.java } == 1 && it.count { p -> p == Boolean::class.javaPrimitiveType } >= 3
        }
        add(NativeSkinKind.LOADING, "CircularProgressIndicator", "loadingDispatcher") { it.size == 3 }
        if (methods.isEmpty()) return emptyList()
        val calls = h.externalCallSites(methods.keys)
        return methods.flatMap { (method, kind) ->
            calls.getValue(method).filter {
                it.caller() != method.declaringClass.name && it.count() == 1
            }.mapNotNull {
                val meta = if (kind == NativeSkinKind.JACKET || kind == NativeSkinKind.POPUP) {
                    optionalBinding { h.classFile(Class.forName(it.caller(), false, method.declaringClass.classLoader))
                        .metadataStrings() } ?: return@mapNotNull null
                } else emptyList()
                if (kind == NativeSkinKind.JACKET && ("FloatPlaybackCover" !in meta || "videoVisible" !in meta))
                    return@mapNotNull null
                val selectedKind = if (kind == NativeSkinKind.POPUP) when {
                    "MiniPlayer" in meta -> NativeSkinKind.PLAYER
                    "Tooltip" in meta || "MenuFlyoutContent" in meta || "BlurAdaptiveDialog" in meta -> NativeSkinKind.POPUP
                    else -> null
                } else kind
                val slots = if (kind == NativeSkinKind.JACKET) {
                    val params = method.parameterTypes.takeWhile { t -> t != Composer::class.java }
                    val names = optionalBinding { h.functionParameters(method.declaringClass, "FullScreenCover", params.size) }
                        ?: return@mapNotNull null
                    val indices = listOf("isLyricsVisible", "enabled").associateWith { name -> names.indexOf(name) }
                    if (!indices.values.all { index -> params.getOrNull(index) == Boolean::class.javaPrimitiveType })
                        return@mapNotNull null
                    indices
                } else emptyMap()
                selectedKind?.let { k -> Target(method, it.caller(), k, slots) }
            }
        }
    }
}
