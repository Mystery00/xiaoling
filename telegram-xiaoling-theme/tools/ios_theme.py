"""小零的 Telegram iOS 主题。字段对照 TelegramPresentationData 的 PresentationThemeCodable.swift。"""

from pathlib import Path
import re


def _pair(background, foreground):
    return {"bg": background, "fg": foreground}


def _gradient(top, bottom):
    return {"top": top, "bottom": bottom}


def _both(with_wallpaper, without_wallpaper=None):
    return {"withWp": with_wallpaper, "withoutWp": without_wallpaper or with_wallpaper}


def _theme(name: str, p: dict[str, str], dark: bool) -> dict:
    bg, panel, raised, hover, line = (p[k] for k in ("bg", "panel", "raised", "hover", "line"))
    text, muted, icon, accent = (p[k] for k in ("text", "muted", "icon", "accent"))
    button, on_button = p["button"], p["on_button"]
    service, on_service = p["service"], p["on_service"]
    danger, gold, mint = p["danger"], p["gold"], p["mint"]
    surface = "dark" if dark else "light"
    status = "white" if dark else "black"
    glass, disabled = "F2" + panel, "91" + icon
    scrim = "8C06121D" if dark else "48112732"
    selection = p["in_selected"]
    # iOS 接受内置背景、纯色、渐变或 Telegram 的云端壁纸标识。离线文件只写渐变。
    sky = f"172E48 1A3B42 {p['wall']} 282D40" if dark else f"{p['wall']} D0EFE6 E9F1EC F3E9D9"
    positive = "80D9A7" if dark else "10704E"
    check = {"bg": button, "stroke": icon, "fg": on_button}
    field = {"bg": bg, "stroke": line, "placeholder": muted, "primary": text, "control": icon}
    badge = {"badgeFill": button, "badgeStroke": panel, "badgeText": on_button}
    service_label = {
        "bg": service, "primaryText": on_service, "linkHighlight": "45" + mint,
        "scam": "FFCCA5", "dateFillStatic": service, "dateFillFloat": service,
    }

    def bubble(fill, selected, link):
        # 明确指定六个回应色和两种壁纸状态，避免系统蓝或失去对比度的回退色。
        return _both({
            "bg": fill, "gradientBg": fill, "highlightedBg": selected,
            "stroke": "23" + link if dark else "1C" + service,
            "reactionInactiveBg": "1A" + link, "reactionInactiveFg": link,
            "reactionActiveBg": button, "reactionActiveFg": on_button,
            "reactionInactiveMediaPlaceholder": "30" + link,
            "reactionActiveMediaPlaceholder": "30" + on_button,
        })

    def message(side):
        fill = p["outgoing" if side == "out" else "incoming"]
        selected, link, meta = (p[side + k] for k in ("_selected", "_link", "_meta"))
        return {
            "bubble": bubble(fill, selected, link),
            "primaryText": p[side + "_text"], "secondaryText": meta, "linkText": link,
            "linkHighlight": "26" + link, "scam": danger,
            "textHighlight": "73572E" if dark else "FFE2A2",
            "accentText": link, "accentControl": link, "accentControlDisabled": "80" + link,
            "mediaActiveControl": link, "mediaInactiveControl": "70" + link,
            "mediaControlInnerBg": fill, "pendingActivity": meta,
            "fileTitle": link, "fileDescription": meta, "fileDuration": meta,
            "mediaPlaceholder": selected,
            "polls": {
                "radioButton": meta, "radioProgress": link, "highlight": "22" + link,
                "separator": "38" + meta, "bar": link, "barIconForeground": on_button,
                "barPositive": positive, "barNegative": danger,
            },
            "actionButtonsBg": _both(service, panel), "actionButtonsStroke": _both("clear", line),
            "actionButtonsText": _both(on_service, accent),
            "textSelection": "3D" + link, "textSelectionKnob": link,
        }

    return {
        "name": name,
        "basedOn": "nighttinted" if dark else "classic",
        "dark": str(dark).lower(),
        "intro": {
            "statusBar": status, "primaryText": text, "accentText": accent,
            "disabledText": disabled, "startButton": button, "dot": line,
        },
        "passcode": {"bg": _gradient("275255", "101C2C"), "button": "clear"},
        "root": {
            "statusBar": status,
            "tabBar": {
                "background": glass, "separator": line, "icon": icon, "selectedIcon": accent,
                "text": muted, "selectedText": accent, "badgeBackground": button,
                "badgeStroke": panel, "badgeText": on_button,
            },
            "navBar": {
                "button": accent, "disabledButton": disabled,
                "primaryText": text, "secondaryText": muted, "control": icon,
                "accentText": accent, "background": glass, "opaqueBackground": panel,
                "separator": line, **badge,
                "segmentedBg": line, "segmentedFg": raised, "segmentedText": text,
                "segmentedDivider": line, "clearButtonBackground": hover,
                "clearButtonForeground": muted,
            },
            "searchBar": {
                "background": panel, "accent": accent, "inputFill": hover,
                "inputText": text, "inputPlaceholderText": muted, "inputIcon": icon,
                "inputClearButton": muted, "separator": line,
            },
            "keyboard": surface,
        },
        "list": {
            "blocksBg": bg, "modalBlocksBg": bg, "plainBg": panel, "modalPlainBg": panel,
            "primaryText": text, "secondaryText": muted, "disabledText": disabled,
            "accent": accent, "highlighted": accent, "destructive": danger,
            "placeholderText": muted, "itemBlocksBg": panel, "itemModalBlocksBg": panel,
            "itemHighlightedBg": hover, "blocksSeparator": line, "plainSeparator": line,
            "disclosureArrow": icon, "sectionHeaderText": muted, "freeText": muted,
            "freeTextError": danger, "freeTextSuccess": positive, "freeMonoIcon": icon,
            "switch": {
                "frame": line, "handle": "FFFFFF", "content": button,
                "positive": positive, "negative": danger,
            },
            "disclosureActions": {
                "neutral1": _pair(service, on_service), "neutral2": _pair(gold, on_button),
                "destructive": _pair(danger, on_button), "constructive": _pair(positive, on_button),
                "accent": _pair(button, on_button), "warning": _pair(gold, on_button),
                "inactive": _pair(line, text),
            },
            "check": check, "controlSecondary": line, "freeInputField": field,
            "freePlainInputField": field, "mediaPlaceholder": hover,
            "scrollIndicator": "80" + icon, "pageIndicatorInactive": line,
            "inputClearButton": icon,
            "itemBarChart": {"color1": button, "color2": gold, "color3": icon},
            "itemInputField": field,
            "paymentOption": {
                "inactiveFill": hover, "inactiveForeground": muted,
                "activeFill": button, "activeForeground": on_button,
            },
        },
        "chatList": {
            "bg": panel, "itemSeparator": line, "itemBg": panel, "pinnedItemBg": bg,
            "itemHighlightedBg": hover, "pinnedItemHighlightedBg": hover,
            # iPad 分栏没有独立的选中标题前景色，保持列表文字的对比度。
            "itemSelectedBg": selection if dark else "DAF3E9", "title": text, "secretTitle": accent,
            "dateText": muted, "authorName": text, "messageText": muted,
            "messageHighlightedText": accent, "messageDraftText": gold,
            "checkmark": p["check"], "pendingIndicator": icon,
            "failedFill": danger, "failedFg": on_button, "muteIcon": icon,
            "unreadBadgeActiveBg": button, "unreadBadgeActiveText": on_button,
            "unreadBadgeInactiveBg": line, "unreadBadgeInactiveText": text,
            "reactionBadgeActiveBg": gold, "pinnedBadge": icon,
            "pinnedSearchBar": line, "regularSearchBar": hover,
            "sectionHeaderBg": bg, "sectionHeaderText": muted,
            "verifiedIconBg": button, "verifiedIconFg": on_button, "secretIcon": accent,
            "pinnedArchiveAvatar": {"background": _gradient(accent, button), "foreground": on_button},
            "unpinnedArchiveAvatar": {"background": _gradient(hover, line), "foreground": text},
            "onlineDot": positive, "storyUnseen": _gradient(mint, gold),
            "storyUnseenPrivate": _gradient(mint, positive), "storySeen": _gradient(line, line),
        },
        "chat": {
            "defaultWallpaper": sky, "animateMessageColors": "false",
            "message": {
                "incoming": message("in"), "outgoing": message("out"),
                "freeform": bubble(panel, selection, accent),
                "infoPrimaryText": text, "infoLinkText": accent,
                "outgoingCheck": p["check"], "mediaDateAndStatusBg": "AA102236",
                "mediaDateAndStatusText": "FFFFFF",
                "shareButtonBg": _both(service, panel), "shareButtonStroke": _both("clear", line),
                "shareButtonFg": _both(on_service, accent),
                "mediaOverlayControl": _pair("A8102236", "FFFFFF"),
                "selectionControl": check, "deliveryFailed": _pair(danger, on_button),
                "mediaHighlightOverlay": "56" + mint,
                "stickerPlaceholder": _both("55" + service, line),
                "stickerPlaceholderShimmer": _both("40FFFFFF", "22" + icon),
            },
            "serviceMessage": {
                "components": {"withDefaultWp": service_label, "withCustomWp": service_label},
                "unreadBarBg": glass, "unreadBarStroke": line,
                "unreadBarText": accent, "dateText": _both(on_service),
            },
            "inputPanel": {
                "panelBg": glass, "panelBgNoWallpaper": panel, "panelSeparator": line,
                "panelControlAccent": accent, "panelControl_v2": text,
                "panelControlDisabled": disabled, "panelControlDestructive": danger,
                "inputBg": raised, "inputStroke": line, "inputPlaceholder_v2": muted,
                "inputText_v2": text, "inputControl_v2": icon,
                "actionControlBg": button, "actionControlFg": on_button,
                "primaryText": text, "secondaryText": muted, "mediaRecordDot": danger,
                "mediaRecordControl": {"button": button, "micLevel": "39" + button, "activeIcon": on_button},
            },
            "inputMediaPanel": {
                "panelSeparator": line, "panelIcon": icon, "panelHighlightedIconBg": selection,
                "panelHighlightedIcon": accent, "panelContentVibrantOverlay": "99" + muted,
                "panelContentControlVibrantOverlay": "77" + icon,
                "panelContentControlVibrantSelection": "24" + accent,
                "panelContentControlOpaqueOverlay": "38" + muted,
                "panelContentControlOpaqueSelection": "1E" + accent,
                "panelContentVibrantSearchOverlay": "91" + muted,
                "panelContentVibrantSearchOverlaySelected": "A1" + accent,
                "panelContentVibrantSearchOverlayHighlight": "18" + accent,
                "panelContentOpaqueSearchOverlay": muted,
                "panelContentOpaqueSearchOverlaySelected": accent,
                "panelContentOpaqueSearchOverlayHighlight": "20" + accent,
                "stickersBg": bg, "stickersSectionText": muted, "stickersSearchBg": panel,
                "stickersSearchPlaceholder": muted, "stickersSearchPrimary": text,
                "stickersSearchControl": icon, "gifsBg": panel, "bg": glass,
            },
            "inputButtonPanel": {
                "panelBg": bg, "panelSeparator": line, "buttonBg": raised,
                "buttonHighlight": "24" + accent, "buttonStroke": line,
                "buttonHighlightedBg": selection, "buttonHighlightedStroke": icon,
                "buttonText": text,
            },
            "historyNav": {
                "bg": panel, "stroke": line, "fg": accent, "badgeBg": button,
                "badgeStroke": panel, "badgeText": on_button,
            },
        },
        "actionSheet": {
            "dim": scrim, "bgType": surface, "opaqueItemBg": panel, "itemBg": glass,
            "opaqueItemHighlightedBg": hover, "itemHighlightedBg": hover,
            "opaqueItemSeparator": line, "standardActionText": accent,
            "destructiveActionText": danger, "disabledActionText": disabled,
            "primaryText": text, "secondaryText": muted, "controlAccent": accent,
            "inputBg": bg, "inputHollowBg": bg, "inputBorder": line,
            "inputPlaceholder": muted, "inputText": text, "inputClearButton": icon,
            "checkContent": on_button,
        },
        "contextMenu": {
            "dim": scrim, "background": glass, "itemSeparator": line,
            "sectionSeparator": bg, "itemBg": "clear", "itemHighlightedBg": hover,
            "primary": text, "secondary": muted, "destructive": danger, "badgeFill": button,
            "badgeForeground": on_button, "badgeInactiveFill": line,
            "badgeInactiveForeground": text, "extractedTint": panel,
        },
        "notification": {
            "bg": panel, "primaryText": text,
            "expanded": {
                "bgType": surface,
                "navBar": {"background": glass, "primaryText": text, "control": accent, "separator": line},
            },
        },
        "chart": {
            "labels": muted, "helperLines": line, "strongLines": icon, "barStrongLines": icon,
            "detailsText": text, "detailsArrow": accent, "detailsView": raised,
            "rangeViewFrame": button, "rangeViewMarker": on_button,
        },
    }


