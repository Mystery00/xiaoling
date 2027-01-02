# 小零版 fcitx5-android（xiaoling-ime）M1~M4 架构设计文档

> **基线提交**：`fcitx5-android` `cfafcc4d`（`0.1.3-22-gcfafcc4d`） · **定位**：首席架构师定稿，指导 M1~M4 落地与代码/单测审查门禁  
> **总原则**：不动 C++ 核心引擎（`lib/`），全部改造收口于 `app/` 的 Kotlin UI/交互层、Gradle 资源打包任务与纯 Kotlin 领域模块；低侵入复用上游事件流，确保易维护、可单测、可跟进上游更新。

---

## 0. 全局模块与分层总览

```mermaid
flowchart TB
    subgraph Build["构建与打包层 (app/build.gradle.kts)"]
        B1["applicationId 隔离<br/>保留 namespace & JNI"]
        B2["installXiaolingAssets<br/>受控词库 -> assets/usr/..."]
        B3["generateDataDescriptor<br/>自动纳入 descriptor.json"]
        B2 --> B3
    end

    subgraph Service["服务生命周期层 (FcitxInputMethodService / Fcitx)"]
        S1["XiaolingFirstRunSetup<br/>首次初始化 + Subtype 串行门控"]
        S2["XiaolingMascotController<br/>跨 replaceInputViews 持久存活"]
        S3["ThemeManager<br/>内置主题 + 临时亮暗覆盖"]
    end

    subgraph InputUI["输入视图层 (InputView DynamicScope)"]
        U1["XiaolingBackgroundDrawable<br/>BOTTOM_END 锚定 + 左实右透渐变"]
        U2["KawaiiBarComponent<br/>外侧常驻头像 + 内侧 3 态 ViewAnimator"]
        U3["TextKeyboard & KeyView<br/>Gboard 26 键 + 胶囊键 + 动态热区拦截"]
        U4["XiaolingQuickPanelWindow<br/>ExtendedInputWindow 快捷面板"]
        U5["OneHandedSidePanelUi<br/>不对称边距 + 侧边切换控制栏"]
    end

    subgraph PureLogic["纯 Kotlin 可测逻辑层 (无 Android View 依赖)"]
        P1["XiaoheSyllableTable + XiaohePreeditParser + XiaoheDynamicHitbox"]
        P2["XiaolingMascotStateMachine"]
        P3["XiaolingFirstRunSetup (Gateway 抽象)"]
    end

    S1 --> P3
    S2 --> P2
    S2 -.StateFlow.-> U2
    U3 --> P1
    S3 --> U1
```

---

## 1. M1：独立包名、首次初始化与预置词库方案

### 1.1 独立 `applicationId` 与组件零冲突方案

- **包名定稿**：
  - `app/build.gradle.kts` 中 `android.defaultConfig.applicationId` 改为 **`app.mystery0.xiaoling`**（Debug 构建类型自动追加 `.debug` → `app.mystery0.xiaoling.debug`），与官方版完全共存。
  - **`android.namespace` 严禁修改**，保持 `"org.fcitx.fcitx5.android"`，从而 100% 保留 Kotlin 包路径、`R`/`BuildConfig` 引用以及 `app/src/main/cpp/native-lib.cpp` 中所有 JNI 方法签名。
- **清单与硬编码核查结论**：
  - `app/src/main/AndroidManifest.xml` 中 `permission.IPC`、`permission.PLUGIN`、`FcitxDataProvider` 的 `authorities`、`androidx-startup`、`plugin.MANIFEST` intent 均已使用 `${applicationId}`，无跨包冲突。
  - `InputMethodUtil.kt`、`DataManager.kt` 均已动态读取 `BuildConfig.APPLICATION_ID` / `appContext`，无需改动。
  - `app/src/main/res/xml/input_method.xml` 的 `android:settingsActivity="org.fcitx.fcitx5.android.ui.main.MainActivity"` 是全限定类名，系统会自动结合新 `applicationId` 解析组件，**保持不变**。
- **应用名称与图标**：
  - 在 `app/src/main/res/values*/strings.xml` 中将 `app_name_release` / `app_name_debug` 更新为「小零输入法」/「小零输入法 Dev」（英文可为 `Xiaoling IME` / `Xiaoling IME Dev`），同步替换 `mipmap-*` 图标资源。

### 1.2 首次初始化精确时序、幂等与 Android 14+ `SubtypeManager` 协同

#### 现状源码隐患（必须规避）
1. `Fcitx.kt:502` 的 `handleFirstRunReadyEvent` 在 `handleFcitxEvent` 中直接运行于 fcitx 引擎线程，且先执行 `firstRun = false` 再调 `onFirstRun()`：既不能阻塞引擎线程，又在异步失败后失去重试机会。
2. **Android 14+ 竞态冲突**：`Fcitx.kt:452`（`nativeStartup()` 后）与 `FcitxInputMethodService.kt:228`（`onCreate()` 中）都会异步触发 `SubtypeManager.syncWith(enabledIme())`。若首次初始化与 `syncWith` 并发执行，系统会先登记旧列表 `[keyboard-us, pinyin]`，随后 `onBindInput()` 读取 `currentInputMethodSubtype` 将把引擎错误切回 `pinyin` 或 `keyboard-us`。

#### 架构拍板
- **新增纯逻辑编排类**：`org.fcitx.fcitx5.android.core.XiaolingFirstRunSetup`，通过接口 `FcitxSetupGateway` 解耦 JNI/Prefs 依赖，便于纯 JUnit 单测：
  ```kotlin
  interface FcitxSetupGateway {
      var bootstrapCompleted: Boolean
      var legacyFirstRun: Boolean
      suspend fun enabledImeUniqueNames(): List<String>
      suspend fun setEnabledIme(imeNames: Array<String>)
      suspend fun getImConfig(im: String): RawConfig
      suspend fun setImConfig(im: String, config: RawConfig)
      suspend fun getAddonConfig(addon: String): RawConfig
      suspend fun setAddonConfig(addon: String, config: RawConfig)
      suspend fun save()
  }
  ```
