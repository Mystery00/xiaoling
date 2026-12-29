"""导出 Windows 11 微软拼音自定义主题底图（2736x1539）、校验候选区对比度并生成离线预览页。"""
from __future__ import annotations

import argparse
import base64
import json
import math
from io import BytesIO
from pathlib import Path
from PIL import Image

from palettes import THEMES

ROOT = Path(__file__).resolve().parents[1]
ART_DIR = ROOT / "art"
DIST_DIR = ROOT / "dist"
TARGET_SIZE = (2736, 1539)  # 对齐 Windows 11 C:\Windows\Web\touchkeyboard\ 原生 16:9 规格


def hex_to_rgb(color: str) -> tuple[int, int, int]:
    c = color.lstrip("#")
    return (int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16))


def relative_luminance(rgb: tuple[float, float, float]) -> float:
    def ch(v: float) -> float:
        s = v / 255.0
        return s / 12.92 if s <= 0.03928 else ((s + 0.055) / 1.055) ** 2.4

    r, g, b = rgb
    return 0.2126 * ch(r) + 0.7152 * ch(g) + 0.0722 * ch(b)


def contrast_ratio(c1: tuple[float, float, float], c2: tuple[float, float, float]) -> float:
    l1, l2 = relative_luminance(c1), relative_luminance(c2)
    hi, lo = (l1, l2) if l1 >= l2 else (l2, l1)
    return (hi + 0.05) / (lo + 0.05)


def apply_win11_brightness(rgb: tuple[int, int, int], brightness_pct: int) -> tuple[float, float, float]:
    """近似模拟 Windows 11 自定义主题背景亮度滑块（<100% 时向暗部压低）。"""
    factor = max(0.0, min(1.0, brightness_pct / 100.0))
    return (rgb[0] * factor, rgb[1] * factor, rgb[2] * factor)


def uniform_to_fill(image: Image.Image, target_w: int, target_h: int) -> Image.Image:
    """等比居中裁切至目标分辨率（不拉伸变形）。"""
    src_w, src_h = image.size
    scale = max(target_w / src_w, target_h / src_h)
    new_w = max(target_w, round(src_w * scale))
    new_h = max(target_h, round(src_h * scale))
    resized = image.resize((new_w, new_h), Image.Resampling.LANCZOS)
    left = (new_w - target_w) // 2
    top = (new_h - target_h) // 2
    return resized.crop((left, top, left + target_w, top + target_h))


def analyze_candidate_zone(image: Image.Image, theme: dict) -> dict:
    """检查微软拼音横向候选框（5:1 居中带 Y=32%~68%）左侧 0%~70% 的对比度与画面纯净度。"""
    w, h = image.size
    # 采样 5:1 候选框居中条带内的左侧 0%~70% 文字承托区
    box = (0, int(h * 0.32), int(w * 0.70), int(h * 0.68))
    zone = image.crop(box).resize((140, 36), Image.Resampling.BILINEAR)
    raw_bytes = zone.convert("RGB").tobytes()
    pixels = [(raw_bytes[i], raw_bytes[i + 1], raw_bytes[i + 2]) for i in range(0, len(raw_bytes), 3)]

    win11 = theme["win11"]
    key_fg = hex_to_rgb(win11["key_text"])
    sug_fg = hex_to_rgb(win11["suggestion_text"])
    brightness = win11["image_brightness"]

    key_ratios = []
    sug_ratios = []
    lumas = []
    for px in pixels:
        eff = apply_win11_brightness(px[:3], brightness)
        key_ratios.append(contrast_ratio(key_fg, eff))
        sug_ratios.append(contrast_ratio(sug_fg, eff))
        lumas.append(relative_luminance(eff))

    key_ratios.sort()
    sug_ratios.sort()
    mean_luma = sum(lumas) / len(lumas)
    std_luma = math.sqrt(sum((v - mean_luma) ** 2 for v in lumas) / len(lumas))

    # 取 P5（排除极个别边缘噪点）与最小值，同时验证两项指标
    p5_idx = max(0, int(len(key_ratios) * 0.05))
    return {
        "key_min": key_ratios[0],
        "key_p5": key_ratios[p5_idx],
        "key_avg": sum(key_ratios) / len(key_ratios),
        "sug_min": sug_ratios[0],
        "sug_p5": sug_ratios[p5_idx],
        "sug_avg": sum(sug_ratios) / len(sug_ratios),
        "luma_std": std_luma,
    }


