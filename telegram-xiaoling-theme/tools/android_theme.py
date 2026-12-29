"""生成 Telegram Android 原生主题。颜色为有符号 ARGB，壁纸为独立 JPEG 数据段。

文件格式及键名参照 TelegramMessenger/Telegram-Android 的 Theme.java、ThemeColors.java
（4a0740dc2a41e53bbb563eee9dafdcf3999bb8d7）。部分文件键和 Java 常量拼写不同。
"""
from __future__ import annotations

from hashlib import sha256
from io import BytesIO
from pathlib import Path

from PIL import Image


# 已逐项比对 ThemeColors.createColorKeysMap 的键名集合。不覆盖通话与会员的专属渐变。
_KEYS_SHA = "de064d65ccc9039ef14af8948a8b0dad415108fd2a28c220697da7392538b08e"


def _mix(a: str, b: str, amount: float) -> str:
    return bytes(round(x + (y - x) * amount)
                 for x, y in zip(bytes.fromhex(a), bytes.fromhex(b))).hex()


def _colors(palette: dict[str, str], dark: bool) -> dict[str, int]:
    colors: dict[str, int] = {}
    p = palette.copy()
    p.update(
        pressed=_mix(p["button"], "000000", .12),
        inactive=_mix(p["line"], p["muted"], .48),
        muted_badge="A7BFC9" if dark else "607576",
        navy="183343", snow="FFFFFF", midnight="0C1A2A",
        alert="A73246", success="9CE5B9" if dark else "18684C",
        highlight="E9B967" if dark else "A6681F",
        online="66DAA2" if dark else "26AA7A",
    )

    def put(tone: str, names: str, alpha: int = 255) -> None:
        rgb = bytes.fromhex(p.get(tone, tone))
        if len(rgb) != 3:
            raise ValueError(f"Invalid Android color: {tone}")
        argb = int.from_bytes(bytes([alpha]) + rgb, "big", signed=True)
        for key in names.split():
            if key in colors:
                raise ValueError(f"Duplicate Android key: {key}")
            colors[key] = argb

    # 把客户端预览需要的颜色放在开头，便于旧版读取缩略图。
    put("panel", "windowBackgroundWhite actionBarDefault chat_messagePanelBackground")
    put("bg", "windowBackgroundGray")
    put("incoming", "chat_inBubble")
    put("outgoing", "chat_outBubble")
    put("in_text", "chat_messageTextIn")
    put("out_text", "chat_messageTextOut")
    put("text", "actionBarDefaultTitle actionBarDefaultIcon")
    put("icon", "chat_messagePanelIcons")
    put("button", "chats_actionBackground chat_messagePanelSend")
    put("on_button", "chats_actionIcon")

    # 导航栏、玻璃标签栏、归档、菜单、上下文操作。
    put("panel", """actionBarBrowser actionBarDefaultArchived glass_targetMainTopPanel
        glass_targetMainTabs chats_menuBackground iv_background""")
    put("raised", "actionBarDefaultSubmenuBackground")
    put("hover", "actionBarActionModeDefault actionBarActionModeReaction")
    put("text", """actionBarDefaultSearch actionBarDefaultArchivedSearch
        actionBarDefaultArchivedTitle actionBarDefaultArchivedIcon actionBarDefaultSubmenuItem
        actionBarActionModeDefaultIcon chats_menuItemText glass_defaultText glass_tabUnselected""")
    put("icon", "actionBarDefaultSubmenuItemIcon chats_menuItemIcon glass_defaultIcon")
    put("muted", """actionBarDefaultSubtitle actionBarDefaultSearchPlaceholder
        actionBarDefaultSearchArchivedPlaceholder actionBarTabUnactiveText actionBarActionModeReactionText""")
    put("accent", """actionBarTabActiveText actionBarTabLine glass_tabSelectedText
        glass_tabSelected telegram_color_text telegram_color_dialogsLogo chats_menuItemCheck""")
    put("button", "telegram_color iv_ab_progress")
    put("line", "actionBarDefaultSubmenuSeparator actionBarActionModeReactionDot")
    put("bg", "iv_backgroundGray iv_navigationBackground")
    put("accent", """actionBarDefaultSelector actionBarDefaultArchivedSelector actionBarActionModeDefaultSelector
        actionBarWhiteSelector actionBarTabSelector avatar_actionBarSelectorBlue dialogButtonSelector
        profile_tabSelector listSelectorSDK21 stickers_menuSelector player_actionBarSelector""", 30)
    put("midnight", "actionBarActionModeDefaultTop", 28)
    put("active", "chats_menuTopBackground chats_menuTopBackgroundCats")
    put("on_active", "chats_menuName")
    put("active_muted", "chats_menuPhone chats_menuPhoneCats")
    put("midnight", "chats_menuTopShadow chats_menuTopShadowCats", 27)

    # 列表、角标和勾号。在两种明度下让静音角标与未读角标共用可读的字色。
    put("text", "chats_name chats_nameArchived")
    put("muted", """chats_message chats_messageArchived chats_message_threeLines chats_date chats_date_bold
        chats_nameMessageArchived chats_nameMessageArchived_threeLines""")
    put("icon", "chats_pinnedIcon chats_muteIcon chat_muteIcon chats_sentClock")
    put("accent", """chats_nameMessage chats_nameMessage_threeLines chats_attachMessage chats_actionMessage
        chats_secretName chats_secretIcon""")
    put("check", "chats_sentCheck chats_sentReadCheck")
    put("danger", "chats_draft")
    put("alert", "chats_sentError chat_sentError")
    put("snow", "chats_sentErrorIcon chat_sentErrorIcon")
    put("online", "chats_onlineCircle")
    put("button", """chats_unreadCounter chats_tabUnreadActiveBackground topics_unreadCounter
        chats_verifiedBackground profile_verifiedBackground chat_goDownButtonCounterBackground""")
    put("muted_badge", "chats_unreadCounterMuted chats_tabUnreadUnactiveBackground topics_unreadCounterMuted")
    put("on_button", """chats_unreadCounterText chats_mentionIcon chats_verifiedCheck profile_verifiedCheck
        chat_goDownButtonCounter""")
    put("pressed", "chats_actionPressedBackground")
    put("accent", "chats_pinnedOverlay", 13 if not dark else 20)
    put("accent", "chats_tabletSelectedOverlay", 41 if not dark else 55)
    put("active", "chats_archiveBackground chats_archivePullDownBackgroundActive")
    put("service", "chats_archivePinBackground chats_archivePullDownBackground")
    put("on_active", "chats_archiveIcon chats_archiveText")

    # 头像使用低饱和度的相邻双色。显示姓名时保留用户色相差异。
    put("snow", "avatar_text")
    put("panel", "avatar_backgroundInProfileBlue avatar_backgroundActionBarBlue")
    put("text", "avatar_actionBarIconBlue")
    put("muted", "avatar_subtitleInProfileBlue")
    put("active", "avatar_backgroundArchivedHidden avatar_background2Saved")
    put("25837F", "avatar_backgroundSaved")
    put("617979", "avatar_backgroundArchived")
    for hue, top, bottom, light_name, dark_name in (
        ("Red", "D96566", "AC4053", "AA3A40", "FFA89F"),
        ("Orange", "DA9049", "A95D25", "924C12", "FFCA86"),
        ("Violet", "A688DA", "674CA5", "6F45A5", "D6BAFF"),
        ("Green", "6BAA81", "217958", "206942", "9BE8BE"),
        ("Cyan", "48AFA8", "0F7571", "006965", "8EE9E5"),
        ("Blue", "679ABC", "366288", "2D6398", "A3D5FF"),
        ("Pink", "D57D9B", "A84977", "A33C6D", "FFAECE"),
    ):
        put(top, "avatar_background" + hue)
        put(bottom, "avatar_background2" + hue)
        put(dark_name if dark else light_name, "avatar_nameInMessage" + hue)

    # 气泡、引用、文件、语音、表情回应。AudioPerfomer 是文件中的真实拼法。
    put("in_selected", "chat_inBubbleSelected")
    put("out_selected", "chat_outBubbleSelected")
    put("midnight", "chat_inBubbleShadow chat_outBubbleShadow", 70 if dark else 45)
    put("accent", "chat_selectedBackground", 42)
    put("accent", "chat_textSelectBackground", 62)
    put("in_meta", "chat_adminText")
    put("in_link", "chat_adminSelectedText chat_inCodeBackground")
    put("out_meta", "chat_outAdminText")
    put("out_link", "chat_outAdminSelectedText chat_outReplyLine2")
    put("out_link", "chat_outCodeBackground", 28)
    put("check", "chat_outSentCheck chat_outSentCheckRead")
    put("out_link", "chat_outSentCheckSelected chat_outSentCheckReadSelected")
    put("in_link", "chat_TextSelectionCursor")
    put("out_link", "chat_outTextSelectionCursor")
    put("in_link", "chat_linkSelectBackground", 46)
    put("out_link", "chat_outLinkSelectBackground", 46)
    put("in_meta", "chat_inLoaderPhoto")
    put(_mix(p["incoming"], p["in_link"], .12), "chat_inLocationBackground")
    put("gold", "chat_tagCreator")
    put("accent", "chat_tagAdmin")
    put("success", "chat_inDownCall chat_outUpCall")
    for direction, base in (("in", "incoming"), ("out", "outgoing")):
        suffix = direction.title()
        label, link, meta = (f"{direction}_{role}" for role in ("text", "link", "meta"))
        secondary = _mix(p[base], p[link], .12)
        border = _mix(p[base], p[link], .25)

        def bubble(tone: str, roles: str, alpha: int = 255) -> None:
            put(tone, " ".join("chat_" + direction + role for role in roles.split()), alpha)

        put(link, "chat_messageLink" + suffix)
        bubble(label, """ReplyMessageText ContactPhoneText ContactPhoneSelectedText
            AudioPerfomerText AudioPerfomerSelectedText""")
        bubble(link, """Instant InstantSelected PreviewInstantText ForwardedNameText ViaBotNameText
            ReplyNameText ReplyLine Quote SiteNameText ContactNameText AudioTitleText FileNameText
            PreviewLine PsaNameText LocationIcon ReactionButtonText ReactionButtonBackground
            AudioSeekbarFill VoiceSeekbarFill Loader LoaderSelected ContactBackground""")
        bubble(meta, """SentClock Views TimeText ReplyMediaMessageText AudioDurationText
            FileInfoText VenueInfoText Menu ArticleDetailsArrow""")
        bubble(link, """SentClockSelected ViewsSelected TimeSelectedText ReplyMediaMessageSelectedText
            AudioDurationSelectedText FileInfoSelectedText VenueInfoSelectedText MenuSelected""")
        bubble("on_button", """MediaIcon MediaIconSelected AudioProgress AudioSelectedProgress
            ContactIcon ReactionButtonTextSelected""")
        bubble(secondary, """FileProgress FileBackground TableBackground
            ArticleCodeBackground ArticleCodeScrollbarBackground""")
        bubble(border, """FileProgressSelected FileBackgroundSelected AudioSeekbar VoiceSeekbar
            TableBorder Divider ArticleCodeScrollbar ArticleDetailsLine""")
        bubble(_mix(p[base], p[link], .40), "AudioSeekbarSelected VoiceSeekbarSelected")
        bubble(link, "AudioCacheSeekbar", 76)
        bubble(link, "TextSelectionHighlight", 52)
        bubble(link, "BubbleLocationPlaceholder", 35)
        bubble("success", "PollCorrectAnswer")
        bubble("danger", "PollWrongAnswer")

        # 即时查看和内联操作的各种状态。
        for variant, bg, fg in (
            ("Default", secondary, label),
            ("DefaultInline", secondary, link),
            ("Primary", p["button"], "on_button"),
            ("Danger", _mix(p[base], p["danger"], .08), "FFCBD1" if dark else "9D243D"),
            ("Success", _mix(p[base], p["success"], .08), "ADF5CC" if dark else "success"),
        ):
            stem = f"chat_msgIvButton{variant}{suffix}"
            put(bg, stem)
            pressed = _mix(bg, p["on_button"] if variant == "Primary" else p[label], .05)
            put(pressed, stem + "Pressed")
            put(fg, stem + "Text")

    # 服务消息、贴纸和照片。刻意不写 chat_wallpaper 或 WLS，防止覆盖内嵌图。
    put("service", "chat_serviceBackground")
    put("navy", "chat_serviceBackgroundSelected")
    put("snow", "chat_serviceBackgroundSelector", 38)
    put("on_service", """chat_serviceText chat_serviceLink chat_serviceIcon chat_stickerNameText
        chat_botButtonText chat_stickerViaBotNameText chat_stickerReplyLine chat_stickerReplyNameText
        chat_stickerReplyMessageText""")
    put("midnight", "chat_mediaTimeBackground chat_mediaLoaderPhoto", 153)
    put("midnight", "chat_mediaLoaderPhotoSelected", 187)
    put("snow", """chat_mediaSentCheck chat_mediaSentClock chat_mediaViews chat_mediaMenu chat_previewDurationText
        chat_previewGameText chat_mediaTimeText chat_mediaInfoText chat_mediaProgress chat_secretTimeText
        chat_mediaLoaderPhotoIcon chat_mediaLoaderPhotoIconSelected chat_reactionServiceButtonBackgroundSelected""")
    put("navy", "chat_reactionServiceButtonTextSelected")
    put("accent", "chat_outSpokenWord")

    # Android 紧凑模式另有独立的一组键，包括纯底、渐隐和波形。
    def compact(tone: str, roles: str, alpha: int = 255) -> None:
        put(tone, " ".join("chat_compact_" + role for role in roles.split()), alpha)

    compact("panel", "background fadeEdge")
    compact("panel", "fadeMiddle", 164)
    compact("accent", "backgroundGradient", 11)
    compact("icon", "glassOutline inputGlassOutline buttonGlassOutline", 42)
    compact("midnight", "glassShadow", 32)
    compact("icon", "glassHairline", 23)
    compact("accent", "actionBackground reactionBackground", 19)
    compact("text", "actionText botButtonText pullingDownText topicEmptyText topicSeparatorText")
    compact("accent", """actionIcon progress sideButtonIcon inWaveform inTranscribeButton
        outTranscribeButton spokenWord reactionText""")
    compact("outgoing", "outBackground")
    compact("out_meta", "outTimeText outSecondaryText")
    compact("check", "outCheck")
    compact("out_link", "outReplyBackground outAccentLight", 24)
    compact("out_link", "outAccentBorder", 45)
    compact("out_link", "outReplyLine outAccent")
    compact("out_text", "outReplyText")
    compact("muted", "inTimeText replyText inAudioDuration")
    compact("accent", "inWaveformBackground", 72)
    compact("button", "outAccentFill reactionBackgroundSelected")
    compact("on_button", "outAccentIcon reactionTextSelected")

    # 撰写、回复、语音、搜索、附件与表情面板。
    put("panel", """chat_topPanelBackground chat_unreadMessagesStartBackground chat_goDownButton
        chat_stickersHintPanel key_chat_messagePanelVoiceLockBackground""")
    put("text", """chat_messagePanelText chat_searchPanelText chat_botKeyboardButtonText
        chat_emojiPanelTrendingTitle chat_attachPermissionImage""")
    put("muted", """chat_messagePanelHint chat_topPanelMessage chat_secretChatStatusText chat_recordTime
        chat_emojiPanelTrendingDescription chat_emojiPanelStickerSetName chat_emojiPanelEmptyText
        chat_attachPermissionText chat_attachUnactiveTab""")
    put("accent", """chat_status chat_messagePanelCursor chat_topPanelTitle chat_topPanelLine chat_addContact
        chat_replyPanelIcons chat_replyPanelName chat_fieldOverlayText chat_unreadMessagesStartText
        chat_unreadMessagesStartArrowIcon chat_botSwitchToInlineText chat_inlineResultIcon chat_recordVoiceCancel
        chat_emojiPanelIconSelected chat_emojiPanelStickerSetNameHighlight chat_emojiPanelStickerPackSelectorLine
        chat_attachActiveTab chat_editMediaButton""")
    put("icon", """chat_messagePanelCancelInlineBot key_chat_messagePanelVoiceLock chat_topPanelClose
        chat_replyPanelClose chat_searchPanelIcons chat_emojiSearchIcon chat_emojiBottomPanelIcon
        chat_emojiPanelBackspace chat_emojiPanelIcon chat_emojiPanelStickerSetNameIcon chat_lockIcon""")
    put("line", "chat_replyPanelLine chat_emojiSearchBackground chat_emojiPanelStickerPackSelector")
    put("bg", "chat_emojiPanelBackground")
    put("danger", "chat_messagePanelVoiceDelete chat_recordedVoiceDot chat_attachPermissionMark")
    put("button", """chat_messagePanelVoiceBackground chat_recordedVoiceBackground chat_attachCheckBoxBackground
        chat_emojiPanelNewTrending""")
    put("on_button", """chat_messagePanelVoicePressed chat_messagePanelVoiceDuration chat_recordedVoiceProgressInner
        chat_recordedVoicePlayPause chat_attachCheckBoxCheck""")
    put("on_button", "chat_recordedVoiceProgress", 114)
    put("pressed", "chat_recordedVoiceDarkerBackground")
    put("snow", "chat_attachIcon chat_gifSaveHintText")
    put("navy", "chat_gifSaveHintBackground", 238)
    put("inactive", "chat_attachEmptyImage")
    put("accent", "chat_attachPhotoBackground", 22)
    put("gold", "chat_attachContactText")
    put("B3752D", "chat_attachContactBackground chat_attachPollBackground")
    put("248373", "chat_attachLocationBackground")
    put("417BAC", "chat_attachGalleryBackground")
    put("BD526C", "chat_attachAudioBackground")
    put("accent", "chat_botKeyboardButtonBackground", 24)
    put("accent", "chat_botKeyboardButtonBackgroundPressed", 55)
    put("08766D", "botKeyboard_button_primary")
    put("226C4C", "botKeyboard_button_success")
    put("alert", "botKeyboard_button_danger")

    # 设置、弹窗、按钮、资料页及媒体。
    put("raised", "dialogBackground profile_actionBackground location_actionBackground")
    put("bg", """dialogBackgroundGray dialogGiftsBackground dialog_inlineProgressBackground
        dialogSearchBackground graySection table_background wallet_comment""")
    put("panel", "inappPlayerBackground player_background")
    put("hover", """dialogScrollGlow buttonNeutral groupcreate_spanBackground share_linkBackground
        location_actionPressedBackground profile_actionPressedBackground sharedMedia_linkPlaceholder
        sharedMedia_photoPlaceholder""")
    put("text", """dialogTextBlack dialogIcon dialogSearchText windowBackgroundWhiteBlackText profile_title
        groupcreate_spanText buttonNeutralText player_button player_actionBarTitle inappPlayerTitle
        share_linkText""")
    put("muted", """dialogTextGray2 dialogTextGray3 dialogTextGray4 dialogTextHint dialogSearchHint
        dialogGiftsTabText dialogEmptyText windowBackgroundWhiteHintText emptyListPlaceholder key_graySectionText
        profile_status profile_tabText groupcreate_sectionText groupcreate_hintText sharedMedia_linkPlaceholderText
        player_time player_actionBarSubtitle inappPlayerPerformer""")
    put("muted", "windowBackgroundWhiteGrayText " + " ".join(f"windowBackgroundWhiteGrayText{i}" for i in range(2, 9)))
    put("icon", """dialogSearchIcon dialog_inlineProgress windowBackgroundWhiteGrayIcon pollCreateIcons
        dialogCheckboxSquareUnchecked checkboxSquareUnchecked dialogRadioBackground radioBackground switchTrackBlue
        profile_actionIcon player_actionBarItems location_actionIcon stickers_menu sessions_devicesImage
        picker_disabledButton share_icon inappPlayerClose""")
    put("line", """divider table_border dialogGrayLine dialogLineProgressBackground dialogInputField
        windowBackgroundWhiteInputField windowBackgroundUnchecked wallet_out_commentBorder key_sheet_scrollUp
        key_sheet_other player_progressBackground login_progressInner""")
    put("inactive", """switchTrack checkboxDisabled dialogCheckboxSquareDisabled checkboxSquareDisabled
        fastScrollInactive dialogEmptyImage key_player_progressCachedBackground""")
    put("midnight", """windowBackgroundGrayShadow groupcreate_sectionShadow chat_messagePanelShadow
        key_chat_messagePanelVoiceLockShadow dialogCardShadow dialogShadowLine chat_emojiPanelShadowLine""", 47 if dark else 24)
    put("accent", """dialogTextBlue dialogTextBlue2 dialogTextBlue4 dialogTextGray dialogTextLink dialogButton
        dialogInputFieldActivated dialogLineProgress windowBackgroundWhiteInputFieldActivated
        windowBackgroundWhiteLinkText windowBackgroundWhiteBlueText windowBackgroundWhiteBlueIcon
        windowBackgroundWhiteValueText windowBackgroundWhiteBlueHeader inappPlayerPlayPause
        featuredStickers_addedIcon featuredStickers_removeButtonText profile_tabSelectedText profile_tabSelectedLine
        groupcreate_cursor login_progressOuter picker_enabledButton location_sendLocationText location_actionActiveIcon
        location_liveLocationProgress dialog_liveLocationProgress player_buttonActive player_progress progressCircle
        sharedMedia_startStopLoadIcon switchTrackBlueChecked changephoneinfo_image2""")
    put("accent", " ".join(f"windowBackgroundWhiteBlueText{i}" for i in range(2, 8)))
    put("accent", "dialogLinkSelection windowBackgroundWhiteLinkSelection", 50)
    put("icon", "switchTrackBlueSelector", 28)
    put("accent", "switchTrackBlueSelectorChecked", 34)
    put("panel", "switchTrackBlueThumb")
    put("on_button", "switchTrackBlueThumbChecked")
    put("line", "bot_loadingIcon contextProgressInner1 contextProgressInner4")
    put("accent", "contextProgressOuter1")
    put("on_button", "contextProgressInner2 contextProgressInner3", 86)
    put("on_button", "contextProgressOuter2 contextProgressOuter3")
    put("text", "contextProgressOuter4")
    put("gold", "profile_creatorIcon")
    put("danger", "text_RedBold text_RedRegular dialogSwipeRemove switch2Track calls_callReceivedRedIcon")
    put("alert", "fill_RedNormal fill_RedDark dialogReactionMentionBackground")
    put("success", """windowBackgroundWhiteGreenText windowBackgroundWhiteGreenText2 wallet_inputCurrency
        location_sendLiveLocationText calls_callReceivedGreenIcon""")
    put("button", """windowBackgroundChecked windowBackgroundWhiteBlueButton fastScrollActive
        dialogCheckboxSquareBackground dialogRoundCheckBox dialogRadioBackgroundChecked dialogFloatingButton
        checkboxSquareBackground checkbox radioBackgroundChecked switchTrackChecked switch2TrackChecked
        featuredStickers_addButton featuredStickers_addButton2 featuredStickers_unread passport_authorizeBackground
        files_folderIconBackground picker_badge contacts_inviteBackground location_sendLocationBackground
        location_sendLiveLocationBackground location_placeLocationBackground""")
    put("pressed", "featuredStickers_addButtonPressed passport_authorizeBackgroundSelected")
    put("midnight", "dialogFloatingButtonPressed", 36)
    put("on_button", """windowBackgroundCheckText dialogCheckboxSquareCheck dialogRoundCheckBoxCheck dialogFloatingIcon
        checkboxSquareCheck checkboxCheck fastScrollText featuredStickers_buttonText featuredStickers_buttonProgress
        passport_authorizeText files_folderIcon files_iconText picker_badgeText contacts_inviteText
        location_sendLocationIcon location_sendLiveLocationIcon""")
    put("active", "returnToCallBackground dialogTopBackground")
    put("service", "returnToCallMutedBackground")
    put("on_active", "returnToCallText")
    put("navy", "undo_background", 242)
    put("mint", "undo_cancelColor")
    put("snow", "undo_infoColor")
    put("gold", "gift_ribbon")
    put("check", "stories_circle1 stories_circle_dialog1")
    put("highlight", "stories_circle2 stories_circle_dialog2")
    # 代码块自带一层半透明底色，两种气泡上都需要保留区分度。
    put("FFDA9F" if dark else "85470B", "code_keyword code_function")
    put("AFF1EB" if dark else "055353", "code_operator code_number")
    put("B9F2C6" if dark else "195B3B", "code_string")
    put("E8D2FF" if dark else "5B3685", "code_constant")
    put("C6E0DF" if dark else "435B60", "code_comment")
    put("muted", "statisticChartSignature statisticChartSignatureAlpha statisticChartChevronColor")
    put("accent", "statisticChartBackZoomColor")
    put("text", "statisticChartHintLine statisticChartRipple", 38)
    put("text", "statisticChartActiveLine", 70)
    put("line", "statisticChartLineEmpty")
    put("bg", "statisticChartInactivePickerChart", 150)
    put("icon", "statisticChartActivePickerChart", 195)
    return colors