- **持久化幂等策略**：
  - 在 `AppPrefs.Internal` 新增 `val xiaolingBootstrapDone = bool("xiaoling_bootstrap_done", false)`。
  - **执行门控条件**：仅当 `!bootstrapCompleted` 时进入初始化流程；若检测到用户已非首次安装（`!legacyFirstRun`）或已启用列表中已存在用户自定义配置（如已包含 `shuangpin` 或超过默认初始集），则**绝不覆盖用户配置**，仅将 `bootstrapCompleted = true` 收口。
  - **全新安装初始化写入项**（全部经 `withFcitxContext` 串行执行，不阻塞 `handleFcitxEvent` 回调栈）：
    1. 输入法分组：`setEnabledIme(arrayOf("keyboard-us", "shuangpin"))`。依据 `inputmethodgroup.cpp:93–114`，多项分组下默认激活项自动落到第 2 项 `shuangpin`（中文小鹤）。
    2. 双拼方案：读取 `getImConfig("shuangpin")`，显式设置：
       - `ShuangpinProfile = "Xiaohe"`（**严禁写 `"Flypy"`**，见 `pinyin.h:88–104`）；
       - 核验并确保 `Learning = "True"`、`Prediction = "True"`、`PreeditMode = "Do not show"`（`pinyin.h:106` 实际枚举序列化值）；
       - 写回 `setImConfig("shuangpin", cfg)`。
    3. 标点智能：读取 `getAddonConfig("punctuation")`，显式确保 `HalfWidthPuncAfterLetterOrNumber = "True"`（见 `punctuation.h:40`），写回 `setAddonConfig("punctuation", cfg)`。
    4. 持久化引擎配置：`save()`。
    5. **原子提交标记**：仅当上述全部步骤无异常完成，才落盘 `bootstrapCompleted = true` 与 `legacyFirstRun = false`。任意步骤抛异常则记录英文错误日志（`Timber.e(e, "Xiaoling first-run setup failed, will retry on next startup")`），保持 `bootstrapCompleted = false`，下次启动自动安全重试。
- **Android 14+ `SubtypeManager` 串行门控**：
  - 在 `Fcitx` 内移除 `handleFirstRunReadyEvent` 里的裸调用，改为在 `Fcitx` 启动进入 `READY` 后由单一协程顺序执行：
    1. `XiaolingFirstRunSetup.runIfNeeded(gateway)`；
    2. 若 `Build.VERSION.SDK_INT >= 34`，立即调用 `SubtypeManager.syncWith(enabledIme())`；
    3. 完成一个挂起门栓 `bootstrapGate: CompletableDeferred<Unit>`（无论成功或兜底失败均 `complete(Unit)`，避免外部永挂）。
  - `FcitxInputMethodService.onCreate()` 与首次 `onBindInput()` 中依赖 `SubtypeManager` 的逻辑统一先 `bootstrapGate.await()`，彻底杜绝 Android 14+ 首次绑定读到旧 Subtype 的竞态。

### 1.3 预置高质量中文词库打包方案

#### 现状源码约束
- `AndroidAppConventionPlugin.kt:131` 规定任务依赖链：`merge${variantName}Assets` → `generateDataDescriptor` (`DataDescriptorPlugin`) → `installFcitxComponent` & `deleteFcitxComponentExcludeFiles` (`FcitxComponentPlugin`)。
- `.gitignore` 忽略 `/app/src/main/assets/usr/` 与 `/app/src/main/assets/descriptor.json`；`cleanFcitxComponents` 会删除 `assets/usr/share/fcitx5/` 下所有非符号链接文件。
- 运行时 `PinyinEngine::loadExtraDict()`（`pinyin.cpp:1100`）自动扫描 `D/usr/share/fcitx5/pinyin/dictionaries/*.dict`（并自动跳过同名 `.dict.disable`），与基础词库 `D/usr/share/libime/sc.dict`、语言模型 `D/usr/share/libime/zh_CN.lm` 以及用户学习数据 `E/data/pinyin/user.dict` / `user.history` 完全解耦。

#### 架构拍板
1. **Git 受控源目录**：新建 `app/src/main/xiaoling-assets/usr/share/fcitx5/pinyin/dictionaries/`，放入经 `libime_pinyindict` 转换的高质量开源中文词库（如白霜/雾凇 `.dict`），同目录保留 `README.md` 记录词库来源、许可证、版本与 SHA-256。
2. **Gradle 打包任务**：在 `app/build.gradle.kts` 注册自定义 `Copy` 任务 `installXiaolingAssets`：
   - 源目录：`file("src/main/xiaoling-assets")`
   - 目标目录：`file("src/main/assets")`
   - 排除 `README.md` 等说明文档，仅打包运行时 `.dict`（及后续按需替换的模型资产）。
   - **任务顺序绑定**：
     - `installXiaolingAssets` 配置 `mustRunAfter(FcitxComponentPlugin.INSTALL_TASK, FcitxComponentPlugin.DELETE_TASK)`；
     - `tasks.named(DataDescriptorPlugin.TASK)` 配置 `dependsOn(installXiaolingAssets)`。
3. **运行期闭环**：
   - `clean` 不会删除 `src/main/xiaoling-assets/` 源文件；
   - `generateDataDescriptor` 自动对预置 `.dict` 计算 SHA-256 写入 `descriptor.json`；
   - 安装或升级 APK 时 `DataManager.sync()` 自动增量同步至 `D/usr/share/fcitx5/pinyin/dictionaries/`；
   - 用户仍可在「拼音词库」设置页看到并单独禁用/启用预置词库，且绝不影响 `E/data/pinyin/user.*` 个人词频。

---

## 2. M2：主题体系扩展、右下锚定底图与 Gboard 布局架构

### 2.1 主题模型零破坏扩展

#### 序列化与兼容性约束
- `Theme.Custom` 为 `@Serializable`，现有 `ThemeSerializationTest` 锁定了 v1.0 / v2.0 JSON 迁移契约，**严禁在 `Theme.Custom` 新增破坏性必填序列化字段**。
- `Theme.Builtin` 与 `Theme.Monet` 不走 JSON 序列化，仅在 `SharedPreferences` 中存储 `Theme.name`，由 `ThemeManager.getTheme(name)` 解析。

