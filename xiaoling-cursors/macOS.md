# 小零 · 月光信号 · 薄荷回眸｜macOS

## 选一个主题

**如果 Mac 屏幕上指针发红但截图正常，请优先试用带 `P3Fix` 后缀的防偏红版。** 高帧率检测通过时选 60 帧版，否则选兼容版。可以同时导入同帧率的两个版本，来回切换，观察同一背景上的肤色和薄荷绿。

| 主题文件 | 动画 | 适用情况 |
| --- | --- | --- |
| `Xiaoling-Moonbeam-v4-60fps.cape` | 60 帧/秒，每 2 秒循环一次 | 高帧率检测通过时首选 |
| `Xiaoling-Moonbeam-v4.cape` | 30 帧/秒，每 2 秒循环一次 | 减少内存占用，保持表情节奏 |
| `Xiaoling-Moonbeam-v4-Compat.cape` | 每轮 24 帧，常用指针 16 帧/秒，后台工作和忙碌 24 帧/秒 | 高帧率检测未通过，或使用原版 Mousecape 1813 |
| `Xiaoling-Moonbeam-v4-60fps-P3Fix.cape` | 60 帧/秒 | 广色域屏幕上指针偏红且支持高帧率 |
| `Xiaoling-Moonbeam-v4-Compat-P3Fix.cape` | 每轮 24 帧 | 广色域屏幕上指针偏红，使用兼容模式 |

各版都包含 21 款动画，覆盖 44 个系统光标标识。每个光标宽高均为 48 点，内含 48 和 96 像素两组透明图像。调整窗口大小时，同轴的单向和双向光标共用一款动画。相机、计数等特殊光标沿用系统样式。

所有 PNG 图集都内嵌标准 sRGB ICC。P3Fix 按 [W3C 的色彩空间定义](https://www.w3.org/TR/css-color-4/#predefined)将 sRGB 线性化后转换到 Display P3 原色，重新编码数值，保留透明度及 sRGB 标签。若系统光标层直接按 P3 原色显示这些数值，实际指针应更接近原画。预览窗口或截图里可能略显清淡。若实际指针也变淡，或使用色彩管理正常的显示器，请切回标准版。仅凭截图差异无法确定偏红原因。

对比前可在「系统设置 → 显示器」暂时关掉原彩显示、夜览，记录原设置，测试完恢复。在「辅助功能 → 显示 → 指针」检查填充和轮廓颜色是否使用默认值，同时检查颜色滤镜。多显示器请逐屏对比。

## 导入和恢复

1. macOS 14 及以上可从 [Mousecape-swiftUI 1.3.1 发布页](https://github.com/sdmj76/Mousecape-swiftUI/releases/tag/Swift_v1.3.1)下载 `Mousecape_swiftUI_v1.3.1.zip`。解压后把 Mousecape 拖进「应用程序」并打开。主题包不含这个第三方应用，无需另装 Python 等运行时。
2. 在 Mousecape 的「设置 → 高级 → 高帧率光标支持」查看检测结果。将选好的 `.cape` 文件拖到主页，选中主题，点击右上角的对勾应用。
3. 想在下次登录时继续使用，可在「设置 → 通用」打开「开机自动应用」。同一页的「光标缩放」可调整指针大小。
4. 要恢复默认指针，选择「文件 → 恢复系统默认光标」。若曾打开自动应用，也可一并关闭。

已经使用[原版 Mousecape 1813](https://github.com/alexzielenski/Mousecape/releases/tag/1813) 时，请只双击导入兼容版，选中后用 **Capes → Apply Cape** 应用，用 **Capes → Restore Defaults** 恢复。原版[每款最多接受 24 帧](https://github.com/alexzielenski/Mousecape/blob/1813/Mousecape/mousecloak/apply.m#L14-L19)。

## 动画播放

普通 60 Hz 显示器即可。能否播放完整动画还取决于系统和 Mousecape 的检测结果。按[项目中文说明](https://github.com/sdmj76/Mousecape-swiftUI/blob/Swift_v1.3.1/docs/README_zh.md)，完整播放超过 24 帧的动画适用于通过检测的 Apple 芯片 Mac，系统需为 macOS 15 或更新版本。Intel 机型的完整播放能力仍待验证。

如果检测未通过，SwiftUI 版会在应用时[临时抽取 24 帧](https://github.com/sdmj76/Mousecape-swiftUI/blob/Swift_v1.3.1/docs/full-frame-animations.md)，保留 2 秒周期，实际约 12 帧/秒。此时可直接改用兼容版。个别应用会在窗口内自行绘制光标。

已在 Windows 上检查主题结构、图集尺寸、热点、帧数与时长，并解码两种分辨率的全部动画。尚未在 Mac 上实测应用效果。
