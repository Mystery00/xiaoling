# 小零 · 月光信号 · 薄荷回眸

默认构建 v4《薄荷回眸》。小零遇到链接会眨眼，遇到不可用操作会嘟嘴摇头。忙碌时，她托腮望向左上角的月牙和三颗跳点。后台运行时保留箭尖和右上角的迷你加载符。

## 试用和安装

用支持 DecompressionStream 的 Chrome、Edge 或 Safari 打开[离线画册](dist/v4/试用小零.html)。移入画布即可试用，点击查看落点。左右方向键切换指针，空格暂停或继续，拖动进度条逐帧审看。

[全套图鉴](dist/v4/全套图鉴.png) · [60 帧动态预览](dist/v4/月光信号.webp) · [表情小样](dist/v4/表情小样.gif)

| 平台 | 成品 | 选择方法 |
| --- | --- | --- |
| Windows | [17 款 ANI](dist/v4/Xiaoling-Moonbeam-v4-Windows.zip) | 解压后双击 Install.cmd 应用 64 像素方案，另有 32、48、96 像素。用 Restore.cmd 恢复。详见 [Windows 说明](Windows.md)。 |
| macOS | [21 款 Mousecape 指针](dist/v4/Xiaoling-Moonbeam-v4-macOS.zip) | 高帧率检测通过时选 60 或 30 帧版，其他情况选兼容版。若指针发红但截图正常，优先试用 60 帧或兼容版的 P3Fix。详见 [macOS 说明](macOS.md)。 |

两平台共用 13 款，合计 25 款。母版动画每轮 2 秒、120 帧。Windows 安装包均匀采样为每轮 30 帧（15 帧/秒、2 秒循环），避免高帧数 `.ani` 在 Windows 11 上回退为 1-bit 掩码光标产生深色斑驳边缘；macOS 完整版为 60/30 帧，兼容版每轮 24 帧（忙碌和后台运行每秒 24 帧，其他指针每秒 16 帧）。实际播放速度受系统、显示器和应用影响。GIF 小样每秒 25 帧。

## 构建与复核

使用 Python 3.13、Pillow、resvg-py 和中文字体。Windows 默认使用微软雅黑，macOS 使用苹方。以下命令在本目录执行。

```powershell
py -3.13 -m pip install -r requirements.txt
py -3.13 make.py
py -3.13 win.py dist/v4/Windows
py -3.13 mac.py dist/v4/macOS
py -3.13 -m unittest discover -s . -p "test_*.py" -v
py -3.13 review.py
py -3.13 make.py --variant v3 check
```

| 选项 | 原画 | 输出 | 源码包 |
| --- | --- | --- | --- |
| v4 或 mint（默认） | [薄荷回眸 · 五张](assets-mint/美术记录.md) | `dist/v4/` | [v4 源码](dist/v4/Xiaoling-Moonbeam-v4-Source.zip) |
| v3 或 sunset | [夕阳回眸 · 四张](assets/美术记录.md) | `dist/v3/` | [v3 源码](dist/v3/Xiaoling-Moonbeam-v3-Source.zip) |

运行 `py -3.13 make.py --variant v3` 可完整生成历史版，保留原有围绕头像的星轨动画与三种标准 macOS 主题。两版可指定一个或多个目标，如 `py -3.13 make.py check preview gallery`。省略目标时依次执行 check、Windows、macOS、preview、gallery、source。源码包均包含两组素材和测试。帧缓存按变体、素材和渲染源码区分，可删除 `.tmp/render/` 重新渲染。

| 文件 | 职责 |
| --- | --- |
| variants.py、make.py | 选择变体、缓存、校验 120 帧互异、首尾闭合、透明边界与热点，输出安装包和源码包。 |
| art.py、cursors.py | 通过原画分层控制五官、发饰和姿态，组合矢量符号与热点。托腮姿态独立使用 wait.png。 |
| win.py、windows/ | 生成四档 ANI，核对 RIFF、各帧及热点。Windows 还通过 Win32 离屏加载绘制，不切换当前系统指针。 |
| mac.py | 写入带标准 sRGB ICC 的 48 与 96 像素 PNG 图集，验证标识、别名、热点与时长。v4 另含两种 Display P3 预补偿版。尚未在 Mac 上实测。 |
| gallery.py、showcase.py | 生成内嵌全部纹理的离线画册、全套图鉴与动画预览。 |
| test_cursors.py、review.py | 在临时目录实际导出并复核五个主题。审稿脚本读取 v4 成品，在 `.tmp/` 生成 `v4_review_wait.png` 和 `v4_p3_compare.png`。 |
