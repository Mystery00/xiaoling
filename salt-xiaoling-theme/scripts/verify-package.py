"""检查发行包边界，可选用用户指定的 SPW 运行时执行主机绑定测试。"""

import argparse
import hashlib
import json
import os
from pathlib import Path
import struct
import subprocess
from tempfile import TemporaryDirectory
import zipfile

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
PLUGIN = "vip.mystery0.spw.xiaoling"
VERSION = "1.4.0"
ENTRY = PLUGIN + ".XiaolingPlugin"
PACKAGE = ROOT / "build/libs" / f"plugin-{PLUGIN}-{VERSION}.spmod"
PREFIX = "classes/" + PLUGIN.replace(".", "/") + "/"
ASSETS = {
    "classes/art/background-light.png",
    "classes/art/background-dark.png",
    "classes/art/icon-atlas.png",
    "classes/art/transport-atlas.png",
    "classes/art/audio-atlas.png",
    "classes/art/tools-atlas.png",
    "classes/art/settings-atlas.png",
    "classes/art/extra-atlas.png",
    "classes/art/cover-peek.png",
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def verify_transport_atlas(archive, asset):
    # 切片边界与宿主绘制时的整数除法一致，兼容奇数高度的图集。
    with archive.open(asset) as stream, Image.open(stream) as atlas:
        width, height = atlas.size
        require(width >= 512 and abs(width - height * 2) <= 2 and atlas.mode == "RGBA",
                f"Expected a transparent 4-by-2 atlas: {asset}")
        alpha = atlas.convert("RGBA").getchannel("A")
        for row in range(2):
            for col in range(4):
                cell = alpha.crop((
                    col * width // 4,
                    row * height // 2,
                    (col + 1) * width // 4,
                    (row + 1) * height // 2,
                ))
                low, high = cell.getextrema()
                require(
                    low == 0 and high > 0,
                    f"Missing transparent background or icon in cell ({col}, {row})",
                )


def verify_cover_peek(archive, asset):
    with archive.open(asset) as stream, Image.open(stream) as image:
        require(image.mode == "RGBA", "Expected an RGBA cover illustration")
        require(image.width > image.height, "Expected landscape cover artwork")
        low, high = image.getchannel("A").getextrema()
        require(
            low == 0 and high > 0,
            "Cover artwork must contain both transparent and visible pixels",
        )


def verify(archive):
    names = set(archive.namelist())
    require(len(names) == len(archive.infolist()), "Duplicate archive entries")
    require(archive.testzip() is None, "Corrupt package")
    required = ASSETS | {
        "LICENSE",
        "META-INF/MANIFEST.MF",
        "classes/META-INF/MANIFEST.MF",
        "classes/META-INF/licenses/navidrome-MIT.txt",
        "classes/META-INF/licenses/salt-blue-LICENSE.txt",
        "classes/preference_config.json",
        PREFIX + "XiaolingPlugin.class",
        PREFIX + "host/NativePaletteBinding.class",
        PREFIX + "host/NativePaletteHooks.class",
        PREFIX + "host/NativeThemeIntegration.class",
        PREFIX + "host/NativeTransport.class",
        PREFIX + "host/NativeCaption.class",
        PREFIX + "host/NativeUiIcons.class",
        PREFIX + "host/NativeIconCatalog.class",
        PREFIX + "host/NativeSkinDrawHooks.class",
        PREFIX + "host/NativeSkinTargets.class",
        PREFIX + "host/NativeSkinBridge.class",
        PREFIX + "host/NativeSkinNode.class",
        PREFIX + "host/HostReflection.class",
        PREFIX + "host/HookHealth.class",
        PREFIX + "host/CompatibilityPanel.class",
        PREFIX + "host/ClassFile.class",
    }
    require(not required - names, f"Missing entries: {sorted(required - names)}")
    for name in names:
        parts = name.rstrip("/").split("/")
        require(
            not {"", ".", ".."}.intersection(parts)
            and "\\" not in name
            and ":" not in name,
            f"Unsafe archive path: {name}",
        )
        if name.endswith("/"):
            continue
        if name.endswith(".class"):
            require(name.startswith(PREFIX), f"Bundled external class: {name}")
            require(
                not any(
                    word in name
                    for word in ("Check", "Test", "Probe", "Preview", "Fixture")
                ),
                f"Non-production class: {name}",
            )
            continue
        allowed = (
            name in required
            or name == "THIRD_PARTY.md"
            or (
                name.startswith("classes/META-INF/") and name.endswith(".kotlin_module")
            )
        )
        require(allowed, f"Unexpected package resource: {name}")

    manifest = archive.read("META-INF/MANIFEST.MF")
    require(
        manifest == archive.read("classes/META-INF/MANIFEST.MF"), "Manifest mismatch"
    )
    # 清单按字节折行，必须先拼接再解码，以免折行落在中文字符内部。
    unfolded = manifest.replace(b"\r\n ", b"").replace(b"\n ", b"").decode("utf-8")
    fields = [row.split(": ", 1) for row in unfolded.splitlines() if row]
    data = dict(fields)
    require(len(fields) == len(data), "Duplicate manifest keys")
    for key, value in {
        "Plugin-Id": PLUGIN,
        "Plugin-Class": ENTRY,
        "Plugin-Version": VERSION,
        "Plugin-Name": "小零 · 零点调频",
        "Plugin-Has-Config": "true",
        "Plugin-Permissions": "class-transform",
    }.items():
        require(data.get(key) == value, f"Invalid manifest field: {key}")
    config = json.loads(archive.read("classes/preference_config.json"))
    callbacks = {
        item["on_click"]
        for group in config["configs"]
        for item in group["preferences"]
        if "on_click" in item
    }
    require(ENTRY + ".showStatus" in callbacks, "Missing status button")
    require(ENTRY + ".switchArtwork" in callbacks, "Missing artwork button")
    require(
        all(call.startswith(ENTRY + ".") for call in callbacks), "Unexpected callback"
    )
    for asset in sorted(ASSETS):
        with archive.open(asset) as stream:
            header = stream.read(24)
        require(
            header[:8] == b"\x89PNG\r\n\x1a\n" and header[12:16] == b"IHDR",
            f"Invalid PNG: {asset}",
        )
        width, height = struct.unpack(">II", header[16:24])
        require(width > 0 and height > 0, f"Invalid image size: {asset}")
        if asset.endswith("-atlas.png"):
            verify_transport_atlas(archive, asset)
        elif asset.endswith("cover-peek.png"):
            verify_cover_peek(archive, asset)
        else:
            require(width * 2 == height * 3, "Expected landscape artwork with a 3:2 aspect ratio")
        print(f"Asset: {asset} ({width}x{height})")
    print(f"PASS: manifest, permissions and production assets ({len(names)} entries)")


def check_host(archive, host):
    # 只把发行包内容、测试入口和真实宿主加入类路径，排除 Gradle 的编译期依赖。
    app = host.resolve() / "app"
    runtime = app / "ffmpeg-x64.dll"
    require(runtime.is_file(), f"SPW archive not found: {runtime}")
    tests = ROOT / "build/classes/kotlin/test"
    require(tests.is_dir(), "Run gradlew.bat testClasses before host verification")
    java = Path(os.environ["JAVA_HOME"]) / "bin/java.exe"
    with TemporaryDirectory(dir=ROOT / "build", prefix="host-check-") as work:
        for name in archive.namelist():
            if name.startswith("classes/"):
                archive.extract(name, work)
        cp = os.pathsep.join(map(str, [Path(work) / "classes", tests, runtime]))
        subprocess.run(
            [
                java,
                "-ea",
                "--enable-native-access=ALL-UNNAMED",
                "-Djava.awt.headless=true",
                "-Dskiko.renderApi=SOFTWARE",
                f"-Dskiko.library.path={app}",
                "-cp",
                cp,
                PLUGIN + ".host.NativeHostCheck",
            ],
            check=True,
        )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("package", nargs="?", type=Path, default=PACKAGE)
    parser.add_argument("--host", type=Path, action="append", help="SPW installation to test (repeatable)")
    args = parser.parse_args()
    with zipfile.ZipFile(args.package) as archive:
        verify(archive)
        if args.host:
            for host in args.host:
                print("Testing runtime:", host.name, flush=True)
                check_host(archive, host)
        else:
            print("Host checks skipped.")
    print(f"Package: {args.package.resolve()} ({args.package.stat().st_size:,} bytes)")
    print("SHA-256:", hashlib.sha256(args.package.read_bytes()).hexdigest())


if __name__ == "__main__":
    main()