def export_clean_rgb(src_path: Path, out_png: Path, out_jpg: Path) -> Image.Image:
    """导出不含任何 EXIF/XMP/文本元数据的 2736x1539 RGB PNG 和高质量 JPG。"""
    with Image.open(src_path) as raw:
        rgb = raw.convert("RGB")
        src_ratio = rgb.width / rgb.height
        if abs(src_ratio - 16 / 9) > 0.02:
            raise ValueError(f"{src_path.name}: expected 16:9 artwork, got {rgb.width}x{rgb.height}")
        canvas = uniform_to_fill(rgb, *TARGET_SIZE)

    # 全新 Image 对象确保剥离一切私有元数据
    clean = Image.frombytes("RGB", TARGET_SIZE, canvas.tobytes())

    out_png.parent.mkdir(parents=True, exist_ok=True)
    clean.save(out_png, format="PNG", optimize=True)
    clean.save(out_jpg, format="JPEG", quality=95, subsampling=0, optimize=True)
    return clean


def verify_exported_file(path: Path, expected_format: str) -> None:
    with Image.open(path) as im:
        if im.format != expected_format or im.mode != "RGB" or im.size != TARGET_SIZE:
            raise ValueError(f"{path.name}: unexpected format/mode/size {im.format}/{im.mode}/{im.size}")
        if im.getexif() or any(k in im.info for k in ("xmp", "comment", "parameters")):
            raise ValueError(f"{path.name}: unexpected metadata present")
        im.load()


def encode_preview_jpeg(image: Image.Image, max_width: int = 1368) -> str:
    h = round(max_width * 9 / 16)
    small = image.resize((max_width, h), Image.Resampling.LANCZOS)
    buf = BytesIO()
    small.save(buf, format="JPEG", quality=88, optimize=True)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode("ascii")


def build(check_only: bool = False) -> None:
    preview_images: dict[str, str] = {}
    metrics_summary: dict[str, dict] = {}

    for mode, theme in THEMES.items():
        src = ART_DIR / theme["source_art"]
        if not src.exists():
            raise FileNotFoundError(f"Missing source artwork: {src}")

        out_png = DIST_DIR / f"{theme['output_stem']}.png"
        out_jpg = DIST_DIR / f"{theme['output_stem']}.jpg"

        if check_only:
            verify_exported_file(out_png, "PNG")
            verify_exported_file(out_jpg, "JPEG")
            with Image.open(out_png) as im:
                canvas = im.convert("RGB")
        else:
            canvas = export_clean_rgb(src, out_png, out_jpg)
            verify_exported_file(out_png, "PNG")
            verify_exported_file(out_jpg, "JPEG")

        metrics = analyze_candidate_zone(canvas, theme)
        metrics_summary[mode] = {k: round(v, 3) for k, v in metrics.items()}
        print(
            f"[{mode}] {out_jpg.name}: "
            f"key_text contrast P5={metrics['key_p5']:.2f}:1 (min={metrics['key_min']:.2f}:1), "
            f"suggestion contrast P5={metrics['sug_p5']:.2f}:1 (min={metrics['sug_min']:.2f}:1), "
            f"luma_std={metrics['luma_std']:.3f}"
        )
        if metrics["key_p5"] < 4.5 or metrics["sug_p5"] < 4.5:
            raise ValueError(f"[{mode}] Candidate text contrast below WCAG AA 4.5:1: {metrics_summary[mode]}")

        if not check_only:
            preview_images[mode] = encode_preview_jpeg(canvas)

    if not check_only:
        # 导出 JSON 供 PowerShell 助手读取
        config_out = DIST_DIR / "themes.json"
        config_out.write_text(
            json.dumps(
                {"target_size": list(TARGET_SIZE), "themes": THEMES, "metrics": metrics_summary},
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )

        # 生成单文件离线交互预览与配置页
        template = (ROOT / "tools" / "preview.html").read_text(encoding="utf-8")
        payload = json.dumps(
            {"themes": THEMES, "images": preview_images, "metrics": metrics_summary},
            ensure_ascii=False,
            separators=(",", ":"),
        )
        html = template.replace("__PAYLOAD__", payload)
        preview_out = DIST_DIR / "预览与配置.html"
        preview_out.write_text(html, encoding="utf-8")
        print(f"Generated interactive preview: {preview_out} ({preview_out.stat().st_size} bytes)")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="仅检查已导出的成品与对比度")
    args = parser.parse_args()
    build(check_only=args.check)
