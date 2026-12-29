# 小零 · 见信

[三端完整包](dist/小零·见信.zip)　[Android 包](dist/小零·见信-Android.zip)　[iOS 包](dist/小零·见信-iOS.zip)　[离线预览](release/预览与安装.html)　[安装说明](release/使用说明.txt)

![日间桌面与夜间手机的虚构对话预览](release/日夜对照.jpg)

**晴空来信**里，小零把信折成一架纸飞机，趁海风正好放飞。到了**月下回信**，夜班车驶上跨海桥，另一架纸飞机飞到了车窗旁。

角色依据 Space「原点·零（小零）」首页《收工以后》的全身图与《小零的夕阳回眸》。内置图像生成工具分别绘制四幅插画，保留银灰挑染、薄荷色镂空「0」发夹、金月牙耳坠、耳机和信封包。原始 PNG 和[提示词](art/创作记录.md)存放在 `art/`。离线示意页的头像取自《薄荷回眸》。示意页中的会话、账号、消息和时间均为虚构。

## 三端文件

| 客户端 | 晴空来信 | 月下回信 | 插画 |
|---|---|---|---|
| Telegram Desktop | [浅色](release/Desktop/小零·晴空来信.tdesktop-theme) | [深色](release/Desktop/小零·月下回信.tdesktop-theme) | 内嵌横屏 1536 × 1024 |
| Android | [浅色](release/Android/小零·晴空来信.attheme) | [深色](release/Android/小零·月下回信.attheme) | 内嵌竖屏 853 × 1844 |
| iOS | [浅色](release/iOS/小零·晴空来信.tgios-theme) | [深色](release/iOS/小零·月下回信.tgios-theme) | 默认渐变，从照片选用[晴空](release/壁纸/晴空来信-竖屏.jpg)或[月下](release/壁纸/月下回信-竖屏.jpg) |

手机包随附两张竖屏 JPG。横置平板和较宽窗口也可以从完整包中选择横屏 JPG。离线预览依赖同目录的「壁纸」子文件夹，请先完整解压。

## 验证记录

- Windows 上的 Telegram Desktop 7.5.4 接受了两款主题。从「设置 → 外观 → 对话壁纸 → 文件选择」导入，夜间版试用后回退，日间版点「确定」保留。以外观面板色值与壁纸缩略图核验日间版。这里只保留模拟图。
- 桌面主题各 587 个颜色键，检查 84 项文字与背景对比度。两套共享色板的常用文字组合最低分别为 4.90∶1、5.47∶1。壁纸的实际显示区域取决于聊天窗口比例，消息气泡可以遮住人物。
- Android 每套 742 个键。用 Telegram 的 Java 解析方法配合安卓类的本地替代实现回读，验证配色与壁纸偏移后，在 JVM 解码 JPEG。iOS 每套 440 个叶子字段，与 Swift 原生字段表比对，另做缩进和颜色检查。两个移动平台均未用真机试装。
- 预览通过 320 至 1480 像素共 8 种宽度的离线浏览器测试，检查对话密度切换、边界和 10 个文件链接。界面为示意，客户端各自决定字体、图标和布局。
- 压缩包按清单创建，排除私有路径、临时文件和参考源码，逐个条目回读核对。本项目没有发布 Telegram 云主题。将主题发往自己的收藏夹会使用 Telegram 云存储。

## 重建

在 Windows 的项目根目录执行以下命令。主题打包使用 Python 3.10 以上和 Pillow。只有更新插画时才需要重新转换 JPG。重新生成展示图还需要 Chrome 及可由 Node.js 加载的 `@playwright/test`。

```powershell
python -m pip install -r requirements.txt
./tools/export.ps1
python -B tools/build.py
python -B tools/build.py --check
$ios = (Get-ChildItem -Path release/iOS/*.tgios-theme).FullName
python -B tools/check_ios.py @ios
$env:NODE_PATH = (npm root -g)
node tools/test_preview.cjs
python -B tools/package_release.py
```

`tools/palettes.py` 保存共享色板。三端模块各自映射原生键名。仅改配色时可复用插画，执行构建、预览测试和打包三步。预览图不可替代客户端实测。

## 格式依据

- [Telegram 官方主题说明](https://core.telegram.org/themes)。
- [桌面本地导入入口](https://github.com/telegramdesktop/tdesktop/blob/dev/Telegram/SourceFiles/settings/sections/settings_chat.cpp#L671-L695)、[打包规则](https://github.com/telegramdesktop/tdesktop/blob/dev/Telegram/SourceFiles/window/themes/window_theme.cpp)和[颜色表](https://github.com/desktop-app/lib_ui/blob/606f5420a4c305547ad892b9377e0420fc7482c4/ui/colors.palette)。
- [Android 文件读取](https://github.com/TelegramMessenger/Telegram-Android/blob/4a0740dc2a41e53bbb563eee9dafdcf3999bb8d7/TMessagesProj/src/main/java/org/telegram/ui/ActionBar/Theme.java#L7303-L7377)与[颜色键映射](https://github.com/TelegramMessenger/Telegram-Android/blob/4a0740dc2a41e53bbb563eee9dafdcf3999bb8d7/TMessagesProj/src/main/java/org/telegram/ui/ActionBar/ThemeColors.java)。
- [iOS 壁纸解码与字段定义](https://github.com/TelegramMessenger/Telegram-iOS/blob/master/submodules/TelegramPresentationData/Sources/PresentationThemeCodable.swift#L59-L184)、[缩进与解析](https://github.com/TelegramMessenger/Telegram-iOS/blob/master/submodules/TelegramPresentationData/Sources/PresentationThemeCoder.swift)和[应用主题时的账号同步](https://github.com/TelegramMessenger/Telegram-iOS/blob/master/submodules/SettingsUI/Sources/Themes/ThemePreviewController.swift#L294-L383)。
