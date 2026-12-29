"""Windows 11 微软拼音自定义主题（小零 · 晴空微语 / 星湾夜语）色板定义。"""

THEMES = {
    "light": {
        "id": "light",
        "name": "小零 · 晴空微语（亮色）",
        "short_name": "晴空微语",
        "subtitle": "清透淡薄荷与奶白晴空，适配亮色系统主题与白天办公",
        "source_art": "晴空微语-亮色.png",
        "output_stem": "小零·晴空微语-亮色-2736x1539",
        # Windows 11 26H2 设置 -> 个性化 -> 文本输入 -> 自定义主题 对应配置
        "win11": {
            "window_bg": "#EFF6F4",        # 背景色
            "image_fit": "填充",           # 背景图片 -> 选择契合度
            "image_brightness": 96,        # 背景图片 -> 图像亮度（滑块保持居中即可，预览按 96% 计算）
            "accent": "#08766D",           # 主题色（选中高亮/强调色）
            "key_text": "#1C3040",         # 文本颜色（候选词与界面文字）
            "suggestion_text": "#086B64",  # 建议/高亮文本对比度校验参考色
            "key_bg": "#FFFDF8",           # 触摸键盘 -> 按键背景颜色（展开后按需设置）
            "key_bg_opacity": 82,          # 触摸键盘 -> 按键背景透明度参考 (%)
            "gold": "#9C5C16",             # 点缀暖金
        },
        # 预览模拟专用派生样式
        "preview": {
            "border": "rgba(28, 48, 64, 0.14)",
            "active_bg": "rgba(8, 118, 109, 0.14)",
            "active_bar": "#08766D",
            "muted": "#506872",
            "overlay_rgb": (255, 255, 255),
            "shadow": "0 12px 32px rgba(24, 52, 64, 0.14)",
        },
    },
    "dark": {
        "id": "dark",
        "name": "小零 · 星湾夜语（暗色）",
        "short_name": "星湾夜语",
        "subtitle": "深邃靛蓝与薄荷微光，适配暗色系统主题与夜间护眼",
        "source_art": "星湾夜语-暗色.png",
        "output_stem": "小零·星湾夜语-暗色-2736x1539",
        "win11": {
            "window_bg": "#101C2C",        # 背景色
            "image_fit": "填充",           # 背景图片 -> 选择契合度
            "image_brightness": 88,        # 背景图片 -> 图像亮度（滑块居中或略向左调暗）
            "accent": "#75D9BC",           # 主题色（选中高亮/强调色）
            "key_text": "#EDF5F7",         # 文本颜色（候选词与界面文字）
            "suggestion_text": "#82E2C6",  # 建议/高亮文本对比度校验参考色
            "key_bg": "#1C2F46",           # 触摸键盘 -> 按键背景颜色（展开后按需设置）
            "key_bg_opacity": 78,          # 触摸键盘 -> 按键背景透明度参考 (%)
            "gold": "#FFCC88",             # 点缀暖金
        },
        "preview": {
            "border": "rgba(130, 226, 198, 0.20)",
            "active_bg": "rgba(117, 217, 188, 0.18)",
            "active_bar": "#82E2C6",
            "muted": "#9BB3C4",
            "overlay_rgb": (10, 18, 30),
            "shadow": "0 14px 36px rgba(4, 10, 20, 0.48)",
        },
    },
}