#### 架构拍板
1. **在 `Theme` 基类增加带默认实现的扩展色槽**（所有上游预设与已有 `Theme.Custom` 零改动自动兼容）：
   ```kotlin
   open val keyBorderColor: Int get() = keyShadowColor
   open val crescentAccent: Int get() = if (isDark) 0xFFEEBF83.toInt() else 0xFF9C5C16.toInt()
   open val candidateActiveBackgroundColor: Int
       get() = genericActiveBackgroundColor.alpha(if (isDark) 0.14f else 0.10f)
   open val spaceBarTextColor: Int get() = altKeyTextColor
   open val barOverlayColor: Int? get() = null
   ```
2. **在 `Theme.Builtin` 增加可选参数（均设默认值）**：
   - 覆写上述 5 个扩展属性；
   - 新增可选背景描述对象 `val builtinBackground: BuiltinBackground? = null`：
     ```kotlin
     @Parcelize
     data class BuiltinBackground(
         @DrawableRes val drawableResId: Int,
         val maskSolidColor: Int,
         val scrimColor: Int,
         val maxWidthFraction: Float = 0.48f,
         val maskSolidEndFraction: Float = 0.46f,
         val maskFadeEndFraction: Float = 0.84f
     ) : Parcelable
     ```
   - 覆写 `Theme.Builtin.backgroundDrawable(keyBorder: Boolean): Drawable`：当 `builtinBackground != null` 时返回 `XiaolingBackgroundDrawable`，否则走父类 `ColorDrawable`。
3. **注册与默认主题切换**：
   - `ThemePreset` 新增 `XiaolingLight`（晴空微语）与 `XiaolingDark`（星湾夜语），色值 100% 对齐 `DESIGN.md` 第 3 节：
     - 亮色：`backgroundColor=0xFFEFF6F4`, `barColor=0xFFE6F1EE`, `barOverlayColor=0xCCE6F1EE`, `keyBackgroundColor=0xD1FFFDF8`, `keyPressHighlightColor=0xFFDCECE7`, `altKeyBackgroundColor=0xB8DCE8E4`, `keyBorderColor=0x1F08766D`, `keyTextColor=0xFF1C3040`, `altKeyTextColor=0xFF506872`, `accentKeyBackgroundColor=0xFF08766D`, `accentKeyTextColor=0xFFFFFFFF`, `candidateTextColor=0xFF1C3040`, `genericActiveForegroundColor=0xFF08766D`, `candidateActiveBackgroundColor=0x1A08766D`, `spaceBarTextColor=0x6608766D`, `crescentAccent=0xFF9C5C16`。
     - 暗色：`backgroundColor=0xFF101C2C`, `barColor=0xFF132234`, `barOverlayColor=0xCC132234`, `keyBackgroundColor=0xCC1C2F46`, `keyPressHighlightColor=0xFF2A4666`, `altKeyBackgroundColor=0xA6142234`, `keyBorderColor=0x2475D9BC`, `keyTextColor=0xFFEDF5F7`, `altKeyTextColor=0xFFA6C0CF`, `accentKeyBackgroundColor=0xFF75D9BC`, `accentKeyTextColor=0xFF101C2C`, `candidateTextColor=0xFFEDF5F7`, `genericActiveForegroundColor=0xFF75D9BC`, `candidateActiveBackgroundColor=0x2475D9BC`, `spaceBarTextColor=0x6675D9BC`, `crescentAccent=0xFFEEBF83`。
   - `ThemeManager.BuiltinThemes` 顶部加入 `XiaolingLight`、`XiaolingDark`；`DefaultTheme` 改为 `XiaolingDark`；`ThemePrefs` 默认值更新为：`lightModeTheme = XiaolingLight`、`darkModeTheme = XiaolingDark`、`followSystemDayNightTheme = true`、`keyBorder = true`、`keyBorderStroke = true`、`keyRadius = 7`、`punctuationPosition = PunctuationPosition.TopRight`。

### 2.2 右下锚定底图与渐变遮罩：`XiaolingBackgroundDrawable`

经核实 `InputView.kt:79` 与 `KeyboardPreviewUi.kt:94` 均通过 `ImageView(scaleType = CENTER_CROP)` 加载 `theme.backgroundDrawable(keyBorder)`，自定义 `Drawable` 为最干净且可直接复用到设置页预览的方案：

- **路径**：`org.fcitx.fcitx5.android.data.theme.XiaolingBackgroundDrawable`
- **防 `CENTER_CROP` 二次缩放**：覆写 `getIntrinsicWidth() = -1`、`getIntrinsicHeight() = -1`，使 `ImageView` 直接将整个视图区域 `(0, 0, w, h)` 赋给 `Drawable.bounds`。
- **绘制管线（`onBoundsChange` 预计算 `RectF` 与 `LinearGradient`，`draw` 零对象分配）**：
  1. 用底色（`baseColor`）填满 `bounds`；
  2. 计算 `BOTTOM_END` 等比缩放：`scale = min(bounds.height() / bmpH, bounds.width() * maxWidthFraction / bmpW)`，目标矩形右下角贴齐 `(bounds.right, bounds.bottom)`，确保人物稳定落于右侧 `40%~48%`、竖/横屏均不切头不失真，且**严禁任何水平镜像**（守护银灰挑染在画面左侧、薄荷绿「0」发夹在画面右侧）；
  3. 绘制水平左实右透渐变遮罩：`0 ~ maskSolidEndFraction` 为 100% 不透明 `maskSolidColor`，平滑过渡到 `maskFadeEndFraction` 透明，确保左半边字母区绝对干净；
  4. 叠加极轻 `scrimColor` 层，确保右侧 `j/k/l/n/m` 键帽下主字符达到 WCAG AA 4.5:1+ 对比度。
- **内存与缓存**：按 `@DrawableRes` 建立轻量缓存（软引用/双槽缓存亮暗两张解码图），避免 `replaceInputViews()` 每次重建视图都重新磁盘解码。

### 2.3 开启 `keyBorder` 的顶栏透明坑、胶囊键与空格徽标

