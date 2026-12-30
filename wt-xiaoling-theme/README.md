# 小零 · 微软终端定制主题（Windows Terminal）

为 Windows Terminal（1.18+ / 实测环境 1.25）定制的「原点·零（小零）」完整主题套件，包含亮/暗双套 16 色 ANSI 编程配色、窗口标签栏主题、专绘右下角透明底小零立绘与一键安装/无损还原脚本。

## 特点

- **自动跟随系统明暗**：`theme` 与 `profiles.defaults.colorScheme` 均采用 `{ light, dark }` 对象配置，系统切换浅/深色时终端窗口、标签栏与 16 色配色自动同步切换。
- **右下角透明底小零立绘（默认推荐）**：采用 `bottomRight` + `none`（原尺寸不拉伸）定位，直接透出下方亮/暗终端底色，**一套透明图天然同时适配浅色与深色模式**；无论拉伸窗口还是 `Alt+Shift+D` 分屏，小零始终稳稳贴在右下角，不变形、不切脸、不遮挡左侧代码和命令行输出。
- **高对比度 16 色 ANSI 方案**：专门针对 `git diff`、PowerShell、WSL 与代码输出调校，前景对比度超过 `10:1`，常用语义色均通过 WCAG AA `4.5:1+` 自动校验。
- **安全备份与一键还原**：首次安装自动将原有 `settings.json` 完整备份至 `%LOCALAPPDATA%\ZeroTerminal\Xiaoling\backup-settings.json`，保留你原有的快捷键、字体（如 `Maple Mono NF CN`）和全部 Profile，随时可一键还原。

## 快速安装

### 1. 构建素材与预览页

```powershell
py -3 -m pip install -r requirements.txt
py -3 -B tools/build.py
py -3 -B tools/build.py --check
```

构建完成后可先用浏览器打开 `dist/预览与说明.html` 预览亮/暗双套、右下角小零 vs 全屏场景、不透明度与分屏效果。

### 2. 一键应用到 Windows Terminal

- **跟随系统明暗 + 右下角透明小零（推荐）**：双击 `windows/Install-Auto.cmd`
- **固定暗色 + 右下角透明小零**：双击 `windows/Install-Dark.cmd`
- **固定亮色 + 右下角透明小零**：双击 `windows/Install-Light.cmd`
- **还原安装前的原始配置**：双击 `windows/Restore.cmd`

### 进阶切换示例（PowerShell）

```powershell
# 调整右下角小零尺寸（sm=300px / md=400px / lg=520px）与不透明度
.\windows\XiaolingTerminal.ps1 -Mode auto -Style sticker -StickerSize lg -Opacity 0.48

# 切换为全屏淡化场景插画（暗色暮色星湾 / 亮色晴空海廊）
.\windows\XiaolingTerminal.ps1 -Mode dark -Style scene -Opacity 0.24
.\windows\XiaolingTerminal.ps1 -Mode light -Style scene -Opacity 0.22

# 仅保留小零窗口主题与 16 色 ANSI 配色（无背景图）
.\windows\XiaolingTerminal.ps1 -Mode auto -Style clean

# 演练检查（不改动本机 settings.json）
.\windows\XiaolingTerminal.ps1 -Mode auto -Style sticker -DryRun
```

## 美术来源

- 右下角透明底半身立绘 `art/终端小零-右下角立绘.png` 参考《收工以后》官方原图专绘，参考顺序与完整提示词见 [创作记录](art/创作记录.md)。
- 全屏场景模式复用仓库内已归档的 [亮色桌面壁纸](../assets/wallpapers/light/电脑壁纸-晴空海廊.png) 与 [暗色桌面壁纸](../assets/wallpapers/dark/电脑壁纸-暮色星湾.png)。
