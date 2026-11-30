# PCL 应用骨架、主窗口与 UI 组件库分析

本文覆盖 PCL 的"外壳"：应用生命周期、主窗口与页面栈、动画引擎、通知系统、
全局模块（`ModMain`/`ModEvent`/`ModBase`）、自绘控件库，以及它们到 Hanafubuki
公开组件的映射与在沙箱 frame 中不可能实现的部分。

来源：`E:\PrivateData\GitRepositories\tools\PCL`，HEAD `2595a74`，开源分支
（`VersionBranchMain = "OpenSource"`，`ModSecret.vb:6`）；版本 `2.99.0.1`，Release
`VersionCode = 415` / Snapshot `416`（`ModBase.vb:9-15`）。推断处标注 **[推断]**，未核实处标注 **[未核实]**。

## 0. 需要纠正的三个常见假设

| 假设 | 实际 | 证据 |
| --- | --- | --- |
| `Resources\Custom.xaml` 是主题字典 | 它是**主页自定义教学 XAML**（`MyCard` 教学卡片），被 `PageLaunchRight` 作为自定义主页加载 | `Custom.xaml:1-4`、`FormMain.xaml.vb:1057-1075` |
| 主题画刷在 `Application.xaml` 中切换 | `Application.xaml` 只有默认蓝色值；运行时 `ModSecret.ThemeRefresh` 用 HSL 计算后覆写 `Application.Current.Resources("ColorBrushN")` | `Application.xaml:22-50`、`ModSecret.vb:68-108` |
| 关于页有更新检查 | 开源版 `UpdateCheckByButton` 只弹 Hint"该版本中不包含更新功能"，`UpdateRestart/UpdateReplace/DownloadLatestPCL` 全是空方法 | `ModSecret.vb:148-175` |

主题：无深色模式；`ColorHue=210, ColorSat=85`，8 级主色（亮度 25/45/55/65/80/91/95/97），灰阶固定；
`ThemeCheckAll` 空、`ThemeCheckOne` 恒 True、`ThemeUnlock` 恒 False。两个"彩虹"钩子（`ThemeDontClick=2`、
`ThemeNow=12`）是正版隐藏主题残留，开源版无入口。

## 1. 应用生命周期（`Application.xaml.vb`）

### 1.1 构造函数（`:217-237`）

注册 `AppDomain.CurrentDomain.AssemblyResolve`，从嵌入资源按需 `Assembly.Load`（`NAudio`、
`Newtonsoft.Json`、`Ookii.Dialogs.Wpf`、`Imazen.WebP`、`CacheCow.*`、`ThrottleDebounce`、
`System.Net.Http.Formatting`、`Microsoft.Win32.Registry`、`PCLCS`、`MeloongCore.Wpf`、`MeloongCore`）；
`Imazen.WebP` 特判释放 `libwebp.dll`。

### 1.2 `Application_Startup` 顺序（`:8-170`）