1. **解决 `KawaiiBarComponent` 开启边框变全透明的坑**：
   - 上游 `KawaiiBarComponent.kt:381` 与 `KeyboardPreviewUi.kt:189` 逻辑为 `if (keyBorder) Color.TRANSPARENT else theme.barColor`。
   - 改为统一规则：
     ```kotlin
     val barBgColor = theme.barOverlayColor
         ?: if (ThemeManager.prefs.keyBorder.getValue()) Color.TRANSPARENT else theme.barColor
     ```
   - 亮/暗小零主题提供约 80% 不透明的 `barOverlayColor`（`0xCCE6F1EE` / `0xCC132234`），在保持顶栏轻分层的同时不生硬截断底层人物背景。
2. **键帽描边与按压反馈修正（`KeyView.kt` / `KeyDrawable.kt`）**：
   - `borderedKeyBackgroundDrawable()` 改用 `theme.keyBorderColor` 绘制 `1dp` 极细描边；
   - 按压前景在 `bordered && borderStroke` 时，不再使用 `2dp` 粗描边闪烁，改为与普通键一致的 `insetRadiusDrawable(..., effectiveRadius, theme.keyPressHighlightColor)`（或 `RippleDrawable` 掩码），提供轻快按压高亮。
3. **胶囊形 `?123` 与药丸形回车键（同时覆盖键面与按压遮罩）**：
   - 上游 `KeyView.onSizeChanged()` 在 `bordered == true` 时直接 `return`，导致开启边框后无法单独定制胶囊/药丸形状。
   - **拍板**：在 `KeyDef.Appearance` 新增 `enum class Shape { RoundedRect, Pill }`（默认 `RoundedRect`），为 `LayoutSwitchKey`（`?123`）和 `ReturnKey` 指定 `Shape.Pill`。
   - 在 `KeyView` 中提供 `private fun resolvedRadius(height: Int): Float = if (def.shape == Shape.Pill && height > 0) (height - 2 * vMargin) / 2f else radius`，并在 `onSizeChanged(w, h, oldw, oldh)` 中对 `Shape.Pill` 按键（**无论 `bordered` 真假**）同步重建背景 `Drawable` 与按压前景 `mask`（使用同一 `resolvedRadius(h)`），保证键面和按压高亮严丝合缝不漏角。
4. **空格键「小鹤 · 0」轻徽标渲染**：
   - 在 `TextKeyboard.onInputMethodUpdate(ime)` 中：
     - 当 `ime.uniqueName == "shuangpin"`：设置空格文案为 `"小鹤"` 搭配极轻的空心 `0` 矢量图标（`ic_xiaoling_zero_badge`，通过 `ImageSpan` 居中拼接为 `"小鹤 · 0"`），前景色取 `theme.spaceBarTextColor`（40% 不透明薄荷/深青）；
     - 其他输入法（如 `keyboard-us`）：显示简洁名称（如 `"English"` 或 `ime.displayName`），保持相同低干扰字色。
5. **首选候选词薄荷胶囊底色（防 RecyclerView 复用污染）**：
   - 修改 `CandidateViewHolder.update(newIndex, newCandidate)` 将 `isFirst = (newIndex == 0)` 传入 `CandidateItemUi.updateCandidate(candidate, isFirst)`，并在 `CandidateViewHolder.clear()` 重置为 `false`；
   - `isFirst == true` 时文字使用 `theme.genericActiveForegroundColor` 并设置内缩胶囊底色 `theme.candidateActiveBackgroundColor`；否则恢复常规 `theme.candidateTextColor` 与普通按压高亮背景。

### 2.4 Gboard 26 键布局、副字符与标点三处强同步

> **硬性约束**：`TextKeyboard.Layout`、`PopupPreset`（小写 + 大写）、`KeyDefPreset` 三处必须同步修改，并增加静态一致性单测防止漂移。

| 同步位置 | 具体规格（对齐 `DESIGN.md` 第 2 节） |
| :--- | :--- |
| **`TextKeyboard.Layout`** (`TextKeyboard.kt`) | **第 1 行**：`Q→1` `W→2` `E→3` `R→4` `T→5` `Y→6` `U→7` `I→8` `O→9` `P→0`<br>**第 2 行**：`A→@` `S→#` `D→$` `F→_` `G→&` `H→-` `J→+` `K→(` `L→)`<br>**第 3 行**：`Caps` · `` Z→` `` `X→"` `C→'` `V→:` `B→;` `N→!` `M→?` · `Backspace`<br>**第 4 行**：`LayoutSwitchKey("?123", shape=Pill)` · `CommaKey` · `LanguageKey`（`AppPrefs.keyboard.showLangSwitchKey` 默认改为 `false`，避免底行拥挤；用户可按需在设置恢复，且空格长按/工具栏保留切换入口） · `SpaceKey` · `PeriodKey` · `ReturnKey(shape=Pill)` |
| **`PopupPreset`** (`PopupPreset.kt`) | 同步更新 `"a".."z"` 与 `"A".."Z"` 两套映射表，确保每个键的 **第 0 项** 与 `TextKeyboard.Layout` 右上角副字符 100% 一致（例如 `"s"/"S"` 首项 `"#"`、`"d"/"D"` 首项 `"$"`、`"z"/"Z"` 首项 `` "`" `` 等） |
| **`CommaKey`** (`KeyDefPreset.kt`) | 单击发 `,`（中文态经 `PunctuationComponent` 自动显示并输入 `，`）；**移除 3 项旧弹窗菜单**，改为 `Behavior.LongPress(KeyAction.PickerSwitchAction(PickerWindow.Key.Emoji))` 直接进入 Emoji 面板 |
| **句号键 `.`** (`KeyDefPreset.kt` + `PopupComponent.kt`) | 单击发 `.`（中文态显示并输入 `。`）；长按弹出常用标点气泡：中文标点开启态优先使用 `arrayOf("，", "？", "！", "、", "……", "——", "“”")`，英文态保留 `arrayOf(",", "?", "!", ":", ";", "_", "/", "@")` |
| **副字符位置默认值** (`ThemePrefs.kt`) | `punctuationPosition` 默认值改为 `PunctuationPosition.TopRight`，使竖/横屏均稳定右上角显示 |

---

