"""把小零的透明帧序列封装为 Mousecape 2.0 主题，重新读取并校验两种分辨率的图集。"""

from dataclasses import dataclass
from functools import lru_cache
from io import BytesIO
from pathlib import Path
import plistlib
import sys

from PIL import Image, ImageCms
from variants import MINT, SUNSET


POINTS = 48
MASTER = 128
SIZES = (POINTS, POINTS * 2)
SRGB = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()


@dataclass(frozen=True)
class Edition:
    count: int
    filename: str
    title: str
    identifier: str
    p3fix: bool


def editions(variant=MINT):
    for count, tail, label, suffix in (
        (120, "-60fps", "60 fps", ".smooth"),
        (60, "", "30 fps", ""),
        (24, "-Compat", "兼容版", ".compat"),
    ):
        for fix in ((False, True) if variant == MINT and count != 60 else (False,)):
            yield Edition(
                count,
                variant.package + tail + ("-P3Fix" if fix else "") + ".cape",
                variant.theme + "（" + label + (" · P3 防偏红" if fix else "") + "）",
                "local.xiaoling.moonbeam." + variant.version + suffix + (".p3fix" if fix else ""),
                fix,
            )


def _linear(v):
    return v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4


def _encode(v):
    c = 12.92*v if v <= .0031308 else 1.055*v**(1/2.4) - .055
    return min(255, max(0, int(c*255 + .5)))


LINEAR = tuple(_linear(i/255) for i in range(256))


@lru_cache(maxsize=131072)
def _p3_rgb(r, g, b):
    # 原色 xy 扩为 (x/y, 1, (1-x-y)/y)，列缩放使白色为 D65 (0.3127, 0.3290)。
    # 下列有理数为 inverse(P3→XYZ) × (sRGB→XYZ)，每行和为 1。
    r, g, b = LINEAR[r], LINEAR[g], LINEAR[b]
    return (
        _encode((2442703*r + 527286*g) / 2969989),
        _encode((621563*r + 18103486*g) / 18725049),
        _encode((2529801*r + 10721482*g + 134840720*b) / 148092003),
    )


def srgb_to_p3(image):
    """对直通 RGBA 的 RGB 预补偿。透明度不参与传递函数或矩阵运算。"""
    if image.mode != "RGBA":
        raise ValueError("Expected RGBA for Display P3 conversion")
    out = Image.new("RGBA", image.size)
    out.putdata([(*_p3_rgb(r,g,b),a) if a else (0,0,0,0)
                 for r,g,b,a in image.get_flattened_data()])
    return out


def _check_icc(strip):
    data = strip.info.get("icc_profile")
    if not data:
        raise ValueError("Missing sRGB ICC profile")
    try:
        profile = ImageCms.getOpenProfile(BytesIO(data))
    except (OSError, ImageCms.PyCMSError) as exc:
        raise ValueError("Invalid ICC profile") from exc
    if profile.profile.xcolor_space.strip() != "RGB" or "srgb" not in ImageCms.getProfileDescription(profile).lower():
        raise ValueError("Expected sRGB ICC profile")


# 编号依据 Mousecape 的 MCDefs.m。新版会把 ArrowCtx 和 Arrow 同时注册，
# 两者必须同图同热点。右键菜单使用独立的 24 号光标。
ROLES = {
    "Arrow": ("Arrow", "ArrowS", "ArrowCtx"),
    "IBeam": ("IBeam", "IBeamS", "IBeamXOR"),
    "VerticalIBeam": (26,),
    "Hand": (13,),
    "OpenHand": (12,),
    "ClosedHand": (11,),
    "Copy": ("Copy", 5),
    "Alias": ("Alias", 2),
    "ContextMenu": (24,),
    "No": (3,),
    "Help": (40,),
    "Wait": ("Wait",),
    "AppStarting": (4,),
    "ZoomIn": (42,),
    "ZoomOut": (43,),
    "Crosshair": (7, 8, 20, 41),
    "SizeAll": ("Move",),
    "SizeWE": (17, 18, 19, 27, 28, 38),
    "SizeNS": (21, 22, 23, 31, 32, 36),
    "SizeNESW": (29, 30, 37),
    "SizeNWSE": (33, 34, 35),
}


def _identifier(key):
    prefix = "cursor" if isinstance(key, int) else "coregraphics"
    return f"com.apple.{prefix}.{key}"


def _sheet(frames, side, p3fix=False):
    # 逐帧缩小以隔离相邻帧。透明通道直接复制，避免在轮廓处叠乘两次。
    strip = Image.new("RGBA", (side, side * len(frames)))
    for i, frame in enumerate(frames):
        strip.paste(frame.resize((side, side), Image.Resampling.LANCZOS), (0, i * side))
    data = BytesIO()
    # 在最终尺寸转换一次。两种版本均保留 sRGB 标签，预补偿版供按 P3 原色直出时试用。
    if p3fix:
        strip = srgb_to_p3(strip)
    strip.save(data, format="PNG", icc_profile=SRGB)
    return data.getvalue()


def _fps(role, count):
    if count > 24:
        return count // 2
    return 24 if role in ("AppStarting", "Wait") else 16


