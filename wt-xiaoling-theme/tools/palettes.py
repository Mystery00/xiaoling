"""Windows Terminal 小零主题（晴空微语 · 亮色 / 星湾夜语 · 暗色）的 16 色 ANSI 方案与窗口主题定义。"""

SCHEME_NAMES = {
    "light": "小零 · 晴空微语",
    "dark": "小零 · 星湾夜语",
}

THEME_NAMES = {
    "light": "小零 · 晴空微语",
    "dark": "小零 · 星湾夜语",
}

# 16 色 ANSI 终端配色方案（全部严格对齐 Windows Terminal schema）
SCHEMES = {
    "light": {
        "name": SCHEME_NAMES["light"],
        "background": "#F4F9F8",
        "foreground": "#1C3040",
        "cursorColor": "#08766D",
        "selectionBackground": "#BCE8DC",
        # Standard ANSI 0-7（针对浅色终端背景保证清晰对比度）
        "black": "#1C3040",
        "red": "#B83345",
        "green": "#086E56",
        "yellow": "#8E570E",
        "blue": "#1F5EA8",
        "purple": "#73429E",
        "cyan": "#066B73",
        "white": "#526975",
        # Bright ANSI 8-15
        "brightBlack": "#5D7580",
        "brightRed": "#CC3B4E",
        "brightGreen": "#0B8265",
        "brightYellow": "#A16210",
        "brightBlue": "#246EC4",
        "brightPurple": "#864DB8",
        "brightCyan": "#097D86",
        "brightWhite": "#2E4657",
    },
    "dark": {
        "name": SCHEME_NAMES["dark"],
        "background": "#101A2B",
        "foreground": "#EAF4F7",
        "cursorColor": "#82E2C6",
        "selectionBackground": "#254C59",
        # Standard ANSI 0-7（深海靛蓝背景下的护眼高对比色）
        "black": "#18273E",
        "red": "#FF7A85",
        "green": "#7CE2BF",
        "yellow": "#F5C678",
        "blue": "#74B8FF",
        "purple": "#C99CFF",
        "cyan": "#6CE0E8",
        "white": "#C7DAE3",
        # Bright ANSI 8-15
        "brightBlack": "#7B95AE",
        "brightRed": "#FF9AA2",
        "brightGreen": "#9EF0D4",
        "brightYellow": "#FFD99B",
        "brightBlue": "#9ACBFF",
        "brightPurple": "#DDBBFF",
        "brightCyan": "#93EEF5",
        "brightWhite": "#F5FBFC",
    },
}

# Windows Terminal 窗口 / 标签栏主题（settings.json -> themes[]）
WT_THEMES = {
    "light": {
        "name": THEME_NAMES["light"],
        "window": {
            "applicationTheme": "light",
            "useMica": False,
            "frame": "#DCEBE7",
            "unfocusedFrame": "#E6F0ED",
        },
        "tabRow": {
            "background": "#E2F0EC",
            "unfocusedBackground": "#EBF3F1",
        },
        "tab": {
            "background": "terminalBackground",
            "unfocusedBackground": "#E2F0EC00",
            "showCloseButton": "hover",
        },
    },
    "dark": {
        "name": THEME_NAMES["dark"],
        "window": {
            "applicationTheme": "dark",
            "useMica": False,
            "frame": "#0A1220",
            "unfocusedFrame": "#0E1726",
        },
        "tabRow": {
            "background": "#0B1320",
            "unfocusedBackground": "#0E1726",
        },
        "tab": {
            "background": "terminalBackground",
            "unfocusedBackground": "#0B132000",
            "showCloseButton": "hover",
        },
    },
}

# 默认视觉样式预设
PRESETS = {
    "sticker": {
        "label": "右下角透明小零（自动适配明暗）",
        "alignment": "bottomRight",
        "stretch": "none",
        "opacity": 0.42,
        "sizes": {
            "sm": 300,
            "md": 400,
            "lg": 520,
        },
    },
    "scene": {
        "label": "全屏淡化场景插画",
        "alignment": "right",
        "stretch": "uniformToFill",
        "opacity_light": 0.22,
        "opacity_dark": 0.24,
    },
    "clean": {
        "label": "纯净配色（无背景图）",
    },
}