## 3. M3：顶栏重构与小零 4 态微表情架构

### 3.1 `KawaiiBarComponent` 布局重构与视图重建状态保持

#### 视图结构调整
- 保持 `KawaiiBarComponent : UniqueViewComponent<KawaiiBarComponent, FrameLayout>()` 的对外容器类型不变，内部改为水平布局：
  - **左侧常驻槽（位于 `ViewAnimator` 外侧）**：`XiaolingMascotView`（宽 `38dp`~`40dp`，高 `40dp`），在 `Idle` / `Candidate` / `Title` 三态切换中始终保持可见。
  - **右侧动态槽**：`barAnimator: ViewAnimator`（占据剩余全部宽度），继续承载 `idleUi.root` / `candidateUi.root` / `titleUi.root`，`KawaiiBarStateMachine` 的状态转换逻辑**零破坏复用**。
- **顶栏 6 槽位精简布局**：
  - 将 `AppPrefs.keyboard.expandToolbarByDefault` 默认改为 `true`（空闲态默认展示工具栏）。
  - 精简 `IdleUi`：移除原左侧与常驻头像冲突的折叠 `menuButton`（隐私态由小零头像的 `SLEEPY` 态直观表达），`ButtonsBarUi` 调整为 **5 个核心图标按钮**，与最左侧常驻小零头像组成精确 6 槽位：
    `[1. 小零头像（常驻）]` · `[2. 文本编辑]` · `[3. 剪贴板]` · `[4. Emoji]` · `[5. 单手模式]` · `[6. 更多 / 设置]`
  - 按钮交互细节：
    - `小零头像`：**单击**展开/收起 `XiaolingQuickPanelWindow`；**长按**一键切换单手模式。
    - `更多 / 设置`：单击打开 `StatusAreaWindow()`；长按直接跳转 `AppUtil.launchMain(context)`。
    - `ButtonsBarUi` 使用 `FlexboxLayout(SPACE_AROUND)`，在单手模式收窄宽度下自动将按钮紧凑排布（必要时缩放图标边距）避免裁切。

#### 跨 `replaceInputViews()` 状态保持（关键防坑）
- 切换亮/暗主题会触发 `FcitxInputMethodService.onThemeChangeListener -> replaceInputViews(theme)`，销毁旧 `InputView` 并创建新 `InputView` 与新 `KawaiiBarComponent`。若微表情状态存放在 `InputView` 的 `DynamicScope` 内，切主题触发的 `ACTION`（`wink.png` 900ms）会瞬间丢失。
- **拍板**：`XiaolingMascotController` 由 **`FcitxInputMethodService` 持有**（生命周期与 IME Service 绑定），通过 `DynamicScope` 注入给 `InputView` 与子组件；`XiaolingMascotView` 仅作为无状态渲染绑定层，在 `onAttachedToWindow()` 收集 `controller.mood: StateFlow<MascotMood>`，在 `onDetachedFromWindow()` 取消收集与视图动画。

### 3.2 `XiaolingMascotStateMachine` 与微表情控制器接口

将核心规则抽离为**零 Android 依赖的纯 Kotlin 状态机**，方便用虚拟时钟全覆盖单测：

- **纯逻辑状态机**：`org.fcitx.fcitx5.android.input.xiaoling.XiaolingMascotStateMachine`
  ```kotlin
  enum class MascotMood { IDLE, DELETING, ACTION, SLEEPY }

  enum class MascotActionReason { THEME_SWITCH, ONE_HANDED_SWITCH, PASTE_FIRST_CLIPBOARD, EASTER_EGG_WORD }

  sealed interface MascotEvent {
      data class InputStarted(val isPassword: Boolean) : MascotEvent
      data object InputHidden : MascotEvent
      data class KeyPressed(val isBackspace: Boolean, val isLetterOrChar: Boolean) : MascotEvent
      data object BackspaceSwipeDeleted : MascotEvent
      data class ActionTriggered(val reason: MascotActionReason) : MascotEvent
      data class TextCommitted(val text: String) : MascotEvent
      data class TimerExpired(val token: Long) : MascotEvent
  }

  sealed interface TimerCommand {
      data object Keep : TimerCommand
      data object Cancel : TimerCommand
      data class Schedule(val delayMs: Long, val token: Long) : TimerCommand
  }

  data class MascotStepResult(
      val mood: MascotMood,
      val timerCommand: TimerCommand
  )
  ```
- **核心流转与防抖不变量**：
  1. **密码隐私态最高优先级**：`InputStarted(isPassword = true)`（直接判定 `capFlags.has(CapabilityFlag.Password)`，不耦合 `toolbarNumRowOnPassword`）立即锁入 `SLEEPY` 并取消所有计时器；期间忽略退格/动作事件；`InputStarted(isPassword = false)` 立即恢复 `IDLE`。
  2. **`DELETING`（`pout.png`）**：相邻退格间隔 `< 600ms` 且连续次数 `>= 3`，或收到 `BackspaceSwipeDeleted` 触发，持续 `1_200ms` 后回 `IDLE`；期间收到 `KeyPressed(isBackspace = false, isLetterOrChar = true)` 立即提前切回 `IDLE`。
  3. **`ACTION`（`wink.png`）**：收到 `ActionTriggered` 或 `TextCommitted` 命中彩蛋词（`text.contains("小零") || text.contains("xiaoling", ignoreCase = true)`）触发，持续 `900ms` 后自动回 `IDLE`。
  4. **深夜 `SLEEPY`（`closed.png`）**：本地时间落在 `[23:30, 24:00)` 或 `[00:00, 06:00)` 且非密码态时，每次回到 `IDLE` 或按键均重置 `15_000ms` 待机计时器，到期转 `SLEEPY`；任意新按键立即唤醒回 `IDLE`。
  5. **2s 同态冷却**：对 `DELETING` 与 `ACTION` 记录上次进入时间戳；若距上次进入同态 `< 2_000ms`，忽略重复触发防止闪烁。
  6. **生命周期零泄漏**：`FcitxInputMethodService.onFinishInputView()` 派发 `InputHidden`，控制器立刻取消协程计时器 `Job`，`XiaolingMascotView.onDetachedFromWindow()` 取消动画与收集。
