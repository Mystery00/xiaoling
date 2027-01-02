#!/usr/bin/env python3
"""生成小零输入法（fcitx5-xiaoling-ime）专用键盘底图、微表情头像、应用图标及离线键盘效果预览图。"""

from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

REPO_ROOT = Path(__file__).resolve().parents[2]
PROJECT_DIR = Path(__file__).resolve().parents[1]
ASSETS_DIR = PROJECT_DIR / "assets"
PREVIEW_DIR = PROJECT_DIR / "preview"

SRC_LIGHT = REPO_ROOT / "ime-xiaoling-theme" / "art" / "晴空微语-亮色.png"
SRC_DARK = REPO_ROOT / "ime-xiaoling-theme" / "art" / "星湾夜语-暗色.png"
SRC_AVATAR = REPO_ROOT / "character" / "2026-12-23" / "小零的夕阳回眸.png"
CURSORS_DIR = REPO_ROOT / "xiaoling-cursors" / "assets"

MASCOTS = {
    "mascot_idle.png": "gaze.png",
    "mascot_deleting.png": "pout.png",
    "mascot_action.png": "wink.png",
    "mascot_sleepy.png": "closed.png",
}


def make_keyboard_bg(src_path: Path, dst_path: Path, out_size=(1440, 900)) -> Image.Image:
    """从 1568x882 原画裁切出 16:10 右侧半身特写键盘底图，保留人物完整性与左侧负空间。"""
    im = Image.open(src_path).convert("RGB")
    w, h = im.size
    # 纵向裁切 27% ~ 100%，头顶翘毛留约 10% 安全距，脸部落在 25%~40% 中上部
    y0 = int(round(h * 0.27))
    y1 = h
    crop_h = y1 - y0
    crop_w = int(round(crop_h * (out_size[0] / out_size[1])))
    x1 = w
    x0 = max(0, x1 - crop_w)
    cropped = im.crop((x0, y0, x1, y1)).resize(out_size, Image.Resampling.LANCZOS)
    cropped.save(dst_path, format="PNG", optimize=True)
    return cropped


