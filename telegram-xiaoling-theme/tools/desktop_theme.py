"""小零的 Telegram Desktop 主题。公开入口为 build 和 check。

打包规则见 tdesktop 的 window/themes/window_theme.{cpp,h}。
颜色键对应 desktop-app/lib_ui 的 ui/colors.palette（606f5420a4c3）。
所有键都写入实际色值，旧版客户端会自动忽略还不认识的键。
"""
from __future__ import annotations

from hashlib import sha256
from io import BytesIO
from pathlib import Path
import re
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from PIL import Image


_SCHEME = "colors.tdesktop-theme"
_PHOTO = "background.jpg"
_MIB = 1024 * 1024
# 将上游全部颜色键排序、以单个空格连接后的摘要，防止拼写错误漏过检查。
_KEYS_SHA = "13d1d9426f508b6f137a93323e37c7fe9127cb4bac660dfc052b8d9b35388ff0"


def _mix(a: str, b: str, t: float) -> str:
    """从颜色 a 向 b 混合，t 为 b 的占比。"""
    return bytes(round(x * (1 - t) + y * t)
                 for x, y in zip(bytes.fromhex(a), bytes.fromhex(b))).hex().upper()


def _colors(p: dict[str, str], dark: bool) -> dict[str, str]:
    colors: dict[str, str] = {}

    def put(rgb: str, keys: str) -> None:
        for key in keys.split():
            if key in colors:
                raise ValueError(f"Duplicate color mapping: {key}")
            colors[key] = rgb.upper()

    def pick(light: str, night: str) -> str:
        return night if dark else light

    white, black = "FFFFFF", "000000"
    bg, panel, raised = p["bg"], p["panel"], p["raised"]
    hover, line = p["hover"], p["line"]
    text, muted, icon = p["text"], p["muted"], p["icon"]
    link, button, button_ink = p["accent"], p["button"], p["on_button"]
    active, active_ink, active_hint = p["active"], p["on_active"], p["active_muted"]
    gold, mint, danger = p["gold"], p["mint"], p["danger"]
    ripple = _mix(hover, link, .13)
    button_over = _mix(button, white if dark else black, .12)
    button_press = _mix(button, white if dark else black, .24)
    hint_over = _mix(muted, text, .14)
    disabled = _mix(icon, panel, .50)
    badge_mute = pick("63787E", "9FB7C4")
    error_fill = "BD3A52"
    success = pick("157554", "80DEB4")
    shadow = pick("153E49", "020C16")

    # 纸白与蓝黑为窗口基色，悬停层和分隔线带少量薄荷色。
    put(panel, "windowBg lightButtonBg menuBg filterInputActiveBg boxBg boxSearchBg "
               "contactsBg introBg dialogsBg topBarBg emojiPanBg historyToDownBg "
               "historyComposeAreaBg historyPinnedBg historyReplyBg historyComposeButtonBg "
               "mainMenuBg mediaPlayerBg mediaviewFileBg notificationBg")
    put(text, "windowFg windowFgOver windowBoldFg windowBoldFgOver menuSubmenuArrowFg "
              "botKbColor tooltipFg titleFgActive boxTextFg boxTitleFg contactsNameFg "
              "introTitleFg dialogsNameFg dialogsChatIconFg dialogsArchiveFg "
              "dialogsNameFgOver dialogsChatIconFgOver dialogsArchiveFgOver "
              "historyComposeAreaFg notificationsBoxMonitorFg mediaviewFileNameFg")
    put(bg, "windowShadowFgFallback filterInputInactiveBg titleBg titleBgActive "
            "boxDividerBg emojiPanCategories searchedBarBg")
    put(raised, "tooltipBg historyUnreadBarBg")
    put(hover, "windowBgOver lightButtonBgOver menuBgOver botKbBg contactsBgOver "
               "dialogsBgOver historyToDownBgOver historyComposeButtonBgOver")
    put(ripple, "windowBgRipple lightButtonBgRipple menuBgRipple botKbDownBg "
                "dialogsRippleBg historyToDownBgRipple historyComposeButtonBgRipple")
    put(muted, "windowSubTextFg placeholderFg titleFg boxTitleAdditionalFg "
               "contactsStatusFg introDescriptionFg dialogsDateFg dialogsTextFg "
               "emojiPanHeaderFg historyComposeAreaFgService mediaviewFileSizeFg "
               "rankUserFg")
    put(hint_over, "windowSubTextFgOver placeholderFgActive membersAboutLimitFg "
                   "contactsStatusFgOver dialogsDateFgOver dialogsTextFgOver searchedBarFg")
    put(icon, "menuIconFg smallCloseIconFg checkboxFg cancelIconFg boxTitleCloseFg "
              "dialogsMenuIconFg dialogsSendingIconFg dialogsSendingIconFgOver emojiIconFg "
              "historyToDownFg historyComposeIconFg historyReplyCancelFg")
    put(link, "windowActiveTextFg lightButtonFg lightButtonFgOver menuIconFgOver "
              "smallCloseIconFgOver cancelIconFgOver boxTitleCloseFgOver "
              "contactsStatusFgOnline dialogsMenuIconFgOver dialogsTextFgService "
              "dialogsTextFgServiceOver emojiSubIconFgActive historyUnreadBarFg "
              "historyToDownFgOver historyComposeIconFgOver historySendIconFgOver "
              "historyReplyCancelFgOver profileStatusFgOver profileAdminStartFg "
              "currencyFg dialogsMentionIconFg")
    put(line, "menuSeparatorFg inputBorderFg sliderBgInactive tooltipBorderFg "
              "boxDividerFg historyUnreadBarBorder mediaPlayerInactiveFg")
    put(disabled, "menuFgDisabled notificationSampleCloseFg notificationSampleTextFg "
                  "mediaPlayerDisabledFg")
    put(muted, "notificationSampleNameFg")
    put(button, "windowBgActive activeButtonBg activeLineFg filterInputBorderFg "
                "sliderBgActive dialogsVerifiedIconBg dialogsVerifiedIconBgOver "
                "historySendIconFg historyReplyIconFg overviewCheckBgActive "
                "profileVerifiedCheckBg notificationSampleUserpicFg mediaPlayerActiveFg "
                "photoEditorItemBaseHandleFg")
    put(button_ink, "windowFgActive activeButtonFg activeButtonFgOver "
                    "activeButtonSecondaryFg activeButtonSecondaryFgOver "
                    "dialogsVerifiedIconFg dialogsVerifiedIconFgOver overviewCheckFgActive "
                    "profileVerifiedCheckFg")
    put(button_over, "activeButtonBgOver")
    put(button_press, "activeButtonBgRipple")
    put(danger, "activeLineFgError attentionButtonFg boxTextFgError callArrowMissedFg "
                "dialogsScamFg dialogsReactionIconFg")
    put(_mix(danger, text, .21), "attentionButtonFgOver dialogsScamFgOver")
    put(_mix(panel, danger, .12), "attentionButtonBgOver")
    put(_mix(panel, danger, .20), "attentionButtonBgRipple")
    put(success, "boxTextFgGood secretChatFg paymentsTipActive callArrowFg rankAdminFg")
    put(shadow, "windowShadowFg slideFadeOutShadowFg")
    put(shadow + pick("1D", "60"), "shadowFg")
    put(shadow + "47", "slideFadeOutBg historyToDownShadow overviewCheckBg")
    put(shadow + "0E", "titleShadow")
    put(black, "imageBg mediaviewVideoBg")
    put(white, "imageBgTransparent radialFg trayCounterFg trayCounterBgMacInvert "
               "introCoverPlaneTop stickerPanDeleteFg")
    put(white + "01", "trayCounterFgMacInvert")
    put(shadow + "7F", "layerBg photoCropFadeBg radialBg")
    put(white + "9F", "photoCropPointFg")
    put(error_fill, "trayCounterBg")
    put("627780", "trayCounterBgMute")
    put(panel + "F8", "emojiPanHeaderBg")
    put(shadow + "EA", "stickerPanDeleteBg")
    put(panel + "CB", "stickerPreviewBg")
    put("075A5B", "introCoverTopBg")
    put("3FA290", "introCoverBottomBg")
    put(mint, "introCoverIconsFg")
    put(mint + "A6", "introCoverPlaneTrace")
    put("E0F6EC", "introCoverPlaneInner")
    put("ABD9D1", "introCoverPlaneOuter")
    for state in ("", "Active"):
        put(bg, f"titleButtonBg{state} titleButtonCloseBg{state}")
        put(icon if not state else muted, f"titleButtonFg{state} titleButtonCloseFg{state}")
        put(ripple, f"titleButtonBg{state}Over")
        put(link, f"titleButtonFg{state}Over")
        put(error_fill, f"titleButtonCloseBg{state}Over")
        put(white, f"titleButtonCloseFg{state}Over")
    for prefix, base in [("", text), ("history", pick("28585B", "B3D6DB"))]:
        root = prefix + "Scroll" if prefix else "scroll"
        put(base + "46", root + "BarBg")
        put(base + "90", root + "BarBgOver")
        put(base + "12", root + "Bg")
        put(base + "28", root + "BgOver")
    for role, fill in (("Primary", "086F65"), ("Danger", error_fill), ("Success", "246D51")):
        put(fill + "F6", f"botKb{role}Bg botKbInline{role}Bg")

    # 当前会话整行使用实色薄荷绿，预览、时间与未读数各有层级。
    put(active, "dialogsBgActive dialogsVerifiedIconFgActive dialogsUnreadFgActive "
                "notificationsBoxScreenBg mainMenuCoverBg callBarBg")
    put(active_ink, "dialogsNameFgActive dialogsChatIconFgActive dialogsTextFgServiceActive "
                    "dialogsVerifiedIconBgActive dialogsSentIconFgActive dialogsUnreadBgActive "
                    "dialogsOnlineBadgeFgActive mainMenuCloudFg callBarFg")
    put(active_hint, "dialogsDateFgActive dialogsTextFgActive dialogsSendingIconFgActive "
                     "dialogsUnreadBgMutedActive")
    put("FFE2AF", "dialogsDraftFgActive dialogsScamFgActive")
    put(_mix(active, black, .18), "dialogsRippleBgActive mainMenuCloudBg callBarMuteRipple")
    put("50656B", "callBarBgMuted")
    put(gold, "dialogsDraftFg dialogsDraftFgOver")
    put(p["check"], "dialogsSentIconFg dialogsSentIconFgOver")
    put(pick("269364", "70E3AF"), "dialogsOnlineBadgeFg")
    put(button, "dialogsUnreadBg dialogsUnreadBgOver sideBarBadgeBg sideBarBadgeBgActive")
    put(badge_mute, "dialogsUnreadBgMuted dialogsUnreadBgMutedOver sideBarBadgeBgMuted "
                    "sideBarBadgeBgMutedActive")
    put(button_ink, "dialogsUnreadFg dialogsUnreadFgOver sideBarBadgeFg")
    put(bg, "sideBarBg")
    put(_mix(bg, link, .12), "sideBarBgActive")
    put(_mix(bg, link, .21), "sideBarBgRipple")
    put(muted, "sideBarTextFg sideBarIconFg")
    put(link, "sideBarTextFgActive sideBarIconFgActive")
    put("FFE5AD", "searchedTextMatchBg")
    put("F5BE76", "searchedTextCurrentMatchBg")
    put("2B322F", "searchedTextMatchFg searchedTextCurrentMatchFg")

    # 消息、引用、语音、时间戳。选中时额外提高小字和双勾的对比度。
    for side, label, key in (("In", "incoming", "in"), ("Out", "outgoing", "out")):
        ink, url, stamp = (p[f"{key}_{suffix}"] for suffix in ("text", "link", "meta"))
        selected = p[f"{key}_selected"]
        put(ink, f"historyText{side}Fg historyText{side}FgSelected "
                 f"historyFileName{side}Fg historyFileName{side}FgSelected")
        put(shadow + pick("22", "55"), f"msg{side}Shadow msg{side}ShadowSelected")
        put(stamp, f"historySending{side}IconFg")
        for suffix, fill in (("", p[label]), ("Selected", selected)):
            date = _mix(stamp, ink, .48) if suffix else stamp
            hl = _mix(url, ink, .16) if suffix else url
            mono = _mix(gold, ink, .48 if suffix else .30)
            bar = "Sel" if suffix else ""
            put(fill, f"msg{side}Bg{suffix}")
            put(date, f"msg{side}DateFg{suffix} media{side}Fg{suffix}")
            put(hl, f"historyLink{side}Fg{suffix} msg{side}ServiceFg{suffix} "
                    f"msgFileThumbLink{side}Fg{suffix} msg{side}ReplyBar{bar}Color "
                    f"msgWaveform{side}Active{suffix}")
            put(mono, f"msg{side}MonoFg{suffix}")
            put(_mix(fill, hl, .32), f"msgWaveform{side}Inactive{suffix}")
            put(_mix(success, ink, .22), f"historyCallArrow{side}Fg{suffix}")
            if side == "In":
                put(_mix(danger, ink, .32), f"historyCallArrowMissedInFg{suffix}")
            put(button_over if suffix else button, f"msgFile{side}Bg{suffix}")
            put(button_ink, f"historyFile{side}IconFg{suffix} historyFile{side}RadialFg{suffix}")
    put(p["check"], "historyOutIconFg")
    put(_mix(p["check"], p["out_text"], .32), "historyOutIconFgSelected")
    put(button_over, "msgFileInBgOver")
    put(link + "39", "msgSelectOverlay overviewPhotoSelectOverlay")
    put(link + "75", "msgStickerOverlay")
    put(p["service"] + "F5", "msgServiceBg")
    put(_mix(p["service"], black, .20) + "FA", "msgServiceBgSelected")
    put(p["on_service"], "msgServiceFg msgImgReplyBarColor msgBotKbIconFg")
    put("081B2DCF", "msgDateImgBg historyForwardChooseBg")
    put("081B2DE0", "msgDateImgBgOver")
    put("0D4543E3", "msgDateImgBgSelected")
    put(white, "msgDateImgFg historyForwardChooseFg historyIconFgInverted "
               "historyFileThumbIconFg historyFileThumbIconFgSelected "
               "historyFileThumbRadialFg historyFileThumbRadialFgSelected "
               "historyVideoMessageProgressFg")
    put(white + "D8", "historySendingInvertedIconFg")
    put(white + "17", "msgBotKbOverBgAdd")
    put(black + "28", "msgBotKbRippleBg")
    put(panel, "overviewCheckBorder")

    # 区分群成员的八组色相。头像底色始终配白色字母。
    peers = (
        ("AB414D", "FFABB3", "D5646A", "A63750"),
        ("397049", "98E3A6", "559E78", "2C7556"),
        ("875D1A", "FFCF8C", "CB9343", "97651D"),
        ("16628C", "91D4FA", "4998BC", "2B669A"),
        ("72549D", "DAB5FF", "997BCD", "705497"),
        ("A44672", "FBB5D1", "D37197", "9B446C"),
        ("096A68", "8DE5D4", "35A597", "086960"),
        ("A94D27", "FFB995", "D07849", "A9502B"),
    )
    for i, (light, night, top, bottom) in enumerate(peers, 1):
        put(pick(light, night), f"historyPeer{i}NameFg")
        # 选中转发的消息时，成员名也可能落在较亮的深绿气泡上。
        selected_name = _mix(pick(light, night), p["in_text"], .66 if dark else .24)
        put(selected_name, f"historyPeer{i}NameFgSelected")
        put(top, f"historyPeer{i}UserpicBg")
        put(bottom, f"historyPeer{i}UserpicBg2")
    put("41AF98", "historyPeerSavedMessagesBg")
    put("08645F", "historyPeerSavedMessagesBg2")
    put("63787E", "historyPeerArchiveUserpicBg settingsIconBgArchive")
    put(white, "historyPeerUserpicFg settingsIconFg")
    for i, row in zip((1, 2, 3, 4, 5, 6, 8), (1, 2, 3, 7, 4, 5, 8)):
        put(peers[row - 1][2], f"settingsIconBg{i}")
    put(pick(*peers[4][:2]), "rankOwnerFg dialogsPollIconFg")
    for i, (name, a, b) in enumerate((
        ("Blue", "3D719D", "78C7EE"), ("Green", "16776B", "77D6B9"),
        ("Red", "B84253", "FF9FAD"), ("Yellow", "966326", "F9CF90"),
    ), 1):
        fill = pick(a, b)
        put(fill, f"msgFile{i}Bg mediaviewFile{name}CornerFg")
        put(_mix(fill, black, .14), f"msgFile{i}BgDark")
        put(_mix(fill, white if dark else black, .12), f"msgFile{i}BgOver")
        put(_mix(fill, button, .45), f"msgFile{i}BgSelected")
    put(button_ink, "mediaviewFileExtFg")

    # 图片、视频、通话等沉浸界面固定使用深色底，保证覆盖文字可辨。
    put("C12D42E8", "youtubePlayIconBg")
    put("0613239F", "videoPlayIconBg mediaviewCaptionBg")
    put(white, "youtubePlayIconFg videoPlayIconFg mapPointDot toastFg mediaviewMenuFg "
               "mediaviewControlFg mediaviewCaptionFg mediaviewSaveMsgFg "
               "mediaviewPlaybackActiveOver mediaviewPlaybackIconFgOver mediaviewPipControlsFgOver "
               "mediaviewTransparentBg importantTooltipFg outdatedFg")
    put("143143F7", "toastBg mediaviewSaveMsgBg importantTooltipBg")
    put("D74D60", "mapPointDrop")
    put("172639", "mediaviewMenuBg mediaviewPlaybackInactive")
    put("293F52", "mediaviewMenuBgOver")
    put("39596C", "mediaviewMenuBgRipple mediaviewPlaybackInactiveOver")
    put("081320F1", "mediaviewBg")
    put("06132362", "mediaviewControlBg songCoverOverlayFg")
    put("92EACE", "mediaviewTextLinkFg importantTooltipFgLink")
    put("D0E0E9", "mediaviewPlaybackActive mediaviewPlaybackIconFg")
    put("FFFFFFDB", "mediaviewPlaybackProgressFg mediaviewPipControlsFg mediaviewPipPlaybackActive")
    put("FFFFFF1A", "mediaviewPlaybackIconRipple")
    put("FFFFFF30", "mediaviewPipPlaybackInactive")
    put("CBCFD0", "mediaviewTransparentFg")
    put("121F2FF8", "callBg")
    put("101C2C", "callBgOpaque groupCallBg")
    put("101C2C9E", "callBgButton")
    put(white, "callNameFg callIconFg groupCallMembersFg groupCallIconFg")
    put("B3CADA", "callStatusFg groupCallMemberNotJoinedStatus")
    put("FFFFFF24", "callIconBg")
    put("F1FFF9EF", "callIconBgActive")
    put("10352F", "callIconFgActive")
    put("D6F6EB", "callIconActiveRipple")
    put("16816A", "callAnswerBg")
    put("0D6B5C", "callAnswerRipple")
    put("74DAC23D", "callAnswerBgOuter")
    put(error_fill, "callHangupBg")
    put("A53849", "callHangupRipple")
    put("FFFFFF16", "callMuteRipple")
    put(mint, "groupCallActiveFg groupCallMemberActiveIcon groupCallMemberActiveStatus")
    put("1C3045", "groupCallMembersBg groupCallMenuBg")
    put("263F56", "groupCallMembersBgOver groupCallMenuBgOver")
    put("30536A", "groupCallMembersBgRipple groupCallMenuBgRipple")
    put("A6BCCC", "groupCallMemberInactiveIcon")
    put("95CAEF", "groupCallMemberInactiveStatus")
    put("FF9FA9", "groupCallMemberMutedIcon")
    put("21BA83", "groupCallLive1")
    put("109989", "groupCallLive2")
    put("2985BD", "groupCallMuted1")
    put("3BB7C8", "groupCallMuted2")
    put("BA568F", "groupCallForceMutedBar1")
    put("8B6ADE", "groupCallForceMutedBar2")
    put("538FD8", "groupCallForceMutedBar3 groupCallForceMuted1")
    put("9563CE", "groupCallForceMuted2")
    put("DD5D76", "groupCallForceMuted3")
    put("D54D607F", "groupCallLeaveBg")
    put("D54D609D", "groupCallLeaveBgRipple")
    put("FFFFFFE8", "groupCallVideoTextFg")
    put("FFFFFFC8", "groupCallVideoSubTextFg")
    put("AB6321", "outdateSoonBg")
    put(error_fill, "outdatedBg")
    put(danger + "C5", "spellUnderline")

    # 钱包、会员和统计图保留原有状态语义。
    put("101C2C", "walletTitleBg walletTitleBgActive")
    for state in ("", "Active"):
        put("101C2C", f"walletTitleButtonBg{state} walletTitleButtonCloseBg{state}")
        put("A3BAC8", f"walletTitleButtonFg{state} walletTitleButtonCloseFg{state}")
        put("223A4C", f"walletTitleButtonBg{state}Over")
        put(mint, f"walletTitleButtonFg{state}Over")
        put(error_fill, f"walletTitleButtonCloseBg{state}Over")
        put(white, f"walletTitleButtonCloseFg{state}Over")
    put("172639", "walletTopBg")
    put("F1FFF9", "walletBalanceFg walletSubBalanceFg")
    put("A3BAC8", "walletTopLabelFg walletTopIconFg")
    put("FFFFFF1C", "walletTopIconRipple")
    put("117970", "premiumButtonBg1 stickerPanPremium1")
    put("455F9E", "premiumButtonBg2 stickerPanPremium2")
    put("834E84", "premiumButtonBg3")
    put(white, "premiumButtonFg")
    put("D78E3B", "premiumIconBg1")
    put("DD6375", "premiumIconBg2")
    put("48AF86", "premiumIconBg3")
    put(line + "91", "statisticsChartInactive")
    put(icon + "A6", "statisticsChartActive")
    for hue, light, night in (
        ("Blue", "306FAF", "65B7EF"), ("Green", "32865B", "83DE97"),
        ("Red", "C34858", "FF8295"), ("Golden", "B57920", "FFCA75"),
        ("Lightblue", "4E91C1", "98CCED"), ("Lightgreen", "7B9833", "B2D676"),
        ("Orange", "CA672C", "F79362"), ("Indigo", "615AC2", "918BFA"),
        ("Purple", "8E57BB", "C9A1F1"), ("Cyan", "0F8D8D", "65DCCD"),
    ):
        put(pick(light, night), f"statisticsChartLine{hue}")
    put("FFBE64", "creditsBg1")
    put("FFE4A1", "creditsBg2")
    put("EFA33B", "creditsBg3")
    put(gold, "creditsFg")
    put("CD8127", "creditsStroke")
    return colors