def _lines(data, indent=""):
    for key, item in data.items():
        if isinstance(item, dict):
            yield f"{indent}{key}:"
            yield from _lines(item, indent + "  ")
        else:
            yield f"{indent}{key}: {item}"


def build(output: Path, name: str, palette: dict[str, str], dark: bool, wallpaper: Path) -> None:
    """输出原生 UTF-8 主题。小零的竖屏原画由外层脚本单独附送。"""
    if not name.strip() or name.strip() != name or len(name.splitlines()) != 1:
        raise ValueError("Invalid iOS theme name")
    output.parent.mkdir(parents=True, exist_ok=True)
    content = "\n".join(_lines(_theme(name, palette, dark))) + "\n"
    output.write_bytes(content.encode("utf-8"))


def parse(data: bytes) -> dict:
    """按 iOS 的双空格缩进读取，并额外拒绝重名、空键、畸形行和异常色值。"""
    root = {}
    stack = [root]
    labels = {
        "basedOn": {"classic", "nighttinted"}, "dark": {"true", "false"},
        "animateMessageColors": {"false"}, "statusBar": {"black", "white"},
        "bgType": {"light", "dark"}, "keyboard": {"light", "dark"},
    }
    for number, line in enumerate(data.decode("utf-8").splitlines(), 1):
        match = re.fullmatch(r"( *)([a-zA-Z]\w*):(?: (\S.*))?", line)
        if not match:
            raise ValueError(f"Invalid iOS theme syntax at line {number}")
        prefix, key, value = match.groups()
        depth, remainder = divmod(len(prefix), 2)
        if remainder or depth >= len(stack):
            raise ValueError(f"Invalid iOS theme indentation at line {number}")
        del stack[depth + 1:]
        current = stack[-1]
        if key in current:
            raise ValueError(f"Duplicate iOS key at line {number}")
        if value is None:
            current[key] = {}
            stack.append(current[key])
            continue
        if key in labels:
            valid = value in labels[key]
        elif key == "defaultWallpaper":
            valid = re.fullmatch(r"(?:[a-fA-F0-9]{6} ){1,3}[a-fA-F0-9]{6}", value)
        else:
            valid = key == "name" or re.fullmatch(r"clear|(?:[a-fA-F0-9]{2}){3,4}", value)
        if not valid:
            raise ValueError(f"Invalid iOS theme value at line {number}")
        current[key] = value
    return root


def check(output: Path, palette: dict[str, str], dark: bool, wallpaper: Path) -> None:
    """解码后逐项核对，捕获错版、损坏或多写的内容。"""
    tree = parse(output.read_bytes())
    if output.suffix != ".tgios-theme" or not isinstance(tree.get("name"), str):
        raise ValueError("Invalid iOS theme file or title")
    if tree != _theme(tree["name"], palette, dark):
        raise ValueError("iOS theme fields do not match the selected palette")
