# 小零输入法 Phase 1 构建基线与源码索引

核查日期为 2027-01-02。源码在 WSL2 Ubuntu 的 `/home/mystery0/projects/xiaoling-ime`（ext4）。本地分支 `xiaoling-main` 起点为 [upstream/master 的 cfafcc4d](https://github.com/fcitx5-android/fcitx5-android/tree/cfafcc4d1a83cbef80314044a73e268249432885)，完整版本为 `0.1.3-22-gcfafcc4d`。下文行号对应这个提交及它锁定的子模块版本。M1 至 M4 的建议均未实施。

## 验收结果

**单 ABI Debug 构建成功**，首次用时 5 分 42 秒，187 个任务全部执行。已完成 APK 静态校验，未安装到真机，未验证运行时输入体验。

| 项目 | 实测结果 |
| --- | --- |
| APK | `/home/mystery0/projects/xiaoling-ime/app/build/outputs/apk/debug/org.fcitx.fcitx5.android-0.1.3-22-gcfafcc4d-arm64-v8a-debug.apk` |
| Windows 访问目录 | `\\wsl.localhost\Ubuntu\home\mystery0\projects\xiaoling-ime\app\build\outputs\apk\debug` |
| 大小 | 70,388,666 字节，约 67.13 MiB |
| 本次产物 SHA-256 | `4120f8c2b27eddb912e755c31fda05089697a54138f54e9921312b4efd5bcec2` |
| 清单与 ABI | `aapt2 dump badging` 确认 `org.fcitx.fcitx5.android.debug`、versionCode 112、可调试及 IME 组件。仅有 `arm64-v8a`，共 24 个原生库 |
| 签名与完整性 | `apksigner verify --verbose --print-certs` 通过 Android Debug v1、v2 签名验证。`zipalign -c -P 16 -v 4` 和 `unzip -tq` 均通过 |
| 资源 | 已从 APK 核实 `libpinyin.so`、`shuangpin.conf`、`sc.dict`、`extb.dict`、`zh_CN.lm`、`zh_CN.lm.predict`。简中默认列表首项为 `pinyin`，未加小零专用词库 |
| Git | 主仓与 22 个递归子模块均干净，锁定提交一致。仅手动写入受忽略的 `local.properties`，构建输出由上游规则忽略。未改功能或测试，未提交或推送 |

构建出现上游 KenLM 原生警告及 Gradle 10 弃用提示，不影响本次 Gradle 9.9.3 构建。克隆时浅克隆的 `prebuilt` 缺少主仓锁定版本，已通过官方 HTTPS 地址补取对应提交，随后完成递归检出，包括 `anthy-unicode`。未修改依赖版本或放宽 Git 传输限制。

## 构建环境

| 项目 | 已核对的配置 |
| --- | --- |
| 宿主 | Ubuntu 24.04，普通用户 `mystery0`。系统依赖包括 `build-essential`、`cmake`、`ninja-build`、`pkg-config`、`extra-cmake-modules`、`gettext`、Git、Python 3、curl、unzip |
| Java | 按 `.github/workflows/pull_request.yml` 选用 OpenJDK 17，保留系统 JDK 21。Java/Kotlin 编译目标为 11 |
| Gradle | `gradle/wrapper/gradle-wrapper.properties` 指定 9.9.3，`gradle/libs.versions.toml` 指定 AGP 9.5.3、Kotlin 2.4.21 |
| Android | `local.properties` 仅有 `sdk.dir=/home/mystery0/Android/Sdk`。官方命令行工具 24.0、platform-tools 37.0.3、Android 36、Build Tools 36.1.0、NDK 28.0.13004108、SDK CMake 3.31.6 |
| 原生依赖 | `lib/fcitx5/src/main/cpp/prebuilt/` 由子模块提供，固定在 `3617fbf6`。提供 Boost、libuv 等依赖及词库和模型。Fcitx、libime、中文插件及 JNI 仍需本地编译 |

在 Ubuntu 中执行以下命令即可复现单 ABI 构建。`B/Utils.kt` 的 `epn()` 优先读取环境变量，若在其他终端复现，请留意已有的 `BUILD_ABI` 设置。

```bash
cd ~/projects/xiaoling-ime
export JAVA_HOME=/usr/lib/jvm/java-17-openjdk-amd64
export PATH="$JAVA_HOME/bin:$PATH"
./gradlew -PbuildABI=arm64-v8a :app:assembleDebug --console=plain
```

### 路径约定

下文用以下前缀表示相对仓库根目录的实际路径。未使用前缀的文件均从仓库根目录开始。

| 前缀 | 路径 |
| --- | --- |
| `B/` | `build-logic/convention/src/main/kotlin/` |
| `K/` | `app/src/main/java/org/fcitx/fcitx5/android/` |
| `F/` | `lib/fcitx5/src/main/cpp/fcitx5/` |
| `P/` | `lib/fcitx5-chinese-addons/src/main/cpp/fcitx5-chinese-addons/im/pinyin/` |
| `L/` | `lib/libime/src/main/cpp/libime/src/libime/` |

## M1　包名、构建与签名

| 位置 | 职责 |
| --- | --- |
| `app/build.gradle.kts` | `android.namespace` 和 `defaultConfig.applicationId` 都为 `org.fcitx.fcitx5.android`。两种构建类型通过 `resValue` 分别选择 `app_name`、`app_icon` 和 `app_icon_round`，资源在 `app/src/main/res/values*/`、`mipmap-*/`。内置 fcitx5、fcitx5-lua、libime、fcitx5-chinese-addons |
| `app/src/main/AndroidManifest.xml` | 插件发现、IPC 权限、Provider 等使用 `${applicationId}`。独立安装可先改应用 ID，保留 Kotlin 命名空间和 `app/src/main/cpp/native-lib.cpp` 的 JNI 名称 |
| `B/Versions.kt`、`B/AndroidBaseConventionPlugin.kt` | 版本声明与编译配置。minSdk 23，compileSdk 和 targetSdk 36。README 的 SDK 35、NDK 25 和 CMake 3.22.1 已落后 |
| `B/ProjectExtensions.kt`、`B/NativeBaseConventionPlugin.kt` | `buildAbiOverride` 读取 `BUILD_ABI` 或 `buildABI`，按逗号拆分，配置 `splits.abi`，关闭通用 APK。未指定时有四个 ABI。此处也注入 NDK、CMake、`PREBUILT_DIR` |
| `B/NativeAppConventionPlugin.kt`、`lib/fcitx5/build.gradle.kts` | 按输出 ABI 计算 versionCode，arm64 为 112。应用启用 Prefab，库模块按 CMake 目标导出 Fcitx 头文件与原生库 |
| `B/AndroidAppConventionPlugin.kt`、`B/ProjectExtensions.kt` | Debug 追加 `.debug` 并沿用 Android 默认调试签名。Release 启用压缩与资源收缩，`fromProjectEnv()` 从 `SIGN_KEY_FILE` 或 `SIGN_KEY_BASE64` 及 `SIGN_KEY_ALIAS`、`SIGN_KEY_PWD` 读取签名配置 |

## M1　首次启动、小鹤与词库

### 配置生效顺序

1. `K/FcitxApplication.kt` 初始化 `AppPrefs` 和 `ThemeManager`。引擎连接入口为 `K/daemon/FcitxDaemon.kt`。在 `K/core/Fcitx.kt:424` 的 `nativeStartup()` 中，先调用 `K/core/data/DataManager.kt:181` 的 `sync()`，对比描述文件并同步资源，再调用 JNI `startupFcitx()`。
2. `app/src/main/cpp/native-lib.cpp:530–578` 设置环境。以下用 `D` 表示 `DataManager.dataDir`（Android 7 起使用设备保护存储），用 `E` 表示传给 JNI 的 `getExternalFilesDir(null) ?: filesDir`。配置根为 `E/config`，用户数据根为 `E/data`，系统数据根为 `D/usr/share`。
3. `F/src/lib/fcitx/inputmethodmanager.cpp:87` 加载 `E/config/profile`。缺少可用分组时，`F/src/lib/fcitx/instance.cpp:383–434` 根据语言读取 `default/<语言>`，取第一个可用输入法加入键盘分组。`F/data/default/zh_CN` 顺序为 `pinyin`、`rime`。英文键盘 `keyboard-us` 由 `app/src/main/cpp/androidkeyboard/androidkeyboard.cpp` 注册。
4. `K/data/prefs/AppPrefs.kt` 的 `internal.firstRun` 初值为真。`K/core/Fcitx.kt:502–508` 在首次 `ReadyEvent` 先清除标志，再调用 `onFirstRun()`。当前该函数只记录日志，运行在引擎线程。应避免阻塞该线程，初始化失败也需能重试。
5. `P/shuangpin.conf.in` 的 `Addon=pinyin`，`P/pinyin.cpp:1348` 以输入法 ID `shuangpin` 启用双拼。`P/pinyin.h:88–104,164–167` 的 `ShuangpinProfile` 默认值为 `Ziranma`，**小鹤的实际配置是 `ShuangpinProfile=Xiaohe`**。`P/pinyin.cpp:1267–1282,1319` 读取 `E/config/conf/pinyin.conf` 并选择 libime 方案。产品名 Flypy 不应直接作为此字段的值。

**M1 建议**　区分持久化分组、双拼方案和当前输入上下文。只在全新安装时预置，保留已有用户配置。仅改中文默认列表无法覆盖其他语言环境。

- **分组**　`K/core/FcitxAPI.kt` 和 `K/core/Fcitx.kt` 提供 `setEnabledIme`。`app/src/main/cpp/native-lib.cpp:178` 会替换并保存当前分组。`F/src/lib/fcitx/inputmethodgroup.cpp:93–114` 在多项分组中会将缺失或指向首项的默认值转到第二项。可用 `[keyboard-us, shuangpin]` 作为初始顺序，重启后核验默认项。
- **方案**　通过 `getImConfig("shuangpin")`、`setImConfig` 读写，参考 `K/ui/main/settings/im/InputMethodConfigFragment.kt`。`pinyin` 入口会隐藏双拼选项。`P/pinyin.h:425–429` 的 `setConfig()` 会保存并应用配置。
- **激活**　`activateIme()` 调到 `app/src/main/cpp/native-lib.cpp:161`，没有活动输入上下文时立即返回。`K/input/FcitxInputMethodService.kt:695–717` 的 `onBindInput()` 先排队激活上下文，Android 14 及以上首次绑定还会读取系统子类型。需结合 `K/core/SubtypeManager.kt` 验证，避免默认项覆盖用户手动选择。

### 构建与运行时文件

`B/FcitxComponentPlugin.kt` 的 `installFcitxComponent` 汇总 CMake 配置、翻译及预编译资源。`app/src/main/cpp/CMakeLists.txt:84–90` 将 `prebuilt/libime/data/` 安装到 `app/src/main/assets/usr/share/libime/`。`B/DataDescriptorPlugin.kt` 生成 `descriptor.json`，随后由 Gradle 合并 assets。**`app/src/main/assets/usr/` 和描述文件均被 Git 忽略**，清理任务还会删除部分生成文件。后续应将新增词库保存在受版本控制的源目录，在生成描述文件前安装到目标路径。

| 数据 | 运行时路径与实际读取者 |
| --- | --- |
| 基础词库 | `D/usr/share/libime/sc.dict`。见 `P/pinyin.cpp:890–950` 的 `PinyinEngine` 构造函数。另有 `libime/extb.dict` 和 `fcitx5/pinyin/chaizi.dict`，由 `loadBuiltInDict()` 按配置加载 |
| 额外词库 | 内置 `D/usr/share/fcitx5/pinyin/dictionaries/*.dict`，用户导入 `E/data/pinyin/dictionaries/*.dict`。`P/pinyin.cpp:1100` 的 `loadExtraDict()` 扫描两处，并跳过有对应 `.dict.disable` 标记的文件 |
| 导入与刷新 | `K/data/pinyin/PinyinDictManager.kt` 列举和转换词库，`K/data/pinyin/dict/` 下有 `BuiltinDictionary`、`LibIMEDictionary` 等。`K/ui/main/settings/PinyinDictionaryFragment.kt` 通过 `K/core/AddonSubconfig.kt` 的 `reloadPinyinDict()` 调用 `setAddonSubConfig("pinyin", "dictmanager")` |
| 语言模型 | `LIBIME_MODEL_DIRS` 依次为 `E/data/libime`、`D/usr/share/libime`。`P/pinyin.cpp:896–898` 请求 `zh_CN`，`L/core/languagemodel.cpp:306–326` 的 `DefaultLanguageModelResolver` 取首个 `zh_CN.lm`。`StaticLanguageModelFile::predictionTrie()` 按需读同路径附加 `.predict` 的文件。额外词库目录不会自动发现模型 |
| 用户学习 | `E/data/pinyin/user.dict` 和 `E/data/pinyin/user.history`。见 `P/pinyin.cpp:918–943,2452–2472`。预置资源与用户学习文件应分开管理 |

## M2　主题、背景与按键

| 文件 | 核查结果与改造位置 |
| --- | --- |
| `K/data/theme/Theme.kt` | `Theme` 有 `Builtin`、`Custom`、`Monet` 三类。默认 `backgroundDrawable()` 根据边框开关选 `backgroundColor` 或 `keyboardColor`。`Custom.CustomBackground.toDrawable()` 解码已裁切的文件并加亮度滤镜 |
| `K/data/theme/ThemePreset.kt`、`ThemeManager.kt`、`ThemePrefs.kt`（同目录） | 预设定义与 `ThemeManager.BuiltinThemes` 注册分开。`evaluateActiveTheme()` 按跟随开关选日间、夜间或普通主题。默认跟随系统，Debug 选 Material 亮暗，Release 选 Pixel 亮暗。新增晴空微语、星湾夜语时三处需配套处理 |
| `K/FcitxApplication.kt`、`K/input/FcitxInputMethodService.kt` | 系统配置变化触发 `ThemeManager.onSystemPlatteChange()`，服务中的 `onThemeChangeListener` 调用 `replaceInputViews()`。临时切换和头像计时需考虑视图重建 |
| `K/input/InputView.kt:79,225–264` | 背景是整个键盘容器底层的 `ImageView`，现用 `CENTER_CROP`。内置资源右下等比锚定、渐变遮罩需新增绘制逻辑。还应核对 `K/ui/main/settings/theme/KeyboardPreviewUi.kt` 的预览 |
| `K/input/NavigationBarManager.kt`、`K/input/BaseInputView.kt`、`K/input/InputView.kt` | 导航栏样式、`getNavBarBottomInset()`、底部占位及系统手势区域分别处理 |
| `K/input/keyboard/KeyView.kt:120–178,212–249`、`KeyDrawable.kt` | `KeyView` 按 `Variant` 选择普通、功能、强调色，`borderedKeyBackgroundDrawable()` 和 `shadowedKeyBackgroundDrawable()` 共用 `keyShadowColor`。按压高亮另有遮罩。全局边框默认关、圆角 4dp。无边框时空格和回车有独立绘制分支。胶囊需要同步改键面和按压遮罩 |

设计稿中的 `keyBorderColor` 和 `crescentAccent` 在当前 `Theme` 中没有同名属性。启用边框还会使 `KawaiiBarComponent` 选择透明背景，需要一起检查顶栏颜色。

### 26 键与副字符

以下键盘文件均位于 `K/input/keyboard/`。

- `KeyboardWindow.kt` 管理键盘窗口及更新转发。`TextKeyboard.kt:33–77` 的 `TextKeyboard.Layout` 逐行定义字母和底行。首行数字与设计一致，第二行需改 S、D、F、G、H、J，第三行 Z 至 M 全部需改。底行现有 `LayoutSwitchKey`、`CommaKey`、`LanguageKey`、`SpaceKey`、`SymbolKey(".")`、`ReturnKey`。`onInputMethodUpdate()` 用输入法名和子模式更新空格文字。
- `KeyDef.kt` 将 `Appearance`、`Behavior`、`Popup` 分开。`KeyDefPreset.kt` 的 `AlphabetKey` 用 `AltText` 显示副字符，`Press` 发字母，`Swipe` 发副字符。`CommaKey` 长按现有 Emoji、快捷短语、Unicode 菜单。回车图标更新见 `K/input/broadcast/ReturnKeyDrawableComponent.kt`。
- `KeyView.kt` 定义 `TextKeyView`、`AltTextKeyView`、`ImageKeyView` 和 `ImageTextKeyView`。`AltTextKeyView.applyTopRightAltTextPosition()` 已有右上角布局。`ThemePrefs.punctuationPosition` 默认为 `Bottom`，此值在横屏切到右上。中文标点显示还受 `K/input/broadcast/PunctuationComponent.kt` 和 `TextKeyboard.onPunctuationUpdate()` 影响。
- 长按由 `CustomGestureView.kt` 计时，`BaseKeyboard.createKeyView()` 绑定行为和预览。`TextKeyboard.onPopupAction()` 转换大小写，`K/input/popup/PopupComponent.kt:118` 的 `showKeyboard()` 根据 `Preset` 查 `PopupPreset.kt` 或读取 `Explicit`。同目录 `PopupKeyboardUi.kt` 和 `PopupMenuUi.kt` 分别绘制符号键盘和菜单。**键帽、滑动输出和长按首选项要同步核对，预设表区分大小写。**

## M3　顶栏与候选

| 设计中的名称 | 当前源码 |
| --- | --- |
| InputBar | `K/input/bar/KawaiiBarComponent.kt` 的 `KawaiiBarComponent`，高度 40dp，由 `K/input/InputView.kt` 创建。内部 `ViewAnimator` 切换 `ui/IdleUi.kt`、`ui/CandidateUi.kt`、`ui/TitleUi.kt` |
| ToolBar | `K/input/bar/ui/idle/ButtonsBarUi.kt` 组合撤销、重做、光标、剪贴板和更多，按钮类位于 `K/input/bar/ui/ToolButton.kt`。`evalIdleUiState()` 还会选择数字行、剪贴板、内联建议、空白或工具栏 |
| UnrollButton | `K/input/bar/ui/CandidateUi.kt` 的 `expandButton`，由 `K/input/bar/ExpandButtonStateMachine.kt` 控制隐藏、展开、收起。扩展候选区见 `K/input/candidates/expanded/window/` 的 `BaseExpandedCandidateWindow.kt`、`GridExpandedCandidateWindow.kt`、`FlexboxExpandedCandidateWindow.kt` |
| 候选词流 | `K/input/candidates/horizontal/HorizontalCandidateComponent.kt` 接收候选事件，`HorizontalCandidateViewAdapter.kt` 绑定列表。点击调用 `select(holder.idx)`，长按打开候选操作菜单。单项渲染见 `K/input/candidates/CandidateItemUi.kt`、`CandidateViewHolder.kt`，首选胶囊需处理列表复用 |

`K/input/bar/KawaiiBarStateMachine.kt` 以预编辑为空、候选为空以及窗口挂载事件决定 `Idle / Candidate / Title`。进入扩展窗口显示标题，退出时优先恢复非空候选。入口为 `KawaiiBarComponent.onPreeditEmptyStateUpdate()`、`onCandidateUpdate()`、`onWindowAttached()` 和 `onWindowDetached()`。

**M3 建议**　把常驻头像放在 `ViewAnimator` 外侧，只切换右侧内容。若只放入 `ButtonsBarUi`，进入候选态就会消失。四态控制器尚未实现。密码判定可直接读取 `onStartInput()` 的 `CapabilityFlag.Password`，现有 `isCapabilityFlagsPassword` 还受数字行设置影响。清理入口可用 `FcitxInputMethodService.onFinishInputView()` 和 `InputView.onDetachedFromWindow()`。

## M4　触控、手势与单手模式

| 项目 | 已有能力与边界 |
| --- | --- |
| 点击命中 | `K/input/keyboard/BaseKeyboard.kt:80–132,361–455` 按行、键矩形查找 `TouchTarget`，再按指针 ID 分发事件。`KeyView` 的可见内缩与整键命中范围分离。`expandKeypressArea` 默认关，开启后仅将行两侧空白分配给首尾键 |
| 动态热区 | 未发现按音节调整命中的实现。建议在 `findTouchTarget()` 确定目标前，仅对小鹤第二码边缘落点处理，保持后续多指事件归属。映射依据在 `L/pinyin/shuangpindata.h:87,95` 的 `SPMap_C_XIAOHE` 和 `SPMap_S_XIAOHE`，零声母处理见 `L/pinyin/shuangpinprofile.cpp:396`。生成合法组合还需校验音节，不能把声韵表直接做笛卡尔积 |
| 手势识别 | `K/input/keyboard/CustomGestureView.kt` 的 `onTouchEvent()`、`consumeSwipe()` 处理长按、重复、滑动、取消。`BaseKeyboard.kt` 的水平选区阈值为 10dp，副字符纵向阈值为 36dp。`K/data/prefs/AppPrefs.kt` 默认下滑，长按 300ms，可调 100–700ms、步长 10ms。该延时也影响重复与双击判定 |
| 空格 | `BaseKeyboard.kt:154–177` 默认开启水平移动，按步数发送虚拟左、右方向键 `KeyAction.SymAction`。每步震动由 `hapticOnRepeat` 控制，默认关闭 |
| 退格 | `BaseKeyboard.kt:178–199` 发送 `MoveSelectionAction` 和 `DeleteSelectionAction`。`K/input/keyboard/CommonKeyActionListener.kt:135–162` 在无预编辑且无候选时进入选区模式，反之左滑释放时重置引擎。`K/input/FcitxInputMethodService.kt:493,535` 以 `applySelectionOffset()` 调整选区，`deleteSelection()` 提交空串删除。当前按文本索引移动，实现按词删除需额外处理词边界 |
| 触感 | `K/data/InputFeedbacks.kt:56–104` 的 `InputFeedbacks.hapticFeedback()` 处理系统设置、`KEYBOARD_TAP`、长按、抬起和自定义振动。默认跟随系统，时长 0 表示系统默认，显式正时长走振动器分支 |
| 单手模式 | 在应用 Kotlin 源码和设置资源中未发现现成的左右贴边模式。`K/data/prefs/AppPrefs.kt` 分横竖屏定义高度百分比、侧边距和底边距。`K/input/InputView.kt:133–200,283–323` 的 `updateKeyboardSize()` 给两侧相同宽度，顶栏单独占满宽度。可从此处引入不对称宽度，并协调顶栏、候选、弹窗与底部系统区域 |
