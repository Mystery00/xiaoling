"""离线核对 iOS 主题。可用 --swift 指向 Telegram-iOS 的 PresentationThemeCodable.swift 复核字段。"""

import argparse
from pathlib import Path
import re

from ios_theme import check, parse
from palettes import PALETTES


def swift_fields(source: Path) -> set[str]:
    """读取 Swift 声明的字段名及子类型，包括 CodingKeys 的改名规则。"""
    types = {}
    content = source.read_text(encoding="utf-8")
    for tag, body in re.findall(r"(?ms)^extension ([\w.]+): Codable \{(.*?)^\}", content):
        keys = re.search(r"enum CodingKeys: String, CodingKey \{(.*?)\}", body, re.S)
        if not keys:
            continue
        names = re.findall(r'case `?(\w+)`?(?: = "(\w+)")?', keys.group(1))
        children = re.findall(r"values\.decode\(([\w.]+)\.self, forKey: \.(\w+)\)", body)
        nested = {key: kind for kind, key in children}
        types[tag] = {rename or key: nested.get(key) for key, rename in names}

    def walk(tag, prefix):
        for key, child in types[tag].items():
            # 纯色气泡采用 bg + gradientBg，无需多段渐变、阴影或内部占位键。
            if tag == "PresentationThemeBubbleColorComponents" and key in (
                "bgList", "shadow", "__workaroundNonexistingKey"
            ):
                continue
            if child in types:
                yield from walk(child, prefix + key + ".")
            else:
                yield prefix + key

    return set(walk("PresentationTheme", ""))


def fields(tree, prefix=""):
    for key, value in tree.items():
        if isinstance(value, dict):
            yield from fields(value, prefix + key + ".")
        else:
            yield prefix + key


def contrast(a, b):
    def luminance(hex_color):
        channels = (v / 255 for v in bytes.fromhex(hex_color))
        linear = (v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in channels)
        return sum(c * k for c, k in zip(linear, (0.2126, 0.7152, 0.0722)))

    high, low = sorted((luminance(a), luminance(b)), reverse=True)
    return (high + 0.05) / (low + 0.05)


def main():
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("files", nargs="+", type=Path)
    args.add_argument("--swift", type=Path, help="可选，Telegram-iOS 官方主题编解码器的本地副本")
    options = args.parse_args()
    expected = swift_fields(options.swift) if options.swift else None
    for file in options.files:
        tree = parse(file.read_bytes())
        dark = tree["dark"] == "true"
        mode = "dark" if dark else "light"
        check(file, PALETTES[mode], dark, file.with_suffix(".jpg"))
        actual = set(fields(tree))
        if expected is not None and expected != actual:
            raise ValueError(f"Unknown fields: {actual - expected}. Missing fields: {expected - actual}")

        ratios = []
        for direction in ("incoming", "outgoing"):
            message = tree["chat"]["message"][direction]
            for state in message["bubble"].values():
                for key in ("primaryText", "secondaryText", "linkText"):
                    ratios.append(contrast(state["bg"], message[key]))
        if min(ratios) < 4.5:
            raise ValueError(f"Low text contrast in {mode} bubbles")
        print(f"iOS {mode} OK. {len(actual)} fields. Minimum bubble contrast {min(ratios):.2f}:1.")


if __name__ == "__main__":
    main()