- **渲染与过渡**：
  - 4 张 `144px` 透明 PNG 置于 `app/src/main/res/drawable-nodpi/`：`ic_xiaoling_mood_idle.png`（`gaze`）、`ic_xiaoling_mood_deleting.png`（`pout`）、`ic_xiaoling_mood_action.png`（`wink`）、`ic_xiaoling_mood_sleepy.png`（`closed`）。
  - `XiaolingMascotView` 采用双 `ImageView` 叠层 `280ms` Crossfade 动画；若 `AppPrefs.advanced.disableAnimation` 开启则直接瞬切。

### 3.3 小零快捷面板与暖金月牙主题切换

- **面板容器拍板**：实现为 **`XiaolingQuickPanelWindow : InputWindow.ExtendedInputWindow<XiaolingQuickPanelWindow>()`**，完全融入 `InputWindowManager`：
  - 自动与键盘区同高、自动适配横竖屏与单手模式宽度、无系统级浮窗焦点/遮挡风险；
  - `title = context.getString(R.string.xiaoling_quick_panel)`，点击顶栏常驻小零头像可在打开与返回 `KeyboardWindow` 间快速切换。
- **面板功能布局**：
  1. **暖金月牙主题开关卡片**（月牙图标染色取 `theme.crescentAccent`）：
     - 在 `ThemeManager` 新增进程级临时覆盖状态 `var temporaryDarkOverride: Boolean? = null`（不破坏持久化 `followSystemDayNightTheme` 设置）：
       - **单击**：若当前为暗色则设 `temporaryDarkOverride = false`（切换至 `prefs.lightModeTheme`），反之设为 `true`（切换至 `prefs.darkModeTheme`），重算 `activeTheme` 并上报 `MascotActionReason.THEME_SWITCH`；
       - **长按**：清空 `temporaryDarkOverride = null`，确保 `prefs.followSystemDayNightTheme.setValue(true)`，立即恢复跟随系统深浅色，Toast 轻提示并触发 `wink`。
       - 当 `onSystemPlatteChange` 检测到系统深浅色实际变更时，自动清除 `temporaryDarkOverride`，恢复自然跟随。
  2. **单手模式切换行**：`[靠左]` / `[全宽]` / `[靠右]` 三段胶囊按钮，操作即时生效并触发 `MascotActionReason.ONE_HANDED_SWITCH`。
  3. **快捷短语与可折叠小鹤零声母备忘**：
     - 快捷短语直接复用现有 `QuickPhraseManager` / 内置短语列表，点击直接 `service.commitText(...)` 并返回键盘；
     - 底部放置默认折叠的「小鹤零声母备忘」卡片（展开展示 `aa/ai/an/ah/ao · ee/ei/en/eg/er · oo/ou`）。

---

## 4. M4：小鹤动态热区防误触与单手模式架构

### 4.1 小鹤动态热区防误触算法契约与多指安全约束

#### 必须规避的源码深坑
1. **触控拦截盲区**：上游 `BaseKeyboard.kt:381` 仅在 `vivoKeypressWorkaround == true` 时拦截 `ACTION_DOWN` 并走 `findTouchTarget()`。在非 vivo 设备或 Android 14+ 上默认不经过此路径。
   - **拍板**：在 `BaseKeyboard` 暴露 `protected open val useCustomTouchDispatch: Boolean get() = vivoKeypressWorkaround`。在 `TextKeyboard` 中覆写为 `vivoKeypressWorkaround || xiaoheDynamicHitboxEnabled`（读取新增偏好 `AppPrefs.keyboard.xiaoheDynamicHitbox`，默认 `true`），确保开启热区时稳定走统一分发链路。
2. **重定向坐标越界误取消**：当手指落在键 A 边缘被吸附至邻键 B 时，`childX = event.x - targetB.hitRect.left` 可能略小于 `0` 或大于 `width`。若偏移超过 `CustomGestureView.touchSlop`，`ACTION_MOVE` 会误判 `touchMovedOutside = true` 导致吞字。
   - **拍板**：在 `TouchTarget` 中增加 `val xShift: Float = 0f`、`val yShift: Float = 0f`（记录 `DOWN` 时将触点钳位进目标键内部所需的最小平移量），该 `pointerId` 后续所有事件均叠加 `(xShift, yShift)`，既避免越界取消，又完整保留上下滑动副字符的相对位移。
3. **多指追踪一致性**：动态热区吸附**仅在 `ACTION_DOWN` / `ACTION_POINTER_DOWN` 确定 `touchTargets[pointerId]` 时执行一次**；该手指后续所有 `MOVE / POINTER_UP / UP` 严禁更换目标，杜绝丢键与弹窗残留。

#### 纯 Kotlin 算法模块（零 Android 依赖）
位于 `org.fcitx.fcitx5.android.input.keyboard.xiaohe/`：

1. **`XiaoheSyllableTable`**：
   - 数据源严格对照 `libime` 真实代码：`L/pinyin/shuangpindata.h`（`SPMap_C_XIAOHE` / `SPMap_S_XIAOHE`）、`L/pinyin/shuangpinprofile.cpp`（小鹤零声母 `zeroS_ = "*"`：单字母重复 `aa/ee/oo`，双字母直拼 `ai/an/ao/ei/en/er/ou`，三字母首字+韵码 `ah/eg`）与 `pinyindata.cpp` 真实普通话 400+ 合法音节，**严禁做声母×韵母笛卡尔积**。
   - 底层构建 `BooleanArray(26 * 26)` 静态查找表，查询 O(1) 零分配：
     - `fun isValidSyllable(firstCode: Char, secondCode: Char): Boolean`
     - `fun validSecondCodes(firstCode: Char): Set<Char>`