def _geometry(hotspot):
    x, y = (float(value) * POINTS / MASTER for value in hotspot)
    if not (0 <= x < POINTS and 0 <= y < POINTS):
        raise ValueError(f"Invalid hotspot: {hotspot}")
    return {"HotSpotX": x, "HotSpotY": y, "PointsWide": float(POINTS), "PointsHigh": float(POINTS)}


def _verify_file(path, hotspots, edition):
    """按点击位置、帧时长和别名关系复核保存后的主题，解码每张 PNG 检查动画。"""
    with path.open("rb") as source:
        cape = plistlib.load(source)
    count = edition.count
    if (cape["Identifier"], cape["CapeName"]) != (edition.identifier, edition.title):
        raise ValueError(f"Unexpected cape identity: {path}")
    if (cape["Version"], cape["MinimumVersion"], cape["HiDPI"], cape["Animate"]) != (2, 2, True, True):
        raise ValueError(f"Unexpected cape metadata: {path}")
    cursors = cape["Cursors"]
    if len(cursors) != sum(map(len, ROLES.values())):
        raise ValueError(f"Unexpected cursor count: {len(cursors)}")
    for role, keys in ROLES.items():
        cursor = cursors[_identifier(keys[0])]
        if any(cursor != cursors[_identifier(k)] for k in keys[1:]):
            raise ValueError(f"Mismatched aliases: {role}")
        interval = 1.0 / _fps(role, count)
        expected = dict(PointsWide=POINTS, PointsHigh=POINTS, FrameCount=count,
                        FrameDuration=interval, BaseFrameDuration=interval)
        if hotspots is not None:
            expected.update(_geometry(hotspots[role]))
        if not all(0 <= cursor[key] < POINTS for key in ("HotSpotX", "HotSpotY")):
            raise ValueError(f"Invalid hotspot: {role}")
        if any(cursor[key] != value for key, value in expected.items()):
            raise ValueError(f"Unexpected timing or geometry: {role}")
        for size, data in zip(SIZES, cursor["Representations"], strict=True):
            with Image.open(BytesIO(data)) as strip:
                if (strip.format, strip.mode, strip.size) != ("PNG", "RGBA", (size, size * count)):
                    raise ValueError(f"Invalid animation sheet: {role} at {size}px")
                _check_icc(strip)
                first = strip.crop((0, 0, size, size)).tobytes()
                changed = False
                for y in range(0, strip.height, size):
                    frame = strip.crop((0, y, size, y + size))
                    if not frame.getbbox():
                        raise ValueError(f"Empty frame: {role} at {size}px, index {y // size}")
                    changed |= frame.tobytes() != first
                if not changed:
                    raise ValueError(f"Static cursor: {role} at {size}px")
    print(f"Verified {path.name}: {len(ROLES)} designs, {len(cursors)} identifiers, "
          f"{count} frames, {SIZES} px")


def verify(output, hotspots=None, variant=None):
    output = Path(output)
    if variant is None:
        variant = SUNSET if output.name == 'v3' or output.parent.name == 'v3' else MINT
    for edition in editions(variant):
        _verify_file(output / edition.filename, hotspots, edition)


def build(frames, hotspots, output, variant=MINT):
    """生成完整动画和兼容主题，保留独立标识以便同时导入。"""
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    source_count = len(frames["Arrow"])
    if source_count not in (60, 120):
        raise ValueError(f"Unsupported frame count: {source_count}")
    for edition in editions(variant):
        count = edition.count
        if count > source_count:
            continue
        cursors = {}
        for role, keys in ROLES.items():
            images = frames[role]
            if len(images) != source_count or any(f.size != (MASTER, MASTER) or f.mode != "RGBA" for f in images):
                raise ValueError(f"Expected {source_count} RGBA frames of {MASTER}px for {role}")
            # 从完整循环均匀取样，不截断表情或重复末帧。原版最多 24 帧。
            images = [images[(i * source_count + count // 2) // count] for i in range(count)]
            interval = 1.0 / _fps(role, count)
            entry = {
                **_geometry(hotspots[role]),
                "FrameCount": len(images),
                "FrameDuration": interval,
                "BaseFrameDuration": interval,
                "Representations": [_sheet(images, side, edition.p3fix) for side in SIZES],
            }
            for key in keys:
                cursors[_identifier(key)] = entry
        cape = {
            "Author": "小零",
            "CapeName": edition.title,
            "CapeVersion": float(variant.version[1:]),
            "Cloud": False,
            "HiDPI": True,
            "Animate": True,
            "Identifier": edition.identifier,
            "MinimumVersion": 2.0,
            "Version": 2.0,
            "Cursors": cursors,
        }
        path = output / edition.filename
        with path.open("wb") as target:
            plistlib.dump(cape, target, fmt=plistlib.FMT_BINARY)
        _verify_file(path, hotspots, edition)
    doc = Path(__file__).with_name("macOS.md").read_text(encoding="utf-8")
    if variant == SUNSET:
        doc = doc.replace(MINT.theme, SUNSET.theme).replace(MINT.package, SUNSET.package)
        doc = "".join(line for line in doc.splitlines(keepends=True) if "P3Fix" not in line)
    if source_count < 120:
        doc = "".join(line for line in doc.splitlines(keepends=True) if "-60fps" not in line)
    (output / "macOS.md").write_text(doc, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    from cursors import HOT
    verify(sys.argv[1], HOT)