def make_mascots() -> None:
    """导出 144x144 透明微表情 PNG（对应工具栏 36~40dp @ xxhdpi~xxxhdpi）。"""
    for out_name, src_name in MASCOTS.items():
        im = Image.open(CURSORS_DIR / src_name).convert("RGBA")
        # 裁掉边缘冗余透明边距后再留 6% 呼吸边，使工具栏小尺寸下脸部更饱满清晰
        bbox = im.getbbox()
        if bbox:
            im = im.crop(bbox)
        side = max(im.width, im.height)
        pad = int(round(side * 0.06))
        canvas = Image.new("RGBA", (side + pad * 2, side + pad * 2), (0, 0, 0, 0))
        canvas.paste(im, (pad + (side - im.width) // 2, pad + (side - im.height) // 2), im)
        out = canvas.resize((144, 144), Image.Resampling.LANCZOS)
        out.save(ASSETS_DIR / out_name, format="PNG", optimize=True)


def make_launcher_icons() -> None:
    """生成应用图标（512x512 整图 + 432x432 Android Adaptive Icon 前景/背景）。"""
    fg_size = 432
    # 1. 背景：星湾深靛蓝 + 右下微薄荷柔光径向渐变，满铺无边界
    bg = Image.new("RGBA", (fg_size, fg_size), (16, 28, 44, 255))
    bg_px = bg.load()
    cx, cy = fg_size * 0.72, fg_size * 0.78
    max_r = fg_size * 0.85
    for y in range(fg_size):
        for x in range(fg_size):
            dist = ((x - cx) ** 2 + (y - cy) ** 2) ** 0.5
            t = max(0.0, 1.0 - dist / max_r) ** 1.8
            r = int(round(16 + (117 - 16) * t * 0.28))
            g = int(round(28 + (217 - 28) * t * 0.28))
            b = int(round(44 + (188 - 44) * t * 0.28))
            bg_px[x, y] = (r, g, b, 255)
    bg.save(ASSETS_DIR / "ic_launcher_background.png", format="PNG", optimize=True)

    # 2. 前景：复用透明抠图 gaze.png，居中放入 66% Adaptive Icon 安全区，支持视差无方框边缘
    gaze = Image.open(CURSORS_DIR / "gaze.png").convert("RGBA")
    bbox = gaze.getbbox()
    if bbox:
        gaze = gaze.crop(bbox)
    inner = int(round(fg_size * 0.64))
    scale = min(inner / gaze.width, inner / gaze.height)
    gw, gh = int(round(gaze.width * scale)), int(round(gaze.height * scale))
    gaze_scaled = gaze.resize((gw, gh), Image.Resampling.LANCZOS)
    fg = Image.new("RGBA", (fg_size, fg_size), (0, 0, 0, 0))
    fg.paste(gaze_scaled, ((fg_size - gw) // 2, (fg_size - gh) // 2), gaze_scaled)
    fg.save(ASSETS_DIR / "ic_launcher_foreground.png", format="PNG", optimize=True)

    # 3. 512x512 合成整图（兼容旧版 mipmap 与展示）
    composed = Image.alpha_composite(bg, fg).resize((512, 512), Image.Resampling.LANCZOS)
    composed.save(ASSETS_DIR / "ic_launcher_xiaoling.png", format="PNG", optimize=True)


def hex_to_rgba(hex_str: str):
    """解析 #RRGGBB 或 #AARRGGBB 为 (R, G, B, A)。"""
    s = hex_str.lstrip("#")
    if len(s) == 6:
        return (int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16), 255)
    return (int(s[2:4], 16), int(s[4:6], 16), int(s[6:8], 16), int(s[0:2], 16))


def render_keyboard_preview(bg_img: Image.Image, mascot_img: Image.Image, palette: dict, dst_path: Path) -> None:
    """生成带渐变遮罩、常驻头像顶栏和 Gboard 26 键半透明键帽的模拟预览图，用于 UI 视觉审查。"""
    w, h = 1080, 780
    bar_h = 116
    kb_h = h - bar_h

    canvas = Image.new("RGBA", (w, h), hex_to_rgba(palette["bg"]))

    # 1. BOTTOM_END 锚定底图绘制到键盘区（含顶栏延伸或仅键盘区，这里铺满整个输入视图高度模拟 InputView）
    scale = max(w / bg_img.width, h / bg_img.height)
    rw, rh = int(round(bg_img.width * scale)), int(round(bg_img.height * scale))
    resized = bg_img.resize((rw, rh), Image.Resampling.LANCZOS).convert("RGBA")
    canvas.paste(resized, (w - rw, h - rh))

    # 2. 左实右透水平渐变遮罩，保护左侧字母区可读性并让右侧人物柔和显露
    grad = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    br, bg, bb, _ = hex_to_rgba(palette["bg"])
    gd = ImageDraw.Draw(grad)
    for x in range(w):
        t = x / (w - 1)
        if t < 0.25:
            alpha = palette["mask_left"]
        elif t < 0.72:
            ratio = (t - 0.25) / 0.47
            alpha = int(round(palette["mask_left"] * (1 - ratio) + palette["mask_right"] * ratio))
        else:
            alpha = palette["mask_right"]
        gd.line([(x, 0), (x, h)], fill=(br, bg, bb, alpha))
    canvas = Image.alpha_composite(canvas, grad)

    # 3. 顶部工具栏底色（轻微半透明分层）
    bar_overlay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    bd = ImageDraw.Draw(bar_overlay)
    bar_rgba = hex_to_rgba(palette["bar"])
    bd.rectangle([0, 0, w, bar_h], fill=(bar_rgba[0], bar_rgba[1], bar_rgba[2], 215))
    canvas = Image.alpha_composite(canvas, bar_overlay)

    # 常驻左侧小零头像
    m_size = 86
    m_resized = mascot_img.resize((m_size, m_size), Image.Resampling.LANCZOS)
    canvas.alpha_composite(m_resized, (24, (bar_h - m_size) // 2))

    # 工具栏模拟占位文字标签
    overlay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    try:
        font_main = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 44)
        font_alt = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 22)
        font_space = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 30)
    except OSError:
        font_main = ImageFont.load_default()
        font_alt = font_main
        font_space = font_main

    text_c = hex_to_rgba(palette["text"])
    alt_text_c = hex_to_rgba(palette["alt_text"])
    key_bg = hex_to_rgba(palette["key_bg"])
    func_bg = hex_to_rgba(palette["func_bg"])
    border_c = hex_to_rgba(palette["border"])
    accent_bg = hex_to_rgba(palette["accent_bg"])
    accent_text = hex_to_rgba(palette["accent_text"])
    space_text = hex_to_rgba(palette["space_text"])

    # 顶栏图标占位圆圈
    bar_icons = ["I", "C", "E", "1H", "..."]
    for idx, label in enumerate(bar_icons):
        cx = 220 + idx * 185
        cy = bar_h // 2
        draw.text((cx, cy), label, fill=alt_text_c, font=font_space, anchor="mm")

    # 4. 绘制 Gboard 26 键与底行
    rows = [
        [("q", "1"), ("w", "2"), ("e", "3"), ("r", "4"), ("t", "5"), ("y", "6"), ("u", "7"), ("i", "8"), ("o", "9"), ("p", "0")],
        [("a", "@"), ("s", "#"), ("d", "$"), ("f", "_"), ("g", "&"), ("h", "-"), ("j", "+"), ("k", "("), ("l", ")")],
        [("z", "`"), ("x", '"'), ("c", "'"), ("v", ":"), ("b", ";"), ("n", "!"), ("m", "?")],
    ]
    pad_x = 14
    gap_x = 12
    gap_y = 20
    top_y = bar_h + 18
    row_h = (kb_h - 36 - gap_y * 3) // 4
    key_w = (w - pad_x * 2 - gap_x * 9) // 10

    # 第 1 行
    for i, (ch, alt) in enumerate(rows[0]):
        x0 = pad_x + i * (key_w + gap_x)
        y0 = top_y
        draw.rounded_rectangle([x0, y0, x0 + key_w, y0 + row_h], radius=16, fill=key_bg, outline=border_c, width=2)
        draw.text((x0 + key_w / 2, y0 + row_h / 2 + 4), ch, fill=text_c, font=font_main, anchor="mm")
        draw.text((x0 + key_w - 14, y0 + 18), alt, fill=alt_text_c, font=font_alt, anchor="rm")

    # 第 2 行（居中缩进半键）
    r2_offset = pad_x + (key_w + gap_x) // 2
    y2 = top_y + (row_h + gap_y)
    for i, (ch, alt) in enumerate(rows[1]):
        x0 = r2_offset + i * (key_w + gap_x)
        draw.rounded_rectangle([x0, y2, x0 + key_w, y2 + row_h], radius=16, fill=key_bg, outline=border_c, width=2)
        draw.text((x0 + key_w / 2, y2 + row_h / 2 + 4), ch, fill=text_c, font=font_main, anchor="mm")
        draw.text((x0 + key_w - 14, y2 + 18), alt, fill=alt_text_c, font=font_alt, anchor="rm")

    # 第 3 行（Shift + 7 键 + 退格）
    y3 = top_y + (row_h + gap_y) * 2
    side_w = int(key_w * 1.48)
    draw.rounded_rectangle([pad_x, y3, pad_x + side_w, y3 + row_h], radius=18, fill=func_bg, outline=border_c, width=2)
    draw.text((pad_x + side_w / 2, y3 + row_h / 2), "^", fill=text_c, font=font_main, anchor="mm")

    r3_start = pad_x + side_w + gap_x + 4
    for i, (ch, alt) in enumerate(rows[2]):
        x0 = r3_start + i * (key_w + gap_x)
        draw.rounded_rectangle([x0, y3, x0 + key_w, y3 + row_h], radius=16, fill=key_bg, outline=border_c, width=2)
        draw.text((x0 + key_w / 2, y3 + row_h / 2 + 4), ch, fill=text_c, font=font_main, anchor="mm")
        draw.text((x0 + key_w - 14, y3 + 18), alt, fill=alt_text_c, font=font_alt, anchor="rm")

    bs_x0 = w - pad_x - side_w
    draw.rounded_rectangle([bs_x0, y3, w - pad_x, y3 + row_h], radius=18, fill=func_bg, outline=border_c, width=2)
    draw.text((bs_x0 + side_w / 2, y3 + row_h / 2), "<x", fill=text_c, font=font_space, anchor="mm")

    # 第 4 行（胶囊 ?123 + Emoji/, + 空格 + 。 + 药丸回车）
    y4 = top_y + (row_h + gap_y) * 3
    pill_r = row_h // 2
    sym_w = int(key_w * 1.52)
    ent_w = int(key_w * 1.62)
    punc_w = key_w
    draw.rounded_rectangle([pad_x, y4, pad_x + sym_w, y4 + row_h], radius=pill_r, fill=func_bg, outline=border_c, width=2)
    draw.text((pad_x + sym_w / 2, y4 + row_h / 2), "?123", fill=text_c, font=font_space, anchor="mm")

    comma_x0 = pad_x + sym_w + gap_x
    draw.rounded_rectangle([comma_x0, y4, comma_x0 + punc_w, y4 + row_h], radius=16, fill=func_bg, outline=border_c, width=2)
    draw.text((comma_x0 + punc_w / 2, y4 + row_h / 2 + 12), ",", fill=text_c, font=font_main, anchor="mm")

    ent_x0 = w - pad_x - ent_w
    period_x0 = ent_x0 - gap_x - punc_w
    sp_x0 = comma_x0 + punc_w + gap_x
    sp_x1 = period_x0 - gap_x

    draw.rounded_rectangle([sp_x0, y4, sp_x1, y4 + row_h], radius=18, fill=key_bg, outline=border_c, width=2)
    draw.text(((sp_x0 + sp_x1) / 2, y4 + row_h / 2), "Xiaohe  0", fill=space_text, font=font_space, anchor="mm")

    draw.rounded_rectangle([period_x0, y4, period_x0 + punc_w, y4 + row_h], radius=16, fill=func_bg, outline=border_c, width=2)
    draw.text((period_x0 + punc_w / 2, y4 + row_h / 2 + 8), "o", fill=text_c, font=font_alt, anchor="mm")

    draw.rounded_rectangle([ent_x0, y4, w - pad_x, y4 + row_h], radius=pill_r, fill=accent_bg)
    draw.text((ent_x0 + ent_w / 2, y4 + row_h / 2), "<-", fill=accent_text, font=font_main, anchor="mm")

    final = Image.alpha_composite(canvas, overlay).convert("RGB")
    final.save(dst_path, format="PNG", optimize=True)


def main() -> None:
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    PREVIEW_DIR.mkdir(parents=True, exist_ok=True)

    bg_light = make_keyboard_bg(SRC_LIGHT, ASSETS_DIR / "bg_xiaoling_light.png")
    bg_dark = make_keyboard_bg(SRC_DARK, ASSETS_DIR / "bg_xiaoling_dark.png")
    make_mascots()
    make_launcher_icons()

    mascot_idle = Image.open(ASSETS_DIR / "mascot_idle.png").convert("RGBA")

    render_keyboard_preview(
        bg_light,
        mascot_idle,
        {
            "bg": "#EFF6F4",
            "bar": "#E6F1EE",
            "key_bg": "#D1FFFDF8",
            "func_bg": "#B8DCE8E4",
            "border": "#1F08766D",
            "text": "#1C3040",
            "alt_text": "#506872",
            "accent_bg": "#08766D",
            "accent_text": "#FFFFFF",
            "space_text": "#6608766D",
            "mask_left": 185,
            "mask_right": 28,
        },
        PREVIEW_DIR / "preview_light.png",
    )
    render_keyboard_preview(
        bg_dark,
        mascot_idle,
        {
            "bg": "#101C2C",
            "bar": "#132234",
            "key_bg": "#CC1C2F46",
            "func_bg": "#A6142234",
            "border": "#2475D9BC",
            "text": "#EDF5F7",
            "alt_text": "#A6C0CF",
            "accent_bg": "#75D9BC",
            "accent_text": "#101C2C",
            "space_text": "#6675D9BC",
            "mask_left": 185,
            "mask_right": 52,
        },
        PREVIEW_DIR / "preview_dark.png",
    )
    print("Assets and previews generated successfully.")


if __name__ == "__main__":
    main()
