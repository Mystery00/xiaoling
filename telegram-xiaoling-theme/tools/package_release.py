"""按清单交付本地文件并逐项比对，避免夹入工作目录内容。"""
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo
from hashlib import sha256
from io import BytesIO
from PIL import Image
import re
from build import ROOT, DIST, TARGETS, MODES, themes
from android_theme import _read

OUT = ROOT / "dist"
INTRO = """小零 · 见信
晴空来信是薄荷与奶白的日景，月下回信是墨蓝与暖金的夜景。
先解压到一个文件夹，选择喜欢的一套。两个主题可以随时手动互换。
"""
GUIDES = {
    "Desktop": """Telegram Desktop  ·  .tdesktop-theme
1. 打开「设置 → 外观 → 对话壁纸 → 文件选择」。部分版本的入口在「聊天设置 → 聊天背景」。
2. 选择 Desktop 文件夹里的主题文件，倒计时内点「确定」或「保留更改」。不要再次解压主题文件。
3. 横屏插画已内嵌。想恢复原来的外观，在主题列表里选回原主题即可。若曾另设壁纸，可在对话壁纸里重选。
""",
    "Android": """Android  ·  .attheme
1. 把 Android 文件夹里喜欢的 .attheme 作为文件发到自己 Telegram 的「收藏夹」（Saved Messages）。
2. 在官方 Android 客户端里点开这个附件，预览后点「应用」。竖屏插画已内嵌。
3. 若只看到纯色，检查有无单聊专属背景，尝试普通气泡布局，或从「设置 → 聊天设置 → 聊天背景」选择同名竖屏 JPG。
""",
    "iOS": """iPhone 和 iPad  ·  .tgios-theme
1. 把 iOS 文件夹中喜欢的 .tgios-theme 作为文件发到自己 Telegram 的「收藏夹」（Saved Messages）。
2. 点开附件，预览并应用配色。若已有自己创建的同名云主题，请注意是否会被更新。
3. 将「壁纸」文件夹里的同名竖屏 JPG 存入照片。打开 Telegram 的「设置 → 外观 → 聊天背景」，从照片中选取这张图。
4. iOS 本地主题文本不能直接内嵌照片。选图前会显示同色系渐变，切换配色后如有需要请重新选图。
"""
}
FOOT = """使用提示
• 「收藏夹」会同步到 Telegram 云端，应用主题也可能同步到账号。若不想发送主题文件，可只把 JPG 拷贝到手机，在全局聊天背景中选图。
• 手机要发的是解压后的单个主题文件。请保留完整扩展名，不要改成 .txt。
• 如果主题自动切走，请检查夜间模式的定时切换。更换主题前可先记下原来用的主题名称。要恢复，在设置里选择原主题。
• 单独聊天设置的壁纸可能优先于全局背景。让插画保持清晰可关闭模糊、平铺。消息较多时会自然遮住部分画面。
• 预览里的头像与消息只用于演示，应用主题不会替换任何联系人或账号头像。
"""


def inspect_asset(file):
    data = file.read_bytes()
    suffix = file.suffix
    forbidden = (str(Path.home()), str(ROOT), "file:///", "t.me/", "library-file:", "chatgpt.com/", "drive.google.com/")
    if suffix == ".tdesktop-theme":
        with ZipFile(BytesIO(data)) as z:
            data = z.read("colors.tdesktop-theme")
    if suffix == ".attheme":
        _read(data)
        data = data.partition(b"WPS\n")[0]
    if suffix == ".jpg":
        with Image.open(file) as im:
            if im.getexif() or "xmp" in im.info or "comment" in im.info:
                raise ValueError("Unexpected photo metadata")
            im.verify()
        return
    txt = data.decode("utf-8")
    if any(s.casefold() in txt.casefold() for s in forbidden):
        raise ValueError("Unexpected link or local path")
    if re.search(r"https?://", txt) or '__AVATAR__' in txt or '__COLORS__' in txt:
        raise ValueError("External content or incomplete HTML")


def package(only=None):
    clients = [only] if only else list(GUIDES)
    note = INTRO
    if not only:
        note += "打开「预览与安装.html」可离线切换日夜与消息密度。「日夜对照.jpg」可直接看效果。\n"
    files = []
    for client, ext, _, _ in TARGETS:
        if client not in clients:
            continue
        note += "\n" + GUIDES[client]
        files.extend(f"{client}/小零·{name}.{ext}" for _, name in MODES)
    note += "\n" + FOOT
    data = {"使用说明.txt": note.encode("utf-8-sig")}
    if not only:
        (DIST / "使用说明.txt").write_bytes(data["使用说明.txt"])
        files.extend(["预览与安装.html", "日夜对照.jpg"])
    layouts = ["竖屏"] if only else ["横屏", "竖屏"]
    files.extend(f"壁纸/{name}-{layout}.jpg" for _, name in MODES for layout in layouts)
    for file in files:
        inspect_asset(DIST / file)
        data[file] = (DIST / file).read_bytes()
    target = OUT / ("小零·见信" + ("-" + only if only else "") + ".zip")
    prefix = target.stem + "/"
    with ZipFile(target, "w") as z:
        for name, blob in data.items():
            item = ZipInfo(prefix + name, (2026, 12, 28, 0, 0, 0))
            item.create_system = 0
            item.external_attr = 0x20
            z.writestr(item, blob, compress_type=ZIP_DEFLATED, compresslevel=9)
    with ZipFile(target) as z:
        if z.testzip() or z.namelist() != [prefix + f for f in data]:
            raise ValueError("Release ZIP verification failed")
        if any(z.read(prefix + k) != blob for k, blob in data.items()):
            raise ValueError("Release content mismatch")
    print(f"{only or 'All platforms'}: verified {len(data)} files, {target.stat().st_size} bytes")
    return target


if __name__ == "__main__":
    themes(check_only=True)
    OUT.mkdir(exist_ok=True)
    files = [package(client) for client in (None, "Android", "iOS")]
    (OUT / "SHA256SUMS.txt").write_text("".join(
        f"{sha256(file.read_bytes()).hexdigest()}  {file.name}\n" for file in files
    ), encoding="utf-8")
