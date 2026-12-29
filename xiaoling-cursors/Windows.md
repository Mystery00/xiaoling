# 小零 · 月光信号　Windows 动态指针

**将压缩包完整解压，再双击 Install.cmd**。它会为当前用户应用 64 像素方案。无需管理员权限，无需常驻程序。

| 操作 | 双击文件 |
| --- | --- |
| 标准大小，适合密集文字 | Install-32.cmd |
| 中等大小 | Install-48.cmd |
| 默认大小，表情更清楚 | Install.cmd |
| 特大 | Install-96.cmd |
| 恢复安装前的指针和大小 | Restore.cmd |

17 个系统位置都使用动态 ANI，按 60 帧/秒制作，两秒循环。每一帧含 32、48、64、96 四档图片。表中的数字是基础尺寸，实际大小还受显示缩放影响。屏幕刷新率、节电设置和应用本身都会影响动画表现。有些应用会使用自己的指针。

安装脚本会核对文件，备份当前方案、各指针路径和基础尺寸，在当前用户目录下保存副本，再刷新系统指针。切换本套指针的尺寸会保留最初的备份。请保留原方案的文件，恢复时需要它们。请勿在启用期间删除 %LOCALAPPDATA%\ZeroCursors\Xiaoling-Moonbeam。恢复以后，若无需再次使用，可手动删除此子目录。

若不便执行脚本，可按 Win + R 输入 main.cpl，在“指针”选项卡依次浏览 Cursors 目录中的文件，另存为新方案。手动配置时大小沿用系统设置，还原也需在同一选项卡选择原方案。

| 系统位置 | 文件 | 系统位置 | 文件 |
| --- | --- | --- | --- |
| 正常选择 | Arrow.ani | 帮助选择 | Help.ani |
| 后台运行 | AppStarting.ani | 忙 | Wait.ani |
| 精确选择 | Crosshair.ani | 文本选择 | IBeam.ani |
| 手写 | NWPen.ani | 不可用 | No.ani |
| 垂直调整 | SizeNS.ani | 水平调整 | SizeWE.ani |
| 沿左上和右下调整 | SizeNWSE.ani | 沿右上和左下调整 | SizeNESW.ani |
| 移动 | SizeAll.ani | 候选 | UpArrow.ani |
| 链接选择 | Hand.ani | 位置选择 | Pin.ani |
| 人员选择 | Person.ani | | |