def _verify_colors(colors: dict[str, str]) -> None:
    """检查键集，并在打包前发现正文、时间、链接及角标对比度不足的问题。"""
    keys = " ".join(sorted(colors)).encode("ascii")
    if sha256(keys).hexdigest() != _KEYS_SHA:
        raise ValueError("Unexpected Telegram Desktop palette keys")

    def luminance(key: str) -> float:
        rgb = bytes.fromhex(colors[key][:6])
        linear = [x / 3294.6 if x <= 10 else ((x / 255 + .055) / 1.055) ** 2.4 for x in rgb]
        return sum(a * b for a, b in zip(linear, (.2126, .7152, .0722))) + .05

    def require_contrast(bg: str, keys: str) -> None:
        for fg in keys.split():
            a, b = sorted((luminance(bg), luminance(fg)))
            if b / a < 4.5:
                raise ValueError(f"Low contrast: {fg} on {bg} ({b / a:.2f})")

    require_contrast("windowBg", "windowFg windowSubTextFg windowActiveTextFg")
    require_contrast("activeButtonBg", "activeButtonFg")
    require_contrast("historyComposeAreaBg", "historyComposeAreaFg historyComposeAreaFgService")
    require_contrast("sideBarBg", "sideBarTextFg")
    require_contrast("sideBarBgActive", "sideBarTextFgActive")
    require_contrast("sideBarBadgeBgMuted", "sideBarBadgeFg")
    require_contrast("msgOutBg", "historyOutIconFg")
    require_contrast("msgOutBgSelected", "historyOutIconFgSelected")
    for state in ("", "Over", "Active"):
        require_contrast(f"dialogsBg{state}", f"dialogsNameFg{state} dialogsTextFg{state} "
                         f"dialogsDateFg{state} dialogsTextFgService{state} dialogsDraftFg{state}")
        for mute in ("", "Muted"):
            require_contrast(f"dialogsUnreadBg{mute}{state}", f"dialogsUnreadFg{state}")
    for side in ("In", "Out"):
        for suffix in ("", "Selected"):
            members = " ".join(f"historyPeer{i}NameFg{suffix}" for i in range(1, 9))
            require_contrast(f"msg{side}Bg{suffix}", members)
            require_contrast(f"msg{side}Bg{suffix}", f"historyText{side}Fg{suffix} "
                             f"historyLink{side}Fg{suffix} msg{side}MonoFg{suffix} "
                             f"msg{side}DateFg{suffix} msg{side}ServiceFg{suffix}")


