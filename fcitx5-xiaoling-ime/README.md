# 小零输入法（fcitx5-xiaoling-ime）

基于 `fcitx5-android` 二次开发的个人自用 Android 小鹤双拼输入法：1:1 对标 Gboard 手感与 26 键长按副字符，内置小鹤双拼与按需联网下载的 173 万条中文维基百科词库，融入「原点·零（小零）」《收工以后》晴空微语 / 星湾夜语双套视觉主题与 4 态微表情陪伴。

- **独立代码仓库（公开）**：[Mystery00/xiaoling-ime](https://github.com/Mystery00/xiaoling-ime)（默认分支 `xiaoling-main`，包名 `app.mystery0.xiaoling`，调试版 `app.mystery0.xiaoling.debug`）
- **在线下载安装包**：前往 [GitHub Releases](https://github.com/Mystery00/xiaoling-ime/releases) 直接下载签名 `arm64-v8a` Release APK 及 `.sha256` 校验文件。

## 文档与资产索引

| 路径 | 说明 |
| --- | --- |
| [DESIGN.md](DESIGN.md) | 需求与视觉交互设计文档（Gboard 布局、色值体系、微表情触发、动态热区、单手模式） |
| [PHASE1.md](PHASE1.md) | 上游基线编译验证与真实源码模块索引 |
| [ARCH.md](ARCH.md) | M1~M4 详细技术架构定稿与单元测试审查红线 |
| [tools/build_assets.py](tools/build_assets.py) | 键盘底图、4 张微表情头像、Adaptive Icon 与离线模拟预览图生成脚本 |
| `assets/` | 生成的 1440×900 亮/暗键盘底图、144×144 透明微表情、应用图标前景/背景 |
| `preview/` | 模拟 Gboard 半透明键帽的亮/暗视觉预检图（[亮色预览](preview/preview_light.png) · [暗色预览](preview/preview_dark.png)） |

## 独立代码仓库与构建

为保证 C++ / NDK 编译速度与符号链接兼容性，本地开发仓库位于 WSL2 Ubuntu 原生文件系统 `~/projects/xiaoling-ime`（上游基线 `cfafcc4d`）。

### 本地构建与单元测试（WSL2 Ubuntu）

```bash
cd ~/projects/xiaoling-ime
export JAVA_HOME=/usr/lib/jvm/java-17-openjdk-amd64
export PATH="$JAVA_HOME/bin:$PATH"

# 1. 运行全量单元测试（256 条纯逻辑、序列化、更新校验、语言与符号对齐单测）
./gradlew :app:testDebugUnitTest --console=plain

# 2. 构建 arm64-v8a Debug APK（app.mystery0.xiaoling.debug）
./gradlew -PbuildABI=arm64-v8a :app:assembleDebug --console=plain
```

### GitHub Actions 自动构建与发版

仓库已配置 `.github/workflows/build-release.yml`：
- 推送至 `xiaoling-main` 或提交 PR：自动运行 256/256 单元测试并构建 `arm64-v8a` APK 上传 Artifact；
- 推送 `v*` 标签或在 Actions 页面手动触发并勾选「发布签名 Release」：强制要求 `SIGN_KEY_BASE64` / `SIGN_KEY_ALIAS` / `SIGN_KEY_PWD` 签名 Secrets，通过 `apksigner`、非 debuggable 与 `sha256sum` 校验后自动发布 GitHub Release。

## 主要功能与验收清单

1. **开箱体验、应用内更新与按需词库**：启用并切换至「小零输入法」，默认简体中文界面与开箱小鹤双拼打字；在「设置 → 拼音词库」按需一键下载中文维基百科词库（v0.3.1，~34 MB，内置 SHA-256 强校验）；在主界面右上角菜单或「关于 → 版本」中支持应用内检测更新、SHA-256 校验下载并直接拉起系统安装器。
2. **Gboard 手感与 1:1 符号对齐**：顶栏 46dp、按键边距与圆角按原生 Gboard 校准；英文与中文态的 QWERTY 副字符/长按、`?123` / `=\<` 双页符号键盘均与原生 Gboard 逐格严格一致，默认禁用全角英数（永不出全角字母/数字），长按翻页键仍可进入扩展特殊符号库。
3. **视觉主题、微表情与头像菜单**：晴空微语 / 星湾夜语亮暗主题自动跟随系统，右下角小零底图无切头无镜像；顶栏左上角常驻小零 4 态微表情头像，单击直接开合状态面板（替代传统三个点，带 80% 柔雾遮罩保底图可读性），长按直达主设置页。
4. **单手模式与动态热区**：点击顶栏单手图标切换左右贴边与侧栏换边/恢复全宽；内置基于 `libime` 417 组合法双码的小鹤双拼动态热区防误触（可在设置中随时开关）。