def build(output: Path, name: str, palette: dict[str, str], dark: bool, wallpaper: Path) -> None:
    """Android 以文件名显示主题名称，正文只写颜色与壁纸。"""
    colors = _colors(palette, dark)
    header = "".join(f"{key}={value}\n" for key, value in colors.items())
    photo = wallpaper.read_bytes()
    if not photo.startswith(b"\xff\xd8\xff") or not photo.endswith(b"\xff\xd9"):
        raise ValueError("Android theme requires a JPEG wallpaper")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(header.encode("ascii") + b"WPS\n" + photo + b"\nWPE\n")


def _read(data: bytes) -> tuple[dict[str, int], bytes]:
    """按 Android 的 1024 字节读取窗口检查换行、键值及壁纸起点。"""
    offset = 0
    fields: dict[str, int] = {}
    while offset < len(data):
        block = data[offset:offset + 1024]
        end = block.rfind(b"\n")
        if end < 0:
            break
        for line in block[:end].split(b"\n"):
            offset += len(line) + 1
            if line == b"WPS":
                if not data.endswith(b"\nWPE\n"):
                    raise ValueError("Missing Android wallpaper terminator")
                return fields, data[offset:-5]
            key, value = line.decode("ascii").split("=", 1)
            argb = int(value)
            if key in fields or not -(2**31) <= argb < 2**31 or str(argb) != value:
                raise ValueError(f"Invalid Android color entry: {key}")
            fields[key] = argb
    raise ValueError("Missing or unreachable Android wallpaper")


def check(output: Path, palette: dict[str, str], dark: bool, wallpaper: Path) -> None:
    """核对主题、日夜识别与内嵌图片，防止纯色背景或链接抢占壁纸。"""
    fields, photo = _read(output.read_bytes())
    if sha256(" ".join(sorted(fields)).encode("ascii")).hexdigest() != _KEYS_SHA:
        raise ValueError("Unverified Android key set")
    if fields != _colors(palette, dark) or any("wallpaper" in k.lower() or k == "WLS" for k in fields):
        raise ValueError("Android color table mismatch or wallpaper override")
    rgb = fields["windowBackgroundWhite"] & 0xFFFFFF
    channels = [v / 255 for v in rgb.to_bytes(3, "big")]
    linear = [v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4 for v in channels]
    luminance = sum(c * w for c, w in zip(linear, (.2126, .7152, .0722)))
    if (luminance < .5) != dark:
        raise ValueError("Unexpected Android day/night classification")
    if photo != wallpaper.read_bytes():
        raise ValueError("Android wallpaper data mismatch")
    with Image.open(BytesIO(photo)) as image:
        if image.format != "JPEG" or image.mode != "RGB":
            raise ValueError("Expected RGB JPEG wallpaper")
        image.load()