def _verify_photo(data: bytes) -> None:
    if len(data) > 4 * _MIB:
        raise ValueError("Desktop background exceeds 4 MiB")
    with Image.open(BytesIO(data)) as image:
        if image.format != "JPEG" or image.mode != "RGB":
            raise ValueError("Expected an RGB JPEG background")
        if image.width * image.height > 25 * _MIB:
            raise ValueError("Desktop background has too many pixels")
        if image.getexif():
            raise ValueError("Remove EXIF data from the background before packaging")
        image.load()


def build(output: Path, name: str, palette: dict[str, str], dark: bool, wallpaper: Path) -> None:
    """按桌面版原生格式导出。显示名由文件名决定，不把外部路径写入包中。"""
    colors = _colors(palette, dark)
    _verify_colors(colors)
    scheme = "".join(f"{key}: #{rgb};\n" for key, rgb in colors.items()).encode("ascii")
    photo = wallpaper.read_bytes()
    _verify_photo(photo)
    data = BytesIO()
    with ZipFile(data, "w", allowZip64=False) as archive:
        for filename, payload in ((_SCHEME, scheme), (_PHOTO, photo)):
            entry = ZipInfo(filename, (2026, 1, 1, 0, 0, 0))
            entry.create_system = 0
            entry.external_attr = 0x20
            archive.writestr(entry, payload, compress_type=ZIP_DEFLATED, compresslevel=9)
    if data.tell() > 5 * _MIB:
        raise ValueError("Desktop theme exceeds 5 MiB")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(data.getvalue())


