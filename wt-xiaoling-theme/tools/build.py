"""构建并校验 Windows Terminal 小零主题素材、16 色 ANSI 方案、窗口主题与离线交互预览页。"""
from __future__ import annotations

import argparse
import base64
import json
from io import BytesIO
from pathlib import Path
from PIL import Image

from palettes import PRESETS, SCHEMES, SCHEME_NAMES, THEME_NAMES, WT_THEMES

ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = ROOT.parent
ART_DIR = ROOT / "art"
DIST_DIR = ROOT / "dist"
IMG_DIR = DIST_DIR / "images"

STICKER_SRC = ART_DIR / "终端小零-右下角立绘.png"
SCENE_SOURCES = {
    "light": REPO_ROOT / "assets" / "wallpapers" / "light" / "电脑壁纸-晴空海廊.png",
    "dark": REPO_ROOT / "assets" / "wallpapers" / "dark" / "电脑壁纸-暮色星湾.png",
}


def hex_to_rgb(color: str) -> tuple[int, int, int]:
    c = color.lstrip("#")
    return (int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16))


def relative_luminance(rgb: tuple[int, int, int]) -> float:
    def ch(v: int) -> float:
        s = v / 255.0
        return s / 12.92 if s <= 0.03928 else ((s + 0.055) / 1.055) ** 2.4

    r, g, b = rgb
    return 0.2126 * ch(r) + 0.7152 * ch(g) + 0.0722 * ch(b)


def contrast_ratio(fg_hex: str, bg_hex: str) -> float:
    l1 = relative_luminance(hex_to_rgb(fg_hex))
    l2 = relative_luminance(hex_to_rgb(bg_hex))
    hi, lo = (l1, l2) if l1 >= l2 else (l2, l1)
    return (hi + 0.05) / (lo + 0.05)


def verify_schemes() -> dict[str, dict]:
    """核验亮/暗两套 16 色 ANSI 方案的 WCAG 对比度与必填键完整性。"""
    required_keys = {
        "name", "background", "foreground", "cursorColor", "selectionBackground",
        "black", "red", "green", "yellow", "blue", "purple", "cyan", "white",
        "brightBlack", "brightRed", "brightGreen", "brightYellow",
        "brightBlue", "brightPurple", "brightCyan", "brightWhite",
    }
    semantic_keys = ("red", "green", "yellow", "blue", "purple", "cyan", "brightBlack")
    report: dict[str, dict] = {}
    for mode, scheme in SCHEMES.items():
        missing = required_keys - set(scheme.keys())
        if missing:
            raise ValueError(f"[{mode}] Missing ANSI scheme keys: {sorted(missing)}")
        bg = scheme["background"]
        fg_ratio = contrast_ratio(scheme["foreground"], bg)
        if fg_ratio < 10.0:
            raise ValueError(f"[{mode}] Foreground contrast too low: {fg_ratio:.2f}:1")
        sem_ratios = {k: round(contrast_ratio(scheme[k], bg), 2) for k in semantic_keys}
        min_sem = min(sem_ratios.values())
        if min_sem < 4.5:
            raise ValueError(f"[{mode}] Semantic ANSI color below 4.5:1: {sem_ratios}")
        report[mode] = {
            "foreground_contrast": round(fg_ratio, 2),
            "min_semantic_contrast": min_sem,
            "semantic_contrasts": sem_ratios,
        }
        print(f"[{mode}] ANSI scheme OK: foreground={fg_ratio:.2f}:1, min_semantic={min_sem:.2f}:1")
    return report


def prepare_sticker(src_path: Path) -> Image.Image:
    """校验透明 RGBA 原画并裁切整理：底部贴齐画布底边，右侧保留轻微防滚动条遮挡留白。"""
    if not src_path.exists():
        raise FileNotFoundError(f"Missing sticker artwork: {src_path}")
    with Image.open(src_path) as raw:
        if raw.mode != "RGBA":
            raise ValueError(f"{src_path.name}: expected RGBA transparent PNG, got {raw.mode}")
        rgba = raw.copy()

    # 检查上左、上右角必须为完全透明，避免误用带不透明背景的图
    w, h = rgba.size
    for x, y in ((0, 0), (w - 1, 0), (4, 4), (w - 5, 4)):
        if rgba.getpixel((x, y))[3] > 8:
            raise ValueError(f"{src_path.name}: top corner ({x},{y}) is not transparent")

    alpha = rgba.getchannel("A")
    bbox = alpha.getbbox()
    if not bbox:
        raise ValueError(f"{src_path.name}: image is completely transparent")

    # 裁剪到人物紧凑包围盒（保留底部直接贴底，避免在终端右下角悬空）
    cropped = rgba.crop(bbox)
    cw, ch = cropped.size
    pad_top = max(8, round(ch * 0.02))
    pad_left = max(8, round(cw * 0.03))
    pad_right = max(14, round(cw * 0.05))  # 为终端右侧滚动条留出适度呼吸边距

    canvas = Image.new("RGBA", (cw + pad_left + pad_right, ch + pad_top), (0, 0, 0, 0))
    canvas.paste(cropped, (pad_left, pad_top))
    return canvas