2. **`XiaohePreeditParser`**：
   - `fun extractPendingFirstCode(preeditText: String, cursorPos: Int = preeditText.length): Char?`
   - 截取光标前预编辑文本，提取末尾连续小写 ASCII 字母串 `tail`（遇到汉字、空格、标点、分词符 `'` 或大写字母即截断）：
     - 若 `tail.isEmpty()` 或 `tail.length % 2 == 0`，返回 `null`（不在第 2 码输入态）；
     - 若 `tail.length % 2 == 1`，返回 `tail.last()` 作为待配对的第 1 码；
     - 任何异常/混排场景保守返回 `null`（宁可不吸附，绝不误判）。
   - 接入：`KeyboardWindow` 监听 `onInputPanelUpdate(data)`，将 `data.preedit` 与当前 `ime.uniqueName == "shuangpin"` 状态同步给 `TextKeyboard` 缓存。
3. **`XiaoheDynamicHitbox`**：
   ```kotlin
   data class KeyRect(val keyChar: Char, val left: Float, val top: Float, val right: Float, val bottom: Float)
   data class HitboxContext(
       val isXiaoheActive: Boolean,
       val pendingFirstCode: Char?,
       val edgeZoneRatio: Float = 0.25f
   )
   ```
   - `fun resolveTarget(touchX: Float, touchY: Float, hitKey: KeyRect, allLetterKeys: List<KeyRect>, ctx: HitboxContext): Char`
   - **5 条强制前置条件（缺一即原样返回 `hitKey.keyChar`）**：
     1. `ctx.isXiaoheActive == true`（小鹤中文模式、非 Caps 锁定/单次大写、非密码框）；
     2. `ctx.pendingFirstCode != null`（确实处于第 2 码韵母态）；
     3. `hitKey.keyChar in 'a'..'z'`；
     4. `!XiaoheSyllableTable.isValidSyllable(firstCode, hitKey.keyChar)`（**合法音节 0% 误伤硬保障**）；
     5. 触点位于边缘带：`distToHorizontalEdge <= hitKey.width * edgeZoneRatio || distToVerticalEdge <= hitKey.height * edgeZoneRatio`（默认 `0.25f`）。
   - **合法邻键吸附规则**：
     - 仅在物理邻域内的字母键集合（满足与 `hitKey` 矩形外扩半个键宽/键高相交，排除跨多键的远端键）中筛选 `XiaoheSyllableTable.isValidSyllable(firstCode, candidate.keyChar)`；
     - 计算触点 `(touchX, touchY)` 到各合法邻键中心 `(centerX, centerY)` 的欧氏距离平方，选择最近者；若无合法邻键或存在完全等距并列（差异 `< 1e-4f`），保守返回 `hitKey.keyChar`（确定性、无随机）。

### 4.2 单手模式（`OneHandedMode`）架构

- **偏好定义**：
  - `AppPrefs.Keyboard` 新增：`val oneHandedMode = enumList(R.string.one_handed_mode, "one_handed_mode", OneHandedMode.Off)`（枚举：`Off / Left / Right`）；
  - `AppPrefs.Internal` 新增：`val lastOneHandedSide = string("last_one_handed_side", OneHandedMode.Right.name)`，供顶栏一键切换与长按头像使用（`Off` ↔ 上次贴边侧）。
- **布局与协调（扩展 `InputView.updateKeyboardSize()`）**：
  - 将 `oneHandedMode` 加入 `keyboardSizePrefs`，变更时即时触发 `updateKeyboardSize()` 并调用 `popup.dismissAll()`。
  - **横屏自动抑制**：`orientation == ORIENTATION_LANDSCAPE` 时视图按 `Off` 渲染，不修改持久化偏好。
  - **不对称宽度分配（竖屏）**：
    - `Off`：保持原有左右对称 `keyboardSidePaddingPx`；
    - `Left` / `Right`：有效内容区占屏幕宽度 `80%`（留白侧 `sidePanelWidth = max(dp(52), (screenWidth * 0.20f).toInt())`）：
      - `Left`：`leftWidth = baseSidePadding`，`rightWidth = sidePanelWidth`；
      - `Right`：`leftWidth = sidePanelWidth`，`rightWidth = baseSidePadding`。
  - **全局元素联动**：
    1. `windowManager.view`：自动夹在 `leftPaddingSpace` 与 `rightPaddingSpace` 之间，主键盘、符号/Emoji、剪贴板、小零快捷面板全部自动单手对齐；
    2. `kawaiiBar.view` 与 `preedit.ui.root`：同步 `setPadding(leftWidth, 0, rightWidth, 0)`，顶栏与候选词流与单手键盘左右严格对齐；
    3. `leftPaddingSpace` / `rightPaddingSpace` 升级为 `FrameLayout` 容器，在有效留白侧挂载 `OneHandedSidePanelUi`（竖向居中两个清晰图标按钮：`切换左右贴边`、`恢复全宽`），保持容器 clickable 防止触控穿透到宿主 App；
    4. **弹窗坐标验证**：`PopupComponent.showPopup()` 补齐 `- rootBounds.left` / `- rootBounds.top` 的基准对齐防御；单手切换导致 `KeyView.onLayout` 重置 `boundsValid = false`，气泡与长按弹窗自动精准锚定新坐标。
- **Gboard 手感默认参数微调（M4 收口）**：
  - `AppPrefs.keyboard.longPressDelay` 默认调整为 `260` ms（`DESIGN.md` 2.3 节要求）；
  - `AppPrefs.keyboard.hapticOnKeyPress` 保持 `FollowingSystem`、`buttonPressVibrationMilliseconds = 0`（走系统干脆短促的 `HapticFeedbackConstants.KEYBOARD_TAP`，见 `InputFeedbacks.kt:71`）；
  - 退格左滑删词保持复用 `MoveSelectionAction` / `DeleteSelectionAction`，按需在 `FcitxInputMethodService` 优化中文词/英文单词边界步进（如不侵入核心选区预测则先调优 `selectionSwipeThreshold` 防误删）。

---

## 5. 单元测试范围与强制审批红线

### 5.1 推荐编写单元测试的纯逻辑白名单

> 继续沿用项目轻量 `testImplementation(libs.junit)`，**不引入 Robolectric / 重型 Android UI Mock 框架**，把单测火力集中在高价值纯 Kotlin 领域逻辑与配置一致性门禁上：

