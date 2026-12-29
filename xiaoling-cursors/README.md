# 小零 · 月光信号 · 夕阳回眸

这一版以[《小零的夕阳回眸》独立头像](https://chatgpt.com/space/page_6b3005640bf88191b08229858cd05865)为底稿，保留原设的半眯蓝灰眼、侧脸和逆光下的发丝。小零平时浅笑，遇到链接会冲你眨眼，遇到不可用的操作会嘟嘴摇头。发夹和金色月牙耳坠依次闪光。[美术记录](assets/美术记录.md)中列出了四张表情素材和制作提示词。

## 先试后装

用新版 Chrome、Edge 或 Safari 打开 [试用小零](dist/v3/试用小零.html)。页面可以离线运行，需浏览器支持 DecompressionStream。将鼠标移入画布即可试用，点击可检查落点。左右方向键切换款式，空格暂停或继续，还可以拖动进度条看每一帧。

[全套图鉴](dist/v3/全套图鉴.png) · [60 帧动态小样](dist/v3/月光信号.webp) · [GIF 小样](dist/v3/表情小样.gif)

| 平台 | 安装包 | 选择方法 |
| --- | --- | --- |
| Windows | [17 款 ANI](dist/v3/Xiaoling-Moonbeam-v3-Windows.zip) | 解压后双击 `Install.cmd` 使用 64 像素方案。可改选 32、48 或 96 像素，双击 `Restore.cmd` 恢复安装前的设置。详见 [Windows 使用说明](Windows.md)。 |
| macOS | [21 款 Mousecape 指针](dist/v3/Xiaoling-Moonbeam-v3-macOS.zip) | 用 Mousecape 导入一份 `.cape`。通过高帧率检测时首选 60 帧版，也可以选 30 帧版。其余情况选 Compat 兼容版。详见 [macOS 使用说明](macOS.md)。 |

两种系统共用 13 款，总计 25 种。完整版每个循环 2 秒，含 120 张独立画面。鼠标的实际刷新速度受系统、显示器和应用影响。macOS 兼容版每轮 24 帧，忙碌和后台运行每秒 24 帧，其余每秒 16 帧。GIF 小样为每秒 25 帧。

## 重新制作

源码包附带四张透明图稿。各层表情与发饰的光点分别控制，点击热点独立于头像动画。以下命令在源码根目录执行。构建使用 Python 3.13、Pillow、resvg-py 和系统中文字体。Windows 使用微软雅黑，macOS 使用苹方。

```powershell
python -m pip install -r requirements.txt
python make.py
```

| 文件 | 作用 |
| --- | --- |
| `art.py` | 加载透明原画，按键帧控制表情、头部动作和光点。 |
| `cursors.py` | 定义 25 个动作的图案、布局及固定的点击坐标。 |
| `win.py` 和 `windows/` | 写入四档分辨率的 ANI，提供安装与恢复脚本。在 Windows 上离屏读取、绘制每帧，不切换当前方案。 |
| `mac.py` | 导出 48 点主题，每帧含 48 和 96 像素两种表示。重新读取图集、角色、热点和时长。 |
| `gallery.py` 和 `showcase.py` | 生成离线试用页、全套图鉴和动态小样。 |
| `make.py` | 渲染、检查并打包，在 `dist/v3/` 下输出成品。构建完成后可删除 `.tmp/render/` 中的帧缓存。 |

可运行 `python make.py check` 验证所有款式的 120 帧互异、循环接缝、透明边界与点击位置。也可运行 `python win.py dist/v3/Windows` 或 `python mac.py dist/v3/macOS` 单独复核成品。Windows 已在本机通过 Win32 离屏加载测试，安装与恢复逻辑使用模拟注册表测试。macOS 已做格式和图像校验，尚未在 Mac 上实测。


