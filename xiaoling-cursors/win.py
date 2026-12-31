"""制作 Windows 多分辨率动态光标，并在 Windows 上离屏核验每个动画步骤。"""
from __future__ import annotations

import hashlib
from pathlib import Path
from struct import pack, unpack_from
import sys

from PIL import Image
from variants import MINT


ROOT = Path(__file__).resolve().parent
ROLES = ("Arrow Help AppStarting Wait Crosshair IBeam NWPen No SizeNS SizeWE "
         "SizeNWSE SizeNESW SizeAll UpArrow Hand Pin Person").split()
SIZES = (64, 48, 32, 96)  # 零尺寸请求优先读取首项，指定尺寸时由 Windows 选图。
# Windows 11 实时 DXGI 实测表明，60/120 帧的 .ani 会频繁回退为 1-bit MASKED_COLOR，
# 导致半透明边缘失去混合并闪烁；30 帧（15 fps，每帧 4 jiffy，完整 2 秒循环）稳定走真 Alpha。
STEPS = 30
# 仅影响 1-bit AND 蒙版（供掩码路径回退），对真 32 位 Alpha 与 DrawIconEx 零损失。
MASK_ALPHA = 128


def _header(steps):
    _check(steps in (24, 30, 60, 120), steps)
    return pack("<9I", 36, steps, steps, 0, 0, 32, 1, 120 // steps, 1)


def _check(ok, where):
    if not ok:
        raise ValueError(f"Invalid cursor data: {where}")


def _hotspot(xy, size):
    _check(len(xy) == 2 and all(0 <= x < 128 for x in xy), xy)
    # Win32 可从 64 或 96 像素表示二次缩放。对四款落在取整分界的指针，
    # 在 128 格设计图上将热点对齐到附近实心像素，使四档直读和系统缩放一致。
    aligned = {(29, 60): (28, 60), (7, 82): (7, 80),
               (72, 50): (72, 51), (56, 50): (56, 51)}
    return tuple(min(size-1, int(x*size/128 + .5)) for x in aligned.get(tuple(xy), xy))


def _chunk(tag, body):
    return tag + pack("<I", len(body)) + body + b"\0" * (len(body) % 2)


def _cur(im, xy):
    _check(im.mode == "RGBA" and im.size == (128, 128), (im.mode, im.size))
    entries = [pack("<3H", 0, 2, len(SIZES))]
    images = []
    start = 6 + 16 * len(SIZES)
    for size in SIZES:
        # DIB 的颜色和单色 AND 掩码均从底行向上排列，各行按 4 字节对齐。
        # 全透明像素归零 RGB 避免残留脏色；AND 掩码按半透明阈值裁切，防止偶发掩码回退出现深色外圈。
        frame = im.resize((size, size), Image.Resampling.LANCZOS)
        cleaned = Image.new("RGBA", (size, size))
        cleaned.putdata([(r, g, b, a) if a else (0, 0, 0, 0)
                         for r, g, b, a in frame.get_flattened_data()])
        pixels = cleaned.tobytes("raw", "BGRA", 0, -1)
        mask = cleaned.getchannel("A").point(lambda a: 255 if a < MASK_ALPHA else 0, "1")
        data = pixels + mask.tobytes("raw", "1", 4*((size+31)//32), -1)
        dib = pack("<IiiHH6I", 40, size, size*2, 1, 32, 0, len(data), 0, 0, 0, 0) + data
        entries.append(pack("<4B2H2I", size, size, 0, 0, *_hotspot(xy, size), len(dib), start))
        images.append(dib)
        start += len(dib)
    return b"".join(entries + images)


def _ani(images, xy):
    header = _header(len(images))
    body = b"fram" + b"".join(_chunk(b"icon", _cur(im, xy)) for im in images)
    # 所有帧时长相同。Windows 直接沿用 anih 的默认间隔，无需重复的 rate 或 seq 块。
    return _chunk(b"RIFF", b"ACON" + _chunk(b"anih", header) + _chunk(b"LIST", body))


def _sample(images, steps):
    total = len(images)
    _check(steps in (24, 30, 60, 120) and total >= steps and total % steps == 0, (total, steps))
    stride = total // steps
    return images[::stride]


def build(frames, hotspots, output, variant=MINT, steps=STEPS):
    output = Path(output)
    folder = output / "Cursors"
    folder.mkdir(parents=True, exist_ok=True)
    manifest = []
    for role in ROLES:
        raw = _ani(_sample(frames[role], steps), hotspots[role])
        (folder / f"{role}.ani").write_bytes(raw)
        manifest.append(f"{hashlib.sha256(raw).hexdigest()}  {role}.ani")
    (output / "SHA256SUMS").write_text("\n".join(manifest)+"\n", encoding="ascii")
    for src in (ROOT / "windows").glob("*"):
        if src.suffix in {".ps1", ".cmd"}:
            encoding = "utf-8-sig" if src.suffix == ".ps1" else "ascii"
            content = src.read_text(encoding=encoding)
            if src.suffix == ".ps1":
                # 不同方案使用独立的当前用户目录，避免误读旧方案的注册表备份。
                content = content.replace("'小零 · 月光信号'", repr(variant.theme))
                content = content.replace(r"ZeroCursors\Xiaoling-Moonbeam", "ZeroCursors\\" + variant.package)
            (output / src.name).write_text(content, encoding=encoding, newline="\r\n")
    doc = (ROOT / "Windows.md").read_text(encoding="utf-8")
    doc = doc.replace(MINT.theme, variant.theme).replace(MINT.package, variant.package)
    (output / "Windows.md").write_text(doc.replace("15 帧/秒", f"{steps//2} 帧/秒"),
                                        encoding="utf-8")
    verify(output, hotspots)


def _inspect(data, path, xy, steps):
    head = b"RIFF" + pack("<I", len(data)-8) + b"ACON" + _chunk(b"anih", _header(steps))
    head += b"LIST" + pack("<I", len(data)-len(head)-8) + b"fram"
    _check(data.startswith(head), path)
    offset = len(head)
    points = {}
    for index in range(steps):
        name, length = unpack_from("<4sI", data, offset)
        start = offset + 8
        _check(name == b"icon" and unpack_from("<3H", data, start) == (0, 2, len(SIZES)), path)
        ptr = 6 + 16 * len(SIZES)
        for j, size in enumerate(SIZES):
            w,h,_,_,x,y,n,p = unpack_from("<4B2H2I", data, start+6+16*j)
            _check(w == h == size and p == ptr and max(x,y) < size, (path, index, size))
            _check(points.setdefault(size, (x,y)) == (x,y), (path, index, "hotspot"))
            if xy is not None:
                _check(_hotspot(xy, size) == (x,y), (path, size, xy))
            _check(unpack_from("<IiiHHI", data, start+p) == (40, size, size*2, 1, 32, 0), path)
            stride = 4*((size+31)//32)
            _check(n == 40 + size*(size*4 + stride), path)
            px_off = start + p + 40
            px_raw = data[px_off : px_off + size*size*4]
            mask_raw = data[px_off + size*size*4 : px_off + size*size*4 + size*stride]
            frame_im = Image.frombytes("RGBA", (size, size), px_raw, "raw", "BGRA", 0, -1)
            _check(all(a or not (r or g or b) for r, g, b, a in frame_im.get_flattened_data()),
                   (path, index, size, "dirty transparent RGB"))
            expected_mask = frame_im.getchannel("A").point(lambda a: 255 if a < MASK_ALPHA else 0, "1")
            _check(mask_raw == expected_mask.tobytes("raw", "1", stride, -1),
                   (path, index, size, "mask threshold"))
            ptr += n
        _check(ptr == length, path)
        offset = start + length
    _check(offset == len(data), path)
    return points


def _native(path, points, steps):
    # 只加载私有句柄并在内存位图上绘制，不调用 SetCursor 或修改桌面。
    import ctypes as c
    user = c.WinDLL("user32", use_last_error=True)
    gdi = c.WinDLL("gdi32", use_last_error=True)
    D, P = c.c_uint32, c.c_void_p

    class Info(c.Structure):
        _fields_ = [("icon", D), ("x", D), ("y", D), ("mask", P), ("color", P)]

    for func in (user.LoadImageW, user.GetCursorFrameInfo, gdi.CreateCompatibleDC,
                 gdi.CreateDIBSection, gdi.SelectObject):
        func.restype = P

    for size, point in points.items():
        handle = P(user.LoadImageW(None, str(path.resolve()), 2, size, size, 0x10))
        if not handle:
            raise OSError(f"Cannot load {path} at {size}px: {c.get_last_error()}")
        dc, pixels = P(gdi.CreateCompatibleDC(None)), P()
        dib = pack("<IiiHH6I", 40, size, -size, 1, 32, 0, 0, 0, 0, 0, 0)
        bmp = P(gdi.CreateDIBSection(dc, dib, 0, c.byref(pixels), None, 0))
        old = P(gdi.SelectObject(dc, bmp))
        try:
            _check(dc and bmp and old and pixels, "DIB section")
            seen = set()
            for index in range(steps):
                where = (path, size, index)
                rate, count = D(), D()
                frame = P(user.GetCursorFrameInfo(handle, 0, index, c.byref(rate), c.byref(count)))
                _check(frame and (rate.value, count.value) == (120//steps, steps), (where, "timing"))
                info = Info()
                _check(user.GetIconInfo(frame, c.byref(info)), where)
                try:
                    bitmap = (D * 8)()
                    _check(gdi.GetObjectW(P(info.color), c.sizeof(bitmap), bitmap), where)
                    _check(bitmap[1] == bitmap[2] == size, (where, "size"))
                    _check(not info.icon and (info.x, info.y) == point, (where, "hotspot", point, (info.x, info.y)))
                finally:
                    gdi.DeleteObject(P(info.mask))
                    gdi.DeleteObject(P(info.color))
                c.memset(pixels, 0, size*size*4)
                _check(user.DrawIconEx(dc, 0, 0, handle, size, size, index, None, 3), where)
                gdi.GdiFlush()
                result = c.string_at(pixels, size*size*4)
                _check(result.strip(b"\0"), (where, "transparent"))
                seen.add(result)
            _check(len(seen) > 1, (path, size, "static"))
        finally:
            gdi.SelectObject(dc, old)
            gdi.DeleteObject(bmp)
            gdi.DeleteDC(dc)
            user.DestroyCursor(handle)


def verify(output, hotspots=None):
    output = Path(output)
    lines = (output / "SHA256SUMS").read_text(encoding="ascii").splitlines()
    for i, role in enumerate(ROLES):
        path = output / "Cursors" / f"{role}.ani"
        data = path.read_bytes()
        if i == 0:
            steps, = unpack_from("<I", data, 24)
        _check(lines[i] == f"{hashlib.sha256(data).hexdigest()}  {path.name}", path)
        points = _inspect(data, path, None if hotspots is None else hotspots[role], steps)
        if sys.platform == "win32":
            _native(path, points, steps)
    mode = "Win32 + RIFF" if sys.platform == "win32" else "RIFF only"
    print(f"{mode} OK: {len(ROLES)} cursors x {len(SIZES)} sizes x {steps} steps at {steps//2} fps")


if __name__ == "__main__":
    from cursors import HOT
    verify(Path(sys.argv[1]), HOT)