| 阶段 | 测试类 | 核心验证契约 |
| :---: | :--- | :--- |
| **M1** | `XiaolingFirstRunSetupTest` | 首次安装完整写入分组/小鹤/半角小数点并置完成态；重复调用严格幂等零写入；老用户已有配置绝不覆盖；中途任意步骤抛异常时不置完成态且下次可重试 |
| **M2** | `ThemeSerializationTest`（扩展回归） | `XiaolingLight`/`XiaolingDark` 派生 `Custom` 序列化往返正常；既有 v1.0 / v2.0 迁移测试零回退 |
| **M2** | `KeyboardPopupSyncTest` | 校验 `TextKeyboard.Layout` 中 26 个字母键右上角副字符与 `PopupPreset` 大小写首项 100% 一致，防止漂移 |
| **M3** | `XiaolingMascotStateMachineTest` | 可控假时钟覆盖：3 连退格 `<600ms` 触发与 `>=600ms` 超时重置、左滑删词、新字母提前打断 `DELETING`、`ACTION` 900ms 自动复原、彩蛋词匹配、密码态最高优先级锁定与解除、跨午夜 `23:30~06:00` 15s 待机与唤醒、2s 同态冷却、`InputHidden` 清理计时器 |
| **M4** | `XiaoheSyllableTableTest` | 验证小鹤零声母全部 12 组合、声韵表映射、典型合法/非法双拼组合（如 `zh/ch/sh` 与 `v/i/u`）、与 `libime` 规则一致且非笛卡尔积 |
| **M4** | `XiaohePreeditParserTest` | 空串、单码、偶数已成节、奇数续码、含已选汉字前缀、分词符 `'`、大写/数字/标点边界、光标在中段 |
| **M4** | `XiaoheDynamicHitboxTest` | 5 条前置条件逐条反例验证（合法音节绝不吸附、中心区绝不吸附、非小鹤/Caps 锁定旁路）；边缘带非法第 2 码精确吸附至最近合法邻键；无合法邻键或严格等距时保守回退原键 |

### 5.2 不推荐硬写单测的范围
- 不对 `KeyView`、`XiaolingBackgroundDrawable`、`KawaiiBarComponent`、`InputView` 布局测量与 `PopupComponent` 渲染强行编写脆弱的 View/Canvas Mock 单测；此类 UI 正确性通过 **编译 + 静态契约 + 真机/截图视觉走查** 验证。

### 5.3 强制单测审批流程与一票否决红线

> **强制门禁**：程序员在编写或修改任何 `*Test.kt` 前，**必须先提交测试用例草案**（包含：测试目标、输入/预期矩阵、边界与异常路径、Fake/时钟注入方式），经**首席架构师与编排者双重审批通过**后方可写入代码仓库。

以下 **7 条红线** 触发任意一条即驳回重写（**测试通过 ≠ 测试合格**）：
1. **测实现细节**：反射访问私有字段、断言日志文本、验证内部数据结构细节而非公开行为契约；
2. **无效/同义反复断言**：空断言、仅断言 `assertNotNull`、用被测代码同源逻辑反算期望值、过度 Mock 导致只测了 Mock 本身；
3. **仅测 Happy Path**：缺少关键边界（如跨午夜时间、2s 冷却边界、非法音节无合法邻键、首次初始化中途异常重试）；
4. **非确定性**：依赖真实系统时钟（`System.currentTimeMillis()` / `LocalTime.now()`）、`Thread.sleep`、随机数、真实网络或用例执行顺序；
5. **篡改与妥协**：为通过测试而弱化断言、删改已有回归测试（如 `ThemeSerializationTest`）、或在生产代码中植入 `isTesting` 后门；
6. **脆弱 UI Mock**：引入重型 Mock/Robolectric 对 Android `View`/`Canvas` 写易碎的像素或调用次数测试；
7. **无复现修 Bug**：修复已发现 Bug 时未先补充可稳定复现的失败测试用例。

---

## 6. 关键风险与防护清单

| 风险点 | 触发场景 | 防护措施 |
| :--- | :--- | :--- |
| **Android 14+ 首次启动 Subtype 竞态** | `FcitxInputMethodService.onBindInput()` 抢在首次配置前同步系统 Subtype，导致切回全拼 | 引入 `bootstrapGate` 串行门控：`XiaolingFirstRunSetup` 完成后才执行 `SubtypeManager.syncWith()` 与首次 subtype 激活 |
| **切换主题导致小零 `wink` 表情瞬间丢失** | `ThemeManager` 触发 `replaceInputViews()` 重建 `InputView` | `XiaolingMascotController` 提升至 `FcitxInputMethodService` 持有，跨视图重建保持状态与剩余倒计时 |
| **动态热区在非 vivo 机型完全不触发** | 上游 `BaseKeyboard` 仅在 `vivoKeypressWorkaround` 开启时走 `findTouchTarget()` | `TextKeyboard` 覆写 `useCustomTouchDispatch` 使其在动态热区开启时统一走 `touchTargets` 自定义分发 |
| **动态热区重定向导致手势误取消** | 吸附邻键后局部坐标为负值超出 `touchSlop` | `TouchTarget` 记录 `(xShift, yShift)` 并在多指生命周期内保持单次锁定不二次跳变 |
| **开启 `keyBorder` 导致顶栏底色丢失** | 上游硬编码 `if (keyBorder) TRANSPARENT` | 通过 `Theme.barOverlayColor` 为小零双套主题提供 80% 不透明分层底色，兼顾分层与底图通透 |
| **开启 `keyBorder` 导致胶囊键失效** | 上游 `KeyView.onSizeChanged()` 在 `bordered` 时直接返回 | 引入 `KeyDef.Appearance.Shape.Pill`，无论是否开启边框均同步重建键面与按压高亮圆角 |
| **底图水平镜像破坏小零角色锚点** | 误用 `scaleX = -1f` 或翻转资源 | 禁止任何水平镜像，底图与头像导入前人工+视觉核验「画面左挑染、右薄荷绿 0 发夹」 |
| **预置词库被 `clean` 误删或未入索引** | 直接将 `.dict` 放到被忽略的 `assets/usr/` | 源文件存入受 Git 控制的 `app/src/main/xiaoling-assets/`，通过 `installXiaolingAssets` 在 `generateDataDescriptor` 前自动拷贝并生成 SHA-256 |
