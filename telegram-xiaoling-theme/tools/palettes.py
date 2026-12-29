"""三端共享的小零主题色。所有颜色均为不带井号的六位 RGB。"""
_PAIRS = {
    # 界面底色、面板、层次
    "bg": ("F2F6F3", "101C2C"),
    "panel": ("FFFDF8", "172639"),
    "raised": ("FFFFFF", "203449"),
    "hover": ("E9F4EF", "223A4C"),
    "line": ("DFE9E4", "2A4053"),
    "text": ("1C3040", "EDF5F7"),
    "muted": ("566E74", "A3BAC8"),
    "icon": ("607B7E", "91ABBE"),
    # 文字强调、实色按钮与按钮前景、列表选中
    "accent": ("086B64", "82E2C6"),
    "button": ("08766D", "75D9BC"),
    "on_button": ("FFFFFF", "0D302E"),
    "active": ("136E69", "265854"),
    "on_active": ("FFFFFF", "F1FFF9"),
    "active_muted": ("D1F4E8", "B4E3D9"),
    # 聊天气泡、链接、时间与双勾
    "incoming": ("FFFEF9", "1D3047"),
    "in_text": ("1A2E40", "F0F6FC"),
    "in_meta": ("627378", "ABC0D2"),
    "in_link": ("066A68", "83E5CB"),
    "outgoing": ("CFF4E6", "185550"),
    "out_text": ("133833", "E9FFF8"),
    "out_meta": ("376B60", "A2DACA"),
    "out_link": ("005E58", "9FFBE2"),
    "check": ("057260", "89EBCD"),
    "in_selected": ("D5EDE9", "2C495E"),
    "out_selected": ("A9E4D5", "236F67"),
    # 月牙、发夹、提醒、壁纸及服务消息
    "gold": ("9C5C16", "FFCC88"),
    "mint": ("82DDC1", "82DDC1"),
    "danger": ("C33F50", "FF8990"),
    "wall": ("DAE7E1", "122337"),
    "service": ("436765", "234055"),
    "on_service": ("FFFFFF", "F3FBFF"),
}
PALETTES = {mode: {k: pair[i] for k, pair in _PAIRS.items()}
            for i, mode in enumerate(("light", "dark"))}