def export_sticker_sizes(master: Image.Image) -> dict[str, Path]:
    IMG_DIR.mkdir(parents=True, exist_ok=True)
    outputs: dict[str, Path] = {}
    mw, mh = master.size
    for size_key, target_h in PRESETS["sticker"]["sizes"].items():
        target_w = max(1, round(mw * target_h / mh))
        resized = master.resize((target_w, target_h), Image.Resampling.LANCZOS)
        clean = Image.frombytes("RGBA", resized.size, resized.tobytes())
        out_path = IMG_DIR / f"xiaoling-sticker-{size_key}.png"
        clean.save(out_path, format="PNG", optimize=True)
        outputs[size_key] = out_path
        print(f"[sticker:{size_key}] {out_path.name} ({target_w}x{target_h}, {out_path.stat().st_size} bytes)")
    return outputs


def export_scene_images() -> dict[str, Path]:
    IMG_DIR.mkdir(parents=True, exist_ok=True)
    outputs: dict[str, Path] = {}
    for mode, src in SCENE_SOURCES.items():
        if not src.exists():
            raise FileNotFoundError(f"Missing scene wallpaper source: {src}")
        with Image.open(src) as raw:
            rgb = raw.convert("RGB")
            clean = Image.frombytes("RGB", rgb.size, rgb.tobytes())
        out_path = IMG_DIR / f"xiaoling-scene-{mode}.jpg"
        clean.save(out_path, format="JPEG", quality=92, subsampling=0, optimize=True)
        outputs[mode] = out_path
        print(f"[scene:{mode}] {out_path.name} ({clean.width}x{clean.height}, {out_path.stat().st_size} bytes)")
    return outputs


def encode_data_uri(path: Path, mime: str, max_dim: int | None = None) -> str:
    with Image.open(path) as im:
        if max_dim and max(im.size) > max_dim:
            im.thumbnail((max_dim, max_dim), Image.Resampling.LANCZOS)
        buf = BytesIO()
        fmt = "PNG" if mime == "image/png" else "JPEG"
        if fmt == "JPEG":
            im.convert("RGB").save(buf, format="JPEG", quality=86, optimize=True)
        else:
            im.save(buf, format="PNG", optimize=True)
    return f"data:{mime};base64," + base64.b64encode(buf.getvalue()).decode("ascii")


def build(check_only: bool = False) -> None:
    metrics = verify_schemes()

    if check_only:
        for size_key in PRESETS["sticker"]["sizes"]:
            p = IMG_DIR / f"xiaoling-sticker-{size_key}.png"
            with Image.open(p) as im:
                if im.mode != "RGBA" or im.height != PRESETS["sticker"]["sizes"][size_key]:
                    raise ValueError(f"Invalid sticker artifact: {p}")
                im.load()
        for mode in ("light", "dark"):
            p = IMG_DIR / f"xiaoling-scene-{mode}.jpg"
            with Image.open(p) as im:
                if im.format != "JPEG" or im.mode != "RGB":
                    raise ValueError(f"Invalid scene artifact: {p}")
                im.load()
        manifest_path = DIST_DIR / "manifest.json"
        data = json.loads(manifest_path.read_text(encoding="utf-8"))
        if len(data["schemes"]) != 2 or len(data["themes"]) != 2:
            raise ValueError("Invalid manifest.json contents")
        print("CHECK PASS: all schemes, themes, images and manifest verified.")
        return

    master = prepare_sticker(STICKER_SRC)
    stickers = export_sticker_sizes(master)
    scenes = export_scene_images()

    manifest = {
        "schemeNames": SCHEME_NAMES,
        "themeNames": THEME_NAMES,
        "schemes": [SCHEMES["light"], SCHEMES["dark"]],
        "themes": [WT_THEMES["light"], WT_THEMES["dark"]],
        "presets": PRESETS,
        "metrics": metrics,
        "images": {
            "stickers": {k: v.name for k, v in stickers.items()},
            "scenes": {k: v.name for k, v in scenes.items()},
        },
    }
    DIST_DIR.mkdir(parents=True, exist_ok=True)
    (DIST_DIR / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    # 离线交互预览页
    preview_payload = {
        "schemes": SCHEMES,
        "themes": WT_THEMES,
        "presets": PRESETS,
        "metrics": metrics,
        "stickerUri": encode_data_uri(stickers["md"], "image/png"),
        "sceneUris": {
            "light": encode_data_uri(scenes["light"], "image/jpeg", max_dim=1280),
            "dark": encode_data_uri(scenes["dark"], "image/jpeg", max_dim=1280),
        },
    }
    template = (ROOT / "tools" / "preview.html").read_text(encoding="utf-8")
    html = template.replace("__PAYLOAD__", json.dumps(preview_payload, ensure_ascii=False, separators=(",", ":")))
    out_html = DIST_DIR / "预览与说明.html"
    out_html.write_text(html, encoding="utf-8")
    print(f"Generated interactive preview: {out_html} ({out_html.stat().st_size} bytes)")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="仅检查构建产物与配色对比度")
    args = parser.parse_args()
    build(check_only=args.check)
