"""制作三端的浅色和深色原生主题，并检查最终落盘的文件。"""
from pathlib import Path
import argparse
import base64
import json

from PIL import Image
import android_theme
import desktop_theme
import ios_theme
from palettes import PALETTES
from check_ios import contrast, fields

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "release"
MODES = [("light", "晴空来信"), ("dark", "月下回信")]
TARGETS = (
    ("Desktop", "tdesktop-theme", desktop_theme, "横屏"),
    ("Android", "attheme", android_theme, "竖屏"),
    ("iOS", "tgios-theme", ios_theme, "竖屏"),
)


def validate_art(path: Path, portrait: bool):
    with Image.open(path) as photo:
        if (photo.format != "JPEG" or photo.mode != "RGB" or photo.getexif()
                or "comment" in photo.info or "xmp" in photo.info):
            raise ValueError("Expected RGB JPEG without private metadata")
        if (photo.width < photo.height) != portrait:
            raise ValueError("Wrong artwork orientation")
        photo.load()


def verify_chat(p):
    ratios = [contrast(p[bg], p[fg]) for bg, keys in (
        ("panel", "text muted accent"), ("button", "on_button"),
        ("active", "on_active active_muted"), ("service", "on_service"),
        ("incoming", "in_text in_meta in_link"), ("outgoing", "out_text out_meta out_link check"),
    ) for fg in keys.split()]
    if min(ratios) < 4.5:
        raise ValueError("Insufficient contrast in shared colors")
    return min(ratios)


def themes(check_only=False):
    for mode, label in MODES:
        p = PALETTES[mode]
        dark = mode == "dark"
        title = f"小零·{label}"
        print(f"{mode}: minimum contrast {verify_chat(p):.2f}:1")
        for client, ext, module, layout in TARGETS:
            out = DIST / client / f"{title}.{ext}"
            art = DIST / "壁纸" / f"{label}-{layout}.jpg"
            validate_art(art, layout == "竖屏")
            if not check_only:
                module.build(out, title, p, dark, art)
            module.check(out, p, dark, art)
            if client == "iOS":
                tree = ios_theme.parse(out.read_bytes())
                if tree["name"] != title or len(list(fields(tree))) != 440:
                    raise ValueError("Unexpected iOS title or field count")
            print(f"{client}: {out.stat().st_size} bytes OK")


def preview():
    template = (ROOT / "tools" / "preview.html").read_text(encoding="utf-8")
    payload = json.dumps(PALETTES, ensure_ascii=False, separators=(",", ":"))
    avatar = base64.b64encode((ROOT / "art" / "薄荷回眸-预览头像.png").read_bytes())
    html = template.replace("__COLORS__", payload).replace("__AVATAR__", avatar.decode("ascii"))
    (DIST / "预览与安装.html").write_text(html, encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="只检查已生成的主题")
    parser.add_argument("--themes-only", action="store_true", help="只制作主题文件")
    options = parser.parse_args()
    themes(options.check)
    if not options.check and not options.themes_only:
        preview()