def check(output: Path, palette: dict[str, str], dark: bool, wallpaper: Path) -> None:
    """独立读取主题文件，检查原生格式、图片、配色与已选主题是否一致。"""
    if output.stat().st_size > 5 * _MIB:
        raise ValueError("Desktop theme exceeds 5 MiB")
    with ZipFile(output) as archive:
        if sorted(archive.namelist()) != [_PHOTO, _SCHEME]:
            raise ValueError("Unexpected files in Desktop theme")
        if archive.getinfo(_PHOTO).file_size > 4 * _MIB or archive.getinfo(_SCHEME).file_size > _MIB:
            raise ValueError("Desktop theme entry exceeds size limit")
        if archive.comment or any(e.flag_bits & 1 or e.comment or e.extra for e in archive.infolist()):
            raise ValueError("Unexpected ZIP metadata or encryption")
        scheme = archive.read(_SCHEME).decode("ascii")
        photo = archive.read(_PHOTO)
    colors = {}
    for line in scheme.splitlines():
        match = re.fullmatch(r"([A-Za-z][A-Za-z0-9]*): #([0-9A-F]{6}(?:[0-9A-F]{2})?);", line)
        if not match or match[1] in colors:
            raise ValueError("Invalid or duplicate color declaration")
        colors[match[1]] = match[2]
    _verify_colors(colors)
    if colors != _colors(palette, dark):
        raise ValueError("Unexpected Desktop color values")
    _verify_photo(photo)
    if photo != wallpaper.read_bytes():
        raise ValueError("Desktop wallpaper differs from the source")