| # | 步骤 | 行 |
| --- | --- | --- |
| 1 | `MeloongCore.Main.Init("PCL")`、`MeloongCore.Wpf.Main.Init()` | 10-11 |
| 2 | **单实例** `WaitingMutex`（参数不含 `--update/--gpu/--memory` 时）；创建 `PclLogger`（`logFolder = Paths.BaseThenName`） | 13-16 |
| 3 | 主线程优先级 `Highest` | 18 |
| 4 | Debug 构建 `ModDevelop.Start()`（开源版空） | 21-27 |
| 5 | 检查 .NET Framework ≥ 4.8（注册表 `Release ≥ 528040`） | 29-34 |
| 6 | WPF 字体加载修复（#3467） | 36-42 |
| 7 | 命令行分支：`--update` / `--gpu`（写 `UserGpuPreferences` 注册表）/ `--memory`（内存优化，退出码=释放 KB） | 44-70 |
| 8 | 创建 `PCL\Pictures\`、`PCL\Musics\`，`CheckPermissionWithException(Paths.Base & "PCL\")` | 72-83 |
| 9 | 缓存目录检查（自定义缓存不可用则回退 `%TEMP%\PCL\`） | 84-99 |
| 10 | 创建 `PathTemp\Cache\`、`Paths.AppDataThenName` | 100-101 |
| 11 | `ToolTipService.InitialShowDelay = 100ms` | 103 |
| 12 | `ServicePointManager`：`Expect100Continue=False`、`DefaultConnectionLimit=10000`、`UseNagleAlgorithm=False`、TLS | 105-111 |
| 13 | 启动画面 `SplashScreen`（`UiLauncherLogo`） | 113-117 |
| 14 | 日志基础信息（版本/识别码/路径/编码/管理员） | 119-127 |
| 15 | 环境检测：Temp 目录运行→退出；32 位系统→退出 | 129-136 |
| 16 | 计时、`AniControlEnabled += 1`（窗口显示前关闭动画） | 138-140 |
| Catch | `MsgBox(...) → EndProgramForce(Exception)` | 141-151 |

### 1.3 单实例互斥（`WaitingMutex`，`:156-182`）

`Mutex(True, "PCL_SingletonMutex")`；已有实例时 `FindWindow("Plain Craft Launcher　")`（全角空格）→
`ShowWindowToTop` → `Beep()` → `Exit`。异常只 `Logger.Warn`，不阻止启动。

### 1.4 异常处理与日志

- `Application_DispatcherUnhandledException`（`:190-212`）：先给页面处理机会；`e.Handled = True`；
  `FeedbackInfo()` 后按关键字判断"环境过旧"，其余 `Logger.Error(..., AlertThenCrash)`。
- `PclLogger`（`Modules/Base/PclLogger.vb:12-53`）：`Format` 脱敏（`FilterAccessToken/FilterUserName`）；
  `LogBehavior` 分级：`ToastIfDebug`→蓝 Hint、`Toast`→红 Hint、`Alert`→弹窗、`AlertThenFeedback`、
  `AlertThenCrash`→原生 `MsgBox` + `EndProgramForce`。遥测在 `ClsBaseUrl` 为空时直接返回（开源版无上报）。
- 日志：`<exe>\PCL\Log1.txt`~`Log5.txt`（轮转）；命令行启动不创建 logger。

### 1.5 退出流程

`FormMain_Closing` → `EndProgram(True)` 且 `e.Cancel = True`（永远不走 WPF 的 Close）；
`EndProgram`：有下载任务→询问后取消；播放"缩小+下移+旋转+淡出"动画，210ms 时隐藏，230ms `EndProgramForce`；
`EndProgramForce`：`ConfigUtils.SaveAll()`、`Logger.Flush()`、`Environment.Exit` 或 `Process.Kill`。
`ShutdownMode="OnExplicitShutdown"`。

## 2. 主窗口 `FormMain`

### 2.1 XAML 布局（`FormMain.xaml`）

- `Window`：`AllowsTransparency=True`、`WindowStyle=None`、`ResizeMode=CanMinimize`、`MinHeight=470 MinWidth=810`、
  `Width=850 Height=500`、`Topmost=True`（Loaded 后改 False）、`AllowDrop=True`、`Title="Plain Craft Launcher　"`。
- `PanBack`（`RotateTransform(-4°)` + `TranslateTransform(0,60)`，进场动画起点）；8 个缩放热区；
  `BorderForm` 用 `RectangleGeometry RadiusX/Y=6` 裁圆角；`ImgBack` 背景图。
- `PanTitle`（48px）：三段渐变（运行时替换）、Logo（三选一）、五个导航单选 `MyRadioButton`（启动/下载/联机/设置/更多）、
  `PanTitleInner`（返回按钮 + 子页面标题）、关闭/最小化按钮。
- `PanLeft`：`RectLeftBackground`（主题色 72% 透明侧栏底）+ 阴影。
- `PanMain`：两列 `PanMainLeft`/`PanMainRight`，运行时 `.Child = PageLeft/PageRight`。
- `PanHint`（左下角提示条）、右下角 5 个 `MyExtraButton`（返回顶部/任务管理/愚人节/关闭 MC/音乐）、`PanMsg`（弹窗）。
- **没有底部栏**，没有最大化按钮（强制 `WindowState = Normal`，修复 #1938）。

### 2.2 构造与 Loaded

`New()`（`:303-371`）：创建启动页、版本迁移、主题、拖放钩子、管理员权限下 `DragHelper` + `HwndSource.AddHook`、
`McFolderListLoader.Start(0)`。`Loaded`（`:373-449`）：背景/标题栏、隐藏功能刷新、音乐、附加按钮、`MyResizer`、
"Form Show"动画、`AniStart()`、`TimerMainStart()`、后台线程（EULA → `JavaInit` → `DlClientListMojangLoader`
→ `RunCountSub` → `ServerLoader` → 清理 `TaskTemp` → 开源版本说明弹窗）。

### 2.3 页面栈

`PageType`（`:1200-1247`）：`Launch=0, Download=1, Link=2, Setup=3, Other=4, InstanceSelect=5, TaskManager=6,
InstanceSetup=7, ResourceDetail=8, HelpDetail=9`。
`PageSubType`（`:1253-1276`）：Download `Install=0, Mod=2, Pack=3, DataPack=4, ResourcePack=5, Shader=6`；
Setup `Launch=0, Link=1, UI=2, System=3`；Other `Help=0, About=1, Test=2`；Instance `Overall=0, Setup=1,
Modify=2, Mod=3, ModDisabled=4, Export=5`。`PageStackData{Page, Additional}`。

| PageType | 左页 | 右页 | 子页面 |
| --- | --- | --- | --- |
| Launch | `FrmLaunchLeft` | `FrmLaunchRight` | 否 |
| Download | `PageDownloadLeft` | `PageDownloadLeft.PageGet(SubType)` | 否 |
| Link | 空白 `MyPageLeft` | `PageLinkMain` | 否 |
| Setup | `PageSetupLeft` | `PageSetupLeft.PageGet(SubType)` | 否 |
| Other | `PageOtherLeft` | `PageOtherLeft.PageGet(SubType)` | 否 |
| InstanceSelect | `PageSelectLeft` | `PageSelectRight` | 是："版本选择" |
| TaskManager | `PageSpeedLeft` | `PageSpeedRight` | 是："任务管理" |
| InstanceSetup | `PageInstanceLeft` | `PageInstanceLeft.PageGet(SubType)` | 是："版本设置 - {名}" |
| ResourceDetail | 空白 | `PageDownloadCompDetail` | 是：资源名 |
| HelpDetail | 空白 | `PageOtherHelpDetail` | 是：`HelpEntry.Title` |

栈语义：进入子页面 `PageStack.Insert(0, PageCurrent)`；目标已在栈中则一直 `RemoveAt(0)` 直到不包含；
子→主 `PageStack.Clear()` 并播放标题栏"Inner→Main"动画；`PageBack()` 取栈顶或回 Launch。

### 2.4 页面切换与动画

- `PageChange`（`:1371-1401`）：主页面先 `PageChangeExit()`，`IsChangingPage` 防重入，同步导航栏/左栏。
- `PageChangeActual`（`:1405-1475`）：`InstanceSetup` 被 `McInstanceLock` 锁定时拒绝；`AniControlEnabled+=1`；
  主→子标题栏动画；子→子只交叉淡入标题；`PageChangeAnim`。
- `PageChangeAnim`（`:1498-1560`）：`AniStop` 旧动画；旧页 `TriggerHideAnimation`/`PageOnExit`；110ms 后新页 `Opacity=0`；
  30ms 后 `Opacity=1` + `TriggerShowAnimation`/`PageOnEnter`。
- 左页动画（`MyPageLeft.vb:16-74`）：无 `AnimatedControl` 时整体 `ScaleTransform 0.96→1`（`AniEaseOutBack`）；
  有则逐项 `Opacity` + `TranslateX -25→+5→+20`，每项延迟 `Max(15-Id,7)*2` ms。
- 右页动画（`MyPageRight.vb:437-505`）：遍历 `MyCard/MyHint/TextBlock/MyTextButton`，`TranslateY -16→+5→+11` + 淡入，每项 25ms。
- 侧栏宽度联动（`:1635-1658`）：左栏宽度变化 > 0.1px 时 `AaWidth` 180ms。

### 2.5 窗口操作与快捷键

拖动 `DragMove`；`MyResizer` 8 向缩放（Win32 `GetCursorPos`/`GetAsyncKeyState`）；`WM_GETMINMAXINFO` 限制最大化尺寸；
`WndProc`：`WM_TIMECHANGE`、自定义消息 6402（置顶）；`Hidden` 属性（`Left-=10000`）；`ShowWindowToTop`。
快捷键（`:700-748`）：弹窗中 Enter/Escape；无弹窗 Esc（取消启动/返回）、F11（隐藏版本）、F12（功能隐藏强制显示）、
F5（刷新）、Enter（启动）、鼠标侧键返回；`Alt` 键 `Handled`。
拖放（`:925-1112`）：`authlib-injector:` 文本 → 写版本设置；`file:///` → `FileDrag`（`.xaml` → 自定义主页；
Mod → 安装；整合包 → `ModpackInstall`；崩溃报告 → 分析）。

### 2.6 通知系统

**Hint**（`ModMain.vb:8-150`）：`ConcurrentQueue`，50ms 主时钟驱动；`HintType{Blue, Green, Red}` 渐变；
`PanHint.Children ≥ 20` 丢弃；相同文本"抖动+加深"并重置计时；新建 `Border`（弹性进入、停留
`(800 + Len.Clamp(5,23)*180) * AniSpeed` ms、左滑淡出）。

**MyMsgBox**（`ModMain.vb:152-345`）：`MyMsgBoxType{Text, Select, Input, Login}`；
`MyMsgBox(Caption, Title, Button1, Button2, Button3, IsWarn, HighLight, ForceWait, Button1Action, ...)`：
`Button2` 为空且未 `ForceWait` → 入队后立即返回 1（非阻塞）；需等待时 `ComponentDispatcher.PushModal()` +
`Dispatcher.PushFrame(WaitFrame)` **嵌套消息循环**直到控件 `Close()`。`MyMsgInput`（验证）、
`MyMsgSelect`（返回索引从 0 开始）。XAML：`MinWidth 400`、`RotateTransform -4°`、圆角 7、阴影、标题 23px。

### 2.7 全局加载动画

- 页面级 `MyPageRight.PageLoaderInit`（`MyPageRight.vb:63-167`）：`MyLoading` + `PanLoader/PanContent/PanAlways`
  与 Loader 绑定；10 态状态机（`Empty → LoaderWait(400ms) → LoaderEnter → LoaderStayForce(≥400ms) → LoaderStay
  → LoaderExit → ContentEnter → ContentStay`）；`MyLoading.Click` 失败时重试。
- 控件级 `MyLoading`："镐子挖掘"循环（约 2.3s 一轮），错误时变红并弹出 ×，`ShowProgress` 百分比。
- 动画引擎 `ModAnimation`（1066 行）：`AniData{TypeMain, TypeSub, TimeTotal, TimeFinished, TimePercent, IsAfter,
  Ease, Obj, Value}`；`AniType{Number, Color, Scale, TextAppear, Code, ScaleTransform, RotateTransform}`；
  `AniTypeSub{X, Y, Width, Height, Opacity, Value, Radius, ...}`；构造器 `AaX/AaY/AaWidth/AaHeight/AaOpacity/AaColor/
  AaScale/AaTextAppear/AaCode/AaScaleTransform/AaRotateTransform/AaTranslateX/Y/AaStack`；缓动 `AniEaseLinear/
  In/Out/InoutFluent/OutFluentWithInitial/InOutBack/InOutCar/InOutElastic`；`AniStart/AniStop/AniIsRun`；
  全局速度 `AniSpeed`（`SystemDebugAnim`）；`AniControlEnabled` 计数器是整个 UI 的动画开关。

## 3. `ModEvent.vb`：自定义事件系统

`CustomEvent` 类 + `CustomEventService` 附加属性（`Events`/`EventType`/`EventData`）+ `Partial Module ModMain`。
`RaiseCustomEvent(Control)` 在新线程依次 `Raise()`。几乎所有控件在点击时调用它。

| 事件 | 行为 | 安全确认 |
| --- | --- | --- |
| 打开网页 | 必须 `://` 且非 `file`；`OpenWebsite` | 无 |
| 打开文件 / 执行命令 | `GetAbsoluteUrls` → `Process.Start` | `EventSafetyConfirm` |
| 打开帮助 | 解析 json+xaml → `EnterHelpPage` | 无 |
| 启动游戏 | `\current` 取当前版本；`McLaunchStart` | 无 |
| 复制文本 / 刷新主页 / 刷新页面 / 刷新帮助 | 对应函数 | 无 |
| 今日人品 / 内存优化 / 清理垃圾 | `PageOtherTest.*`（开源版桩） | 无 |
| 弹出窗口 / 弹出提示 | `MyMsgBox` / `Hint` | 无 |
| 切换页面 | `EnumUtils.FromString(Of PageType)` | 无 |
| 导入整合包 / 安装整合包 | `ModpackInstall` | 无 |
| 下载文件 | 仅 http(s)（开源版桩） | `EventSafetyConfirm` |
| 修改设置 / 写入设置 | `Settings.SetSafe` | 无 |
| 修改变量 / 写入变量 | 注册表 `HKCU\Software\{RegFolder}\CustomEvent{Name}` | 无 |
| 加入房间 | `PageLinkMain.Join` | 有参数时确认 |
| 检查更新 | `UpdateCheckByButton`（开源版桩） | 无 |

`EventSafetyConfirm`：`HintCustomCommand=True` 时跳过；否则三按钮弹窗，"继续且今后不再要求确认"写入设置。
`GetAbsoluteUrls`：相对路径依次查 `PCL\`、`PCL\Help\`、`PathTemp\Help\`。

## 4. `ModBase.vb` 功能分类

| 类别 | 方法 |
| --- | --- |
| 常量与全局状态 | `VersionBaseName/CommitHash/VersionCode/VersionDisplay/BuildTypeDisplay/BuildType`、`BuildTypes{Debug=100,Release=50,Snapshot=0}`、`Handle`、`PathExe`、`PathImage`、`PathTemp`、`Lang`、`ApplicationStartTick`、`ApplicationOpenTime`、`Identify`、`IsProgramEnding`、`IsGBKEncoding`、`OsDrive`、`ModeDebug` |
| 矢量图标 `Logo` | 约 25 个 SVG Path 常量 |
| 自定义类型 | `MyColor`（Double 分量、`Lerp`、`FromHSL2`）、`MyRect`、`LoadState{Waiting,Loading,Finished,Failed,Canceled}`、`ProcessReturnValues{Success,Fail,Exception,Timeout,Cancel,TaskDone}` |
| INI | `IniClearCache`、`ReadIni`、`HasIniKey`、`DeleteIniKey`、`WriteIni`（简写名 → `PCL\{name}.ini`，整文件重写，缓存） |
| 权限 | `CheckPermission(Folder)`、`CheckPermissionWithException` |
| 文本 | `vbLQ/vbRQ`、`Val(Str)` |
| 搜索 | `SearchSimilarity`、`SearchSimilarityWeighted`、`SearchEntry(Of T)`、`SearchSource`、`Search(Of T)(Entries, Query, MaxBlurCount, MinBlurSimilarity)` |
| 系统/线程/进程 | `GetResultWithTimeout`、`PathPure`、`RestartException`、`RunAsAdmin`、`GetUuid`、`GetTimeMs`、`GetUnixTimestampUtc`、`ToUnixTimestampUtc`、`GetDate`、`GetLocalTime`、`StartProcess`、`RunInNewThread`、`RunInUiWait`、`RunInUi`、`RunInThread`、`SortByComparison`、`GetProgramArgument`、`OpenWebsite`、`OpenExplorer`、`ClipboardSet`、`ClipboardGetText`、`ExtractResources` |
| UI 辅助 | `DPI`、`GetPixelSize/GetWPFSize`、`GetObjectFromXML`（XAML 黑名单：`WebBrowser/Frame/MediaElement/ObjectDataProvider/XamlReader/Window/XmlDataProvider/SettingService`）、`RunInUi()`、`IsVisibleInForm`、`IsTextTrimmed`、`ToVisibility` |
| 随机 | `RandomOne`、`RandomInteger`、`Shuffle` |

压缩、哈希、编码转换、HTML、注册表、网络、拖放不在 ModBase（来自 MeloongCore 与 FormMain）。

## 5. `ModMain.vb` 职责

| 区域 | 成员 |
| --- | --- |
| 提示 | `HintType`、`Hint`、`HintTick`、`HideAllHint` |
| 弹窗 | `MyMsgBoxConverter`、`MyMsgBox`、`MyMsgBoxInput(Title, Text, DefaultInput, ValidateRules, HintText, Button1, Button2, IsWarn) As String`（取消返回 Nothing）、`MyMsgBoxSelect(Selections, Title, Button1, Button2, IsWarn) As Integer?`（索引从 0，取消 Nothing） |
| 页面声明 | ~30 个 `FrmXxx` 全局页面实例（按需 `New`，常驻） |
| 帮助 | `HelpEntry`（json + xaml）、`HelpLoader`、`HelpLoad`、`HelpTryExtract` |
| 愚人节 | `IsAprilEnabled`（4 月 1 日且当年未成功）、`IsAprilGiveup`、`TimerFool`（启动按钮躲避鼠标） |
| 系统 | `ShowWindowToTop`（`PostMessage 6402` + `SetForegroundWindow`）、`SetGPUPreference`（注册表） |
| 替换标记 | `ArgumentReplace(Text, EscapeHandler, ReplaceTime)`：`{pcl_version}`、`{pcl_version_code}`、`{pcl_version_branch}`、`{pcl_build_type}`、`{pcl_branch}`、`{identify}`、`{path}`、`{path_with_name}`、`{path_temp}`、`{pcl_md5}`、`{pcl_sha1}`、`{date}`、`{time}`、`{java}`、`{minecraft}`、`{version_path/verpath}`、`{version_indie/verindie}`、`{name}`、`{version}`、`{forge/fabric/neoforge/liteloader}`、`{user/uuid/login}`、`{hint}`、`{cave}`、`{setup:key}`、`{variable:name[:default]}`（注册表 `CustomEvent{name}`） |
| 任务缓存 | `TryClearTaskTemp()`、`RequestTaskTempFolder(RequireNonSpace)` |
| 反馈遥测 | `Feedback`、`FeedbackInfo`、`Telemetry`（开源版不上报） |
| 其它 | `DragControl`、`TimerMain`（50ms：Hint/MsgBox/Drag/任务栏进度；250ms；7.5s）、`TimerMainStart()` |

## 6. UI 组件库

### 6.1 逐控件职责

| 控件 | 基类 | 职责 / 外观 / 交互 | 关键 WPF 机制 |
| --- | --- | --- | --- |
| `MyCard` | `Grid` | 圆角 5 白色卡片 + 阴影；`Title`；`CanSwap/IsSwapped` 折叠（高 40）；`SetContentBuilder` 延迟生成；分段高度动画；`PreviewSwap/Swap` | `SetResourceReference`、`AaColor/AaRotateTransform/AaHeight` |
| `MyListItem` | `Grid`，`IMyRadio` | 列表项：`Logo`（http/位图/SVG）、`Title`、`Info`、`Buttons`（悬停淡入）、`Type{None,Clickable,RadioBox,CheckBox}`（5px 蓝条）；悬停缩放 0.8→1；同父容器 RadioBox 互斥 | `GeometryConverter`、`AaScaleTransform`、`MyVirtualizingElement` |
| `MyPageLeft` | `Grid` | 左栏容器；`AnimatedControl` 指定逐项动画根 | `RenderTransform`、递归遍历 |
| `MyPageRight` | `AdornerDecorator` | 右页基类；`PageLoaderInit` 绑定 Loader；10 态状态机；`PageOnEnter/Exit`；`TriggerEnterAnimation/ExitAnimation` | Loader 事件 |
| `MyTextBox` | `TextBox`，`ISettingControl` | 圆角 3、`HintText` 占位、`ValidateRules` + 错误文本（21px 高度动画、红色边框）、`CornerRadius`、回车触发事件 | `DependencyProperty.RegisterReadOnly`、`AaColor`、`SettingService` |
| `MyButton` | 自绘 | `Text`、`ColorType{Normal,Highlight,Red}`、按下缩放 0.955 | `ContentProperty("Inlines")`、`AaColor` |
| `MyIconButton` | 自绘 | 纯 SVG 图标按钮；`Theme{Color,White,Black,Red,Custom}`；按下 0.8→1.05 | `GeometryConverter`、`AaScaleTransform` |
| `MyIconTextButton` | 自绘 | 图标+文字，`ColorType{Black,Highlight}` | `AaColor` |
| `MyTextButton` | `Label` | 无边框文本按钮；`Text` 变化淡出淡入 | 定制 `ControlTemplate(TargetType=Label)` |
| `MyExtraButton` | 自绘 | 右下角悬浮圆形按钮；`Show`/`ShowCheck`/`Progress`（环形）/`CanRightClick`/`Ribble()` | `AaScaleTransform/AaHeight` |
| `MyExtraTextButton` | 自绘 | 带文字的附加按钮 | |
| `MyCheckBox` | 自绘，`ISettingControl` | 方框 + 勾；`PreviewChange`（可取消）；缩放/回弹动画 | `AaScale`、`SettingService` |
| `MyRadioBox` | 自绘，`IMyRadio, ISettingControl` | 圆形单选；同父容器互斥；`SettingService.Value` | |
| `MyRadioButton` | 自绘 | 标题栏"标签式"单选（`ColorType{White,Highlight}`） | |
| `MyComboBox` | `ComboBox`，`ISettingControl` | 模板在 `Application.xaml:432-530`（`Popup` + `MyScrollViewer`）；可编辑模式内嵌 `MyTextBox`；项模板带 × 删除 | `Popup`、`Template.FindName` |
| `MyComboBoxItem` | `ComboBoxItem` | 选中 `ColorBrush6`、悬停 `ColorBrush8` | |
| `MySlider` | 自绘，`ISettingControl` | 水平滑条；`GetHintText` 委托（拖动时 `Popup` 数值）；`ValueByKey`；全局拖动代理 | `Popup`、`FormattedText` |
| `MySliderDot` | 自绘 | 竖直滑条变体 | |
| `MyHint` | 自绘 | 提示条：`Theme{Blue,Red,Yellow}`（硬编码色）、`HasBorder`（左边 3px 色条）、`CanClose` + `RelativeSetup`（关闭后记忆） | |
| `MyLoading` | 自绘 | 镐子挖掘动画；`State As ILoadingTrigger`；`Text/TextError/ShowProgress`；`Click` 失败重试 | 事件 `StateChanged` |
| `MyResizer` | — | 8 向窗口缩放（Win32 钩子） | `HwndSource.AddHook` |
| `MyDropShadow` | `Decorator` | 自绘九宫格渐变阴影（替代 `DropShadowEffect`） | `OnRender`、`RadialGradientBrush` |
| `MyScrollBar` | `ScrollBar` | 细滚动条（宽 8），悬停/拖动透明度 | 模板 `Application.xaml:160-200` |
| `MyScrollViewer` | `ScrollViewer` | 平滑滚轮（`AaDouble` 300ms `AniEaseOutFluent(6)`，`DeltaMult`）；排除 ComboBox/TextBox/Popup 内滚动 | `ScrollChanged` |
| `MySearchBox` | `MyCard` | `MyTextBox` + 清除按钮淡入淡出；回车触发事件 | |
| `MyVirtualizingElement` | `FrameworkElement` | 占位元素，首次进入视口才实例化 | `LazyLoadBehavior` |
| `MyImage` | `Image` | `Source` 为 string：本地/http（后台下载 + `PathTemp\MyImage\{hash}.png` 7 天缓存）；`FallbackSource` | `MyBitmap`（WebP） |
| `MyMenuItem` | `MenuItem` | `Icon` 转 `Path`；父 `ContextMenu` 透明度同步 | 模板 `Application.xaml:558-585` |
| `Behaviors/LazyLoadBehavior` | 附加属性 | `OnFirstEnterScrollViewerViewport` | |
| `Behaviors/ClipboardInterceptor` | 附加属性 | `EnableSafeClipboard`：剪贴板被占用时重试 | `CommandBinding` |
| `Behaviors/Interfaces` | 接口 | `IRefreshable`、`IDispatcherUnhandledException`、`IMyRadio` | |
| `MyMsg/*` | `Grid` | 弹窗三件套 | `PushModal/PopModal`、`DispatcherFrame` |

### 6.2 `Application.xaml` 资源字典概览（`:12-590`）

Converter（`Addition/Multiplication/InverseBooleanToVisibility/BooleanToVisibility`）；
颜色表（`ColorBrush1~8`、`ColorBrushBg0/Bg1`、`ColorObject1~8`、`ColorBrushGray1~8`、`ColorBrushRed*`、
`ColorBrushHalfWhite`、`ColorBrushBackgroundTransparentSidebar`）；`MyWindow` 样式（去系统边框）；
`Label`/`TextBlock`（13px、`ColorBrush1`、`CharacterEllipsis`、字体 `Resources/#PCL English, Microsoft YaHei UI`）；
`ScrollViewer`/`MyScrollBar`/`MyScrollViewer`；`MyTextBox`/`PasswordBox` 模板；
`MyComboBox`（普通/可编辑两套模板，`Popup Fade`，`MaxDropDownHeight 320`）；`ContextMenu`/`MyMenuItem`。

### 6.3 PCL 控件 → Hanafubuki 公开组件映射

| PCL | Hanafubuki 对应 | 程度 | 备注 / 缺口 |
| --- | --- | --- | --- |
| `MyTextBox`（含验证） | `BaseInput` / `BaseTextarea` + `FormField` | 部分 | 需要 `validateRules`（`ModValidate` 规则集）、错误文本行、`HintText`；`FormField` 承担标签/错误展示 |
| `MyComboBox` | `BaseDropdown` | 部分 | 可编辑模式 + 项内删除按钮无直接对应 |
| `MyCheckBox` | `BaseSwitch` 或复选框 kit class（`checkbox`/`check-row`） | 部分 | PCL 是方框勾选，kit 的 `checkbox` 是外观对应 |
| `MyRadioBox` / `MyRadioButton` / `MyListItem(RadioBox)` | `RadioMarker` + `BaseSelectableList` | 部分 | 三种单选形态需统一；`MyListItem` 的 Logo/Info/Buttons 需 `BaseSelectableList` 支持前置图标与尾部操作区 |
| `MySlider` / `MySliderDot` | `BaseSlider` | 对应 | 拖动时数值 `Popup` 需 `Tooltip` |
| `MyListItem`（通用） | `BaseSelectableList` / `ChoiceCard` / `NavList` | 部分 | 设置页/版本列表项用 `BaseSelectableList`；卡片式选项用 `ChoiceCard`；左栏导航用 `NavList` |
| 路径选择（`MyTextBox` + "…" + Ookii 对话框） | `PathInput` | 对应 | 对话框需宿主能力（`pickDirectory`） |
| 主题色/背景色选择 | `BaseColorPicker` | 对应 | 本项目不需要 |
| JVM 参数等列表编辑 | `TokenListInput` / `KeyValueEditor` | 对应 | |
| 设置分组卡片 `MyCard` + `MyHint` | `FormSection` / `FormPage` / `SectionShell` / `PanelHeader` / `CardHeader` | 对应 | `MyCard` 折叠 → `BaseCollapsible` |
| 设置页按 schema 生成 | `SchemaFormFields` | 对应 | PCL 是 XAML 手写 |
| 版本概览 | `DetailSummary` / `DescriptionList` | 对应 | |
| 子页切换 | `BaseTabs` / `TabbedPage` / `NavList` | 对应 | PCL 是左侧竖排单选列表 → `NavList` |
| 任务管理 | `DataTable` + `ProgressBar` + `WorkingStatus` | 部分 | 任务行内进度/速度/状态需组合 |
| 右下角 `MyExtraButton` | `ToolbarSlot` / `RefreshButton` | 部分 | 悬浮、可右键、环形进度、`ShowCheck` 自动显隐需自实现 |
| `MyMenuItem` / `ContextMenu` | `ContextMenu` | 对应 | |
| ToolTip | `Tooltip` / `InfoTooltip` | 对应 | |
| `MyHint` | `InfoBar` / `StatusBanner` | 对应 | `CanClose + RelativeSetup` 记忆需自实现 |
| `Hint()`（toast） | `InfoBar` / `StatusBadge` | 部分 | 堆叠式自动消失 toast 需自实现队列 |
| `MyMsgBox` / `MyMsgBoxInput` / `MyMsgBoxSelect` | `BaseDialog` / `ConfirmDialog` / `TextPromptDialog` | 对应 | **PCL 是同步阻塞 API**，Vue 中必须改为 `Promise`/`async`；选择型弹窗需在 `BaseDialog` 内嵌 `BaseSelectableList` |
| `MyLoading` + `MyPageRight` 状态机 | `AsyncRegion` / `LoadingState` / `EmptyState` / `Skeleton` | 对应 | 10 态可简化为 `AsyncRegion` 的四态；"加载 <400ms 不显示 spinner、至少显示 400ms"的 UX 规则值得保留 |
| 主页布局 | `NavigationLayout` / `NavRail` / `SurfaceHeader` / `ScrollRegion` | 部分 | PCL 左栏是随宽度伸缩的侧栏 → `NavRail`；顶级导航在标题栏 → `NavigationLayout` |
| 子页面标题 + 返回 | `PathBreadcrumb` / `TitledToolbar` / `SurfaceHeader` | 部分 | |
| 版本列表 `PageSelectRight` | `VersionEntryList` | 对应 | |
| 导出向导 | `StepList` | 对应 | |
| 启动日志 / 游戏日志 | `LogViewer` / `CodeEditor` | 对应 | |
| 帮助详情（动态 XAML） | `MarkdownDocument` | **替代** | |

**需要自行实现**：悬浮附加按钮；toast 队列（去重、按长度延时、最多 20 条）；页面切换动效（改用 Hanafubuki
的 role-based motion tokens）；`MyCard` 高度折叠动画；自定义事件系统的等价物（白名单化）。
**Hanafubuki 独有、PCL 无对应**：`CornerStatusStack`、`StatusBadge`、`RefreshButton`、`EmptyState`、`Skeleton`、
`MarkdownDocument`、`DescriptionList`、`InfoTooltip`、`StepList`、`ProgressStepper`、`StatusBanner`。

## 7. 其它页面

### 7.1 帮助页 `PageOtherHelp`（`Pages/PageOther/PageOtherHelp.xaml.vb`）

`MySearchBox("搜索帮助")` + 叠放的搜索结果与列表；`HelpListLoad` 按 `ShowInPublic/ShowInSnapshot` 过滤，
按 `Types` 分类（"指南"置顶），每类一张 `MyCard`。`HelpEntry`（`ModMain.vb:427-537`）读 `.json`
（`Title/Description/Keywords/Logo/ShowInSearch/ShowInPublic/ShowInSnapshot/Types/IsEvent/EventType/EventData`）
+ 同名 `.xaml`。`HelpLoad` 解压 `Help.zip` 到 `PathTemp\Help`（版本变化时重做），扫描 `PCL\Help\`
（支持 `.helpignore`）。`SearchRun` 用 `Search(..., MaxBlurCount:=5, MinBlurSimilarity:=0.08)`
（权重 Title 1 / Desc 0.5 / Keywords 1.5）。
`PageOtherHelpDetail.Init(Entry)`：`ArgumentReplace` → 删除 `xmlns` → 包 `<StackPanel>` → `GetObjectFromXML`（黑名单）。

### 7.2 左栏 `PageOtherLeft`

帮助（带刷新）/ 关于与鸣谢 / 百宝箱 / 反馈 / 新功能投票；按 `UiHiddenOther*` 选首个可见子页；
`TryFeedback`/`TryVote`（开源版提示）。

### 7.3 关于页 `PageOtherAbout`（`PageOtherAbout.xaml` 1564 行）

版本、赞助作者（`https://meloong.com/afd/a/LTCat`）、检查更新（开源版 Hint"不包含更新功能"）、
鸣谢（BMCLAPI、MC 百科、MCIM、EasyTier、重庆大学镜像站）、土豆码、开源代码链接、匿名上报说明、
用户协议、第三方许可列表。**第 76-1421 行未逐行阅读**（大段说明/更新历史）。

### 7.4 测试页 `PageOtherTest`

开源版仅一行说明"不包含百宝箱功能"；全是桩（`StartCustomDownload/Jrrp/RubbishClear/MemoryOptimize/...`）。

## 8. 移植要点

### 8.1 架构对应

| PCL | Hanafubuki 建议 |
| --- | --- |
| `Settings`（注册表 + `config.json`） | 后端配置存储；注册表项迁移到 JSON |
| `LoaderTask/LoaderCombo` | 后端任务队列 + 前端 `AsyncRegion`；`OnStateChangedUi` → 事件推送 |
| `Logger`（Log1~5 轮换） | 后端日志文件 + `LogViewer` 读取 |
| `RunInUi/RunInThread/RunInUiWait` | 前端单线程 `nextTick`/`requestAnimationFrame`；后端线程池 |
| `MyPageRight` 状态机 | `AsyncRegion` 四态 |
| `AniControlEnabled` 全局动画开关 | motion tokens 的 `prefers-reduced-motion` / 设置项 |

### 8.2 在沙箱 frame 中不可能实现的部分

| PCL 能力 | 为何不可 | 处理 |
| --- | --- | --- |
| 自绘窗口边框/圆角/阴影（`AllowsTransparency`、`RectangleGeometry`、`MyDropShadow`） | iframe 无窗口级透明与形状控制 | 放弃；卡片阴影用 CSS |
| 自定义标题栏（`MyWindow` 模板 + `PanTitle` + 导航 `MyRadioButton`） | 同上 | 把 `PageType` 导航改为页内 `NavigationLayout/NavRail` |
| `DragMove`、`MyResizer`、`WM_GETMINMAXINFO`、`Hidden`、`ShowInTaskbar`、`Topmost`、`SetForegroundWindow`、`FindWindow`、`PostMessage 6402` | 需 Win32/HWND | 单实例与"拉到前台"由宿主实现 |
| 单实例 `Mutex` + `--wait` | 前端无进程概念 | 后端/宿主实现（Hanafubuki 自身保证） |
| 全局快捷键（窗口级 `KeyDown`） | iframe 只在聚焦时收到键盘事件 | 页内快捷键可保留，需提示"先点击页面" |
| 背景音乐 `ModMusic`（NAudio） | 浏览器自动播放策略 + 本地文件访问 | 放弃 |
| 全局拖放（提权 `DragHelper`、`file:///`） | HTML5 拖放可保留文件；提权场景交宿主 | `pickFile` 替代；Authlib 文本拖放可保留 |
| 剪贴板全接管 `ClipboardInterceptor` | `navigator.clipboard` 需权限与安全上下文 | Clipboard API，不重试 |
| `OpenExplorer`、`OpenWebsite`、`StartProcess`、`RunAsAdmin`、`SetGPUPreference` | 需本机进程/注册表 | 后端命令（`os.startfile`）或 `openExternal` |
| 动态加载 DLL（`AssemblyResolve`、`libwebp.dll`） | .NET 特有 | 无需 |
| 动态 XAML 加载（帮助详情、`Custom.xaml` 主页） | 无 XAML | 帮助改为 Markdown → `MarkdownDocument`；自定义主页改为声明式 JSON 或 Markdown；**不能**允许任意 HTML 注入 |
| 自定义事件 `CustomEvent.Raise`（打开文件/执行命令/写注册表/改设置） | 高危 | 白名单化：前端只发出"事件意图"，后端校验并执行；`执行命令` 默认禁用或强确认 |
| `Telemetry`、`Feedback` | 开源版为空 | 放弃遥测；反馈改为"导出日志按钮 + 链接" |
| 愚人节 `TimerFool`、彩虹主题 | 纯 UI 玩具 | 可选，非必需 |
| `--update/--gpu/--memory` 命令行 | 前端无 | 更新交给 Hanafubuki 扩展更新；`--gpu` 可由后端 `winreg` 可选；内存优化放弃 |

### 8.3 值得移植的设计

1. **`PageType/PageSubType/PageStackData` 页面栈模型** → Vue Router 嵌套路由 + 自定义 history stack
   （`PageBack` 语义、`Insert(0,…)`/`Contains` 回退）。`Additional` 用路由 params 承载。
2. **`IRefreshable`** → 页面组件暴露 `refresh()`。
3. **`ModValidate` 规则体系**（`ValidateNullable/NullOrEmpty/WhiteSpace/Func/Regex/Http/Integer/Length/Except/
   ExceptSame/Same/FolderName/FileName/FolderPath`）→ 前端表单验证器；`FolderName/FileName` 的 Windows 保留名检查放后端。
4. **`MyMsgBox` 三件套** → `ConfirmDialog/TextPromptDialog/BaseDialog`，API 改为 `await`；`ButtonNAction`
   "不关闭"语义需 dialog 支持回调返回 `false` 阻止关闭。
5. **`Hint` toast** → 自实现队列组件。
6. **`MyPageRight.PageLoaderInit` 的 UX 规则**：加载 <400ms 不显示 spinner、至少显示 400ms、失败点击重试。
7. **设置项绑定 `SettingService`** → `v-model` + 统一 `useSetting(key)` composable；`Settings.Set(key, value, Instance)`
   的作用域设计需保留。
8. **帮助系统**（json 索引 + 内容文件 + 加权模糊搜索）→ 后端 Python 实现 `SearchSimilarity`，前端 `BaseInput` + 结果列表。
9. **`ArgumentReplace` 替换标记** → 后端模板渲染函数；`{variable:name}` 存后端配置而非注册表。

### 8.4 主要难点

- **同步阻塞 API 的语义差异**：PCL 大量代码依赖 `MyMsgBox` 阻塞返回，Vue 中必须重写为状态机或 `async/await`。
- **动画无处不在**：不应逐控件复刻，而是按 Hanafubuki motion role tokens 定义少量角色（hover/press/enter/exit/collapse），
  接受"视觉相似而非相同"。
- **页面实例常驻**（`FrmXxx` 全局单例）→ Vue `keep-alive` 可保留状态；`PageOnForceExit` 对应 `onDeactivated`。
- **线程模型**：`RunInUiWait` 嵌套 `Dispatcher.Invoke` 无对应；后端任务进度通过事件流推送。
- **安全边界**：`Custom.xaml`/帮助 XAML 允许任意 WPF 控件（仅靠黑名单）。Web 中等价于任意 HTML，
  必须改为 Markdown/受限 schema。

## 附录：未核实事项

1. `PageOtherAbout.xaml` 第 76-1421 行未逐行阅读。
2. `MyMsgLogin`（微软登录弹窗）在登录模块，本文未覆盖（见 [04](04-pcl-launch-subsystem.md) §10.1）。
3. `PageSetupUI.BackgroundRefresh` 的背景图来源未阅读，仅从 `UpdateBackgroundAndTitleBar` 推断。
4. Hanafubuki 组件的 props/slots 以 `sdk/interfaces/frontend/components.json` 为准（见
   [01](01-hanafubuki-extension-mechanics.md) §4.4），本文映射为职责级。
5. 正版更新/遥测/主题解锁的实现已从 `ModSecret.vb` 删除，§7.3 的更新流程为调用点推断。
