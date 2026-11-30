# PCL 整体架构分析

本文给出 Plain Craft Launcher 2（PCL）的全貌：代码分布、解决方案结构、页面栈、
数据与配置的存储位置、各子系统之间的耦合，以及移植到 Hanafubuki 扩展时的边界。
各子系统的细节见后续四份文档。

来源：`E:\PrivateData\GitRepositories\tools\PCL`，HEAD `2595a74`（Merge PR #9590，
2026-11-24）。行号以该提交为准；`PCL2/` 指 `Plain Craft Launcher 2\`，`PCLCS/`、
`MeloongCore/` 为 C# 项目。

## 1. 解决方案结构

`Plain Craft Launcher 2.sln` 含四个项目：

| 项目 | 语言 | 角色 |
| --- | --- | --- |
| `Plain Craft Launcher 2` | VB.NET + WPF | 主体：113 个 `.vb`、63 个 `.xaml`，约 5.5 万行 VB + 1.1 万行 XAML |
| `PCLCS` | C# | 跨程序集共享的纯逻辑：`McVersion`、`McInstallManifest`、`MCUtils`、`Java`、`LaunchUtils`、`Constants`、`Configs`、`Resource/{Resource,WikiEntry}` |
| `MeloongCore`（子模块） | C# | 通用基础库：`FileUtils`、`PathUtils`、`DirectoryUtils`、`StringUtils`、`CryptographyUtils`、`RegistryUtils`、`TaskUtils`、`WebUtils`、`Logger`、`Config`、`Progress`、`ValueRange`、`OneOf`、`RedoableWorker`、`RateLimitedWorker`、`MsDelta`、`ConcurrentList`；WPF 侧有 `ModernTooltipService`、`Dialogs`、`ValueConverters` |
| `MeloongCore.Wpf` | C# | MeloongCore 的 WPF 适配 |

README 说明：代码在每次 PCL 发布更新时同步一次，不实时。

## 2. 源码分布（按行数）

### 2.1 VB.NET 主项目

| 行数 | 文件 | 归属 |
| --- | --- | --- |
| 2221 | `Modules/Minecraft/ModLaunch.vb` | 启动 |
| 2176 | `Pages/PageDownload/ModDownloadLib.vb` | 下载/安装编排 |
| 2159 | `Modules/Minecraft/ModMinecraft.vb` | 实例/版本模型 |
| 1933 | `Modules/Base/ModNet.vb` | 网络层 |
| 1686 | `FormMain.xaml.vb` | 主窗口 |
| 1388 | `Modules/Minecraft/ModDownload.vb` | 版本列表/补全文件 |
| 1199 | `Pages/PageDownload/PageDownloadInstall.xaml.vb` | 安装页 |
| 1122 | `Modules/Minecraft/ModCrash.vb` | 崩溃分析 |
| 1116 | `Pages/PageLink/PageLinkMain.xaml.vb` | 联机 |
| 1022 | `Modules/ModMain.vb` | 全局模块 |
| 1001 | `Modules/Base/ModAnimation.vb` | 动画 |
| 866 | `Modules/Minecraft/ModModpack.vb` | 整合包 |
| 839 | `Pages/PageInstance/PageInstanceMod.xaml.vb` | Mod 管理 |
| 795 | `Modules/Base/ModLoader.vb` | 任务状态机 |
| 784 | `Pages/PageInstance/PageInstanceExport.xaml.vb` | 导出 |
| 754 | `Modules/Resource/ResourceProject.vb` | 资源模型 |
| 705 | `Pages/PageDownload/PageDownloadModify.vb` | 修改页 |
| 626 | `Pages/PageSetup/PageSetupUI.xaml.vb` | 设置-个性化 |
| 584 | `Modules/Minecraft/ModJava.vb` | Java |
| 570 | `Pages/PageInstance/PageInstanceSetup.xaml.vb` | 版本设置 |
| 537 | `Pages/PageInstance/MyLocalModItem.xaml.vb` | Mod 卡片 |
| 515 | `Pages/PageSetup/PageSetupLaunch.xaml.vb` | 设置-启动 |
| 495 | `Controls/MyPageRight.vb` | 页面容器 |
| 483 | `Pages/PageDownload/PageDownloadCompDetail.xaml.vb` | 资源详情 |
| 479 | `Pages/PageSetup/Settings.vb` | 设置系统 |
| 476 | `Modules/Resource/ResourceSearcher.vb` | 搜索 |
| 427 | `Modules/Resource/ResourceVersion.vb` | 资源版本 |
| 416 | `Pages/PageSelectLeft.xaml.vb` | 文件夹列表 |
| 404 | `Modules/Base/ModValidate.vb` | 校验 |
| 399 | `Modules/ModEvent.vb` | 自定义事件 |
| 394 | `Modules/Minecraft/ModWatcher.vb` | 游戏进程监视 |
| 379 | `Pages/PageLaunch/PageLaunchLeft.xaml.vb` | 启动页 |
| 377 | `Modules/Resource/LocalResourceFile.vb` | 本地 Mod 模型 |
| 343 | `Modules/Resource/LocalResourceLoaders.vb` | 本地 Mod 加载/更新检查 |
| 339 | `Controls/MyCard.vb` | 卡片 |
| 324 | `Modules/ModMusic.vb` | 背景音乐 |
| 299 | `Controls/MyTextBox.vb` | 文本框 |
| 285 | `Controls/MyDropShadow.vb` | 阴影 |
| 283 | `Pages/PageInstance/PageInstanceOverall.xaml.vb` | 实例总览 |
| 282 | `Application.xaml.vb` | 应用入口 |
| 277 | `Controls/MyLocalModItem`（同 MyLocalModItem） | |
| 253 | `Modules/Resource/LocalResourceFile` | |
| 245 | `Controls/MyLoading.xaml.vb` | 加载动画 |
| 243 | `Pages/PageDownload/Resource/PageResource.xaml.vb` | 资源搜索页 |
| 238 | `Controls/MyRadioButton.xaml.vb` | |
| 236 | `Pages/PageSelectRight.xaml.vb` | 版本卡片页 |
| 232 | `Controls/MyRadioBox.xaml.vb` | |
| 223 | `Pages/PageSpeedLeft.xaml.vb` | 任务管理 |
| 211 | `Controls/MyCheckBox.xaml.vb` | |
| 205 | `Controls/MyExtraButton.xaml.vb` | |
| 199 | `Pages/PageDownload/Resource/MyResourceItem.xaml.vb` | |
| 187 | `Controls/MySlider.xaml.vb` | |
| 177 | `Controls/MyIconButton.xaml.vb` | |
| 176 | `Modules/ModSecret.vb` | 密钥/开关 |
| 170 | `Pages/PageOther/PageOtherHelp.xaml.vb` | 帮助 |
| 167 | `Controls/MyButton.xaml.vb` | |
| 164 | `Pages/PageSetup/PageSetupLeft.xaml.vb` | |
| 160 | `Controls/MyComboBox.vb` | |
| 159 | `Modules/Base/MyBitmap.vb` | |
| 158 | `Controls/MyIconTextButton.xaml.vb` | |
| 152 | `Controls/MySliderDot.xaml.vb` | |
| 151 | `Controls/MyExtraTextButton.xaml.vb` | |
| 150 | `Pages/PageDownload/PageDownloadLeft.xaml.vb` | |
| 149 | `Pages/PageOther/PageOtherLeft.xaml.vb` | |
| 146 | `Controls/MyImage.vb` | |
| 141 | `Controls/MyHint.xaml.vb` | |
| 132 | `Pages/PageInstance/PageInstanceLeft.xaml.vb` | |
| 121 | `Modules/ThirdParty/DragHelper.vb` | |
| 119 | `My Project/MyExtensions/MyWpfExtension.vb` | |
| 118 | `Pages/PageSetup/PageSetupSystem.xaml.vb` | |
| 104 | `Controls/MyPageLeft.vb` | |
| 104 | `Pages/PageLaunch/PageLoginMs.xaml.vb` | |
| 98 | `Controls/MyMsg/MyMsgText.xaml.vb` | |
| 94 | `Controls/MyMsg/MyMsgSelect.xaml.vb` | |
| 86 | `Controls/MyMsg/MyMsgInput.xaml.vb` | |
| 83 | `Pages/PageLaunch/PageLoginAuth.xaml.vb` | |
| 79 | `Pages/PageLaunch/PageLoginAuthSkin.xaml.vb` | |
| 77 | `Pages/PageLaunch/PageLoginNide.xaml.vb` | |
| 77 | `Controls/MyTextButton.vb` | |
| 72 | `Pages/PageLaunch/PageLoginLegacy.xaml.vb` | |
| 70 | `Pages/PageSetup/SettingService.vb` | |
| 62 | `Controls/MyVirtualizingElement.vb` | |
| 59 | `Controls/MyComboBoxItem.vb` | |
| 56 | `Controls/MyMenuItem.vb` | |
| 51 | `Pages/PageLaunch/PageLoginNideSkin.xaml.vb` | |
| 51 | `Modules/Base/PclLogger.vb` | |
| 44 | `Controls/MyScrollBar.vb` | |
| 42 | `Controls/MyScrollViewer.vb` | |
| 41 | `Controls/MySearchBox.xaml.vb` | |
| 40 | `Controls/Behaviors/LazyLoadBehavior.vb` | |
| 34 | `Pages/PageOther/PageOtherHelpDetail.xaml.vb` | |
| 27 | `Pages/PageSetup/PageSetupLink.xaml.vb` | |
| 27 | `Pages/PageOther/PageOtherAbout.xaml.vb` | |
| 26 | `Pages/PageOther/PageOtherTest.xaml.vb` | |
| 20 | `Controls/Behaviors/Interfaces.vb` | |
| 16 | `Pages/PageInstance/PageInstanceModDisabled.xaml.vb` | |
| 5 | `Pages/PageSpeedRight.xaml.vb` | |
| 4 | `Modules/ModDevelop.vb` | |
| 2 | `Pages/PageDownload/Resource/PageDownload{ResourcePack,Mod,DataPack,Shader,Pack}.xaml.vb` | 子类壳 |

### 2.2 XAML

最大的几个：`PageOtherAbout.xaml`（1557）、`Application.xaml`（519，全局资源与样式）、
`PageDownloadInstall.xaml`（359）、`PageSetupUI.xaml`（346）、`Resources/Custom.xaml`（318）、
`PageInstanceExport.xaml`（314）、`PageSetupLaunch.xaml`（300）、`PageInstanceSetup.xaml`（276）、
`PageSetupSystem.xaml`（207）、`PageLinkMain.xaml`（207）、`FormMain.xaml`（184）、
`PageLaunchLeft.xaml`（156）。控件 XAML 都很小（`MyButton` 16、`MyCheckBox` 14…），
控件外观主要在 `Application.xaml` 的样式里。

### 2.3 C#

`MeloongCore/Shared/Utils/FileUtils.cs`（542）、`MeloongCore/Wpf/Controls/ModernTooltipService.cs`（382）、
`StringExtensions.cs`（379）、`EnumerableExtensions.cs`（349）、`Logger.cs`（305）、
`PCLCS/Minecraft/McVersion.cs`（298）、`PathUtils.cs`（272）、`PCLCS/Java.cs`（252）、
`Config.cs`（219）、`ValueRange.cs`（192）、`RedoableWorker.cs`（191）、`Progress.cs`（190）、
`StringUtils.cs`（186）、`CryptographyUtils.cs`（182）、`DirectoryUtils.cs`（172）、
`MathUtils.cs`（150）、`PCLCS/Minecraft/McInstallManifest.cs`（71）、`PCLCS/Constants.cs`（79）、
`PCLCS/Resource/WikiEntry.cs`（75）。

## 3. 分层

``+FormMain / Pages/*（XAML + code-behind）        ← 界面层：每个页面是 UserControl，直接调 Modules
  ↓
Modules/Minecraft/*、Modules/Resource/*          ← 业务层：McInstance、McLaunch、Dl*、ResourceSearcher、Modpack
  ↓
Modules/Base/{ModBase,ModNet,ModLoader,ModAnimation,ModValidate}、ModMain、ModEvent、ModMusic
  ↓
PCLCS（McVersion、Java、Configs、Constants）、MeloongCore（文件/路径/日志/注册表/加密）
```

没有 MVVM：页面 code-behind 直接读写静态模块（`McInstanceSelected`、`Settings`、`FrmMain`），
控件通过附加属性 `SettingService.Key` 绑定设置。全局可变状态很多（`McFolderSelected`、
`McInstanceSelected`、`PageInstanceLeft.Instance`、`PageCurrentSub`），移植时需要重新设计
为后端的显式状态。

## 4. 页面栈

`FormMain.xaml.vb:1191-1259`：

- `PageType`：`Launch`、`Download`、`Link`、`Setup`、`Other`（主页面，标题栏单选）+
  `InstanceSelect`、`TaskManager`、`InstanceSetup`、`ResourceDetail`、`HelpDetail`（副页面）。
- `PageSubType`：Download 0/2–6；Setup 0–3；Other 0–2；Instance 0–5。
- `PageStack As List(Of PageStackData)`、`PageCurrent`/`PageLast`、`PageCurrentSub`。
- `PageChange`（1370-1398）：主页面清栈、勾选标题栏单选与左侧子项；副页面只勾 InstanceSetup 子项。
- `PageBack`（1409-1415）：栈非空弹出到栈顶，否则回 Launch。
- `PageChangeActual`（1421-1520）：副页面进入时标题栏动画；子到子改 `LabTitleInner` 并调整栈；
  按 `Stack.Page` 调 `PageChangeAnim(left, right)`。

每个主页面由 `PageLeft`（左侧导航）+ `PageRight`（右侧内容）组成：

| 主页面 | 左 | 右 |
| --- | --- | --- |
| Launch | `PageLaunchLeft`（版本/账号选择、启动按钮、启动进度） | `PageLaunchRight`（自定义主页 XAML/联网/预设） |
| InstanceSelect | `PageSelectLeft`（`.minecraft` 文件夹列表、新建/添加/导入） | `PageSelectRight`（按卡片分组的版本列表） |
| Download | `PageDownloadLeft`（原版/Mod/整合包/数据包/资源包/光影） | `PageResource`（搜索与结果）/ `PageDownloadInstall`（安装）/ `PageDownloadCompDetail`（详情） |
| Link | — | `PageLinkMain`（联机；开源版强制隐藏） |
| Setup | `PageSetupLeft`（启动/联机/个性化/其他） | `PageSetupLaunch` / `PageSetupLink` / `PageSetupUI` / `PageSetupSystem` |
| Other | `PageOtherLeft`（帮助/反馈/投票/关于/测试） | `PageOtherHelp` / `PageOtherAbout` / `PageOtherTest` |
| TaskManager | `PageSpeedLeft` | `PageSpeedRight` |
| InstanceSetup | `PageInstanceLeft`（总览/设置/Mod 管理/导出/其他） | `PageInstanceOverall` / `PageInstanceSetup` / `PageInstanceMod` / `PageInstanceModDisabled` / `PageInstanceExport` |
| ResourceDetail | — | `PageDownloadCompDetail` |
| HelpDetail | — | `PageOtherHelpDetail` |

## 5. 配置与数据的位置

| 内容 | 位置 | 格式 |
| --- | --- | --- |
| 全局设置（`Sources.Normal`） | `<exe 目录>\PCL\Setup.ini` | `Key:Value` 每行 |
| 全局设置（`Sources.Registry`） | `HKCU\Software\PCLDebug` | 注册表字符串 |
| 新式配置 | `%AppData%\<AppName>\config.json` | JSON |
| 实例设置（`Sources.Instance`） | `<版本文件夹>\PCL\Setup.ini` | `Key:Value` |
| 实例新式配置 | `<版本文件夹>\PCL\config.json` | JSON |
| 版本列表缓存 | `<.minecraft>\PCL.ini`（`InstanceCache`、`CardCount/CardKey*/CardValue*`、`Version`） | INI |
| 安装清单 | `<版本文件夹>\PCL\Setup.ini` 的 `MinecraftInstallManifest` 键 | JSON 字符串 |
| 本地 Mod 缓存 | `%Temp%\PCL\Cache\LocalMod.json` | JSON，`version: 21` |
| Mod 哈希缓存 | `%Temp%\PCL\Cache\ModHash.ini` | INI |
| 皮肤缓存 | `%Temp%\PCL\Cache\Skin\` | PNG + INI |
| 临时/任务目录 | `%Temp%\PCL\TaskTemp\` | |
| HTTP 缓存 | `%Temp%\PCL\Cache\Http`（CacheCow） | |
| 版本文件夹 | `<.minecraft>\versions\<name>\`（`<name>.json`、`<name>.jar`、`<name>-natives\`） | |
| 游戏目录 | `PathIndie`（隔离时 = 版本文件夹，否则 = `.minecraft`） | |
| 日志 | `%Temp%\PCL\`、`<exe 目录>\Log1.txt` | |

## 6. 关键开关

`Modules/ModSecret.vb`：

- `RestrictMcDownload = True`（18）：开源版关闭 MC 本体下载与整合包安装链路。
  **本项目不移植这个开关**，下载链路一比一移植（用户要求）。
- `OAuthClientId`（10）、`CurseForgeAPIKey`（12）来自环境变量，开源版不含内嵌值。
  本项目同样通过环境变量或设置项提供。
- `ClsBaseUrl`（13-14）遥测地址，开源版为空。本项目不移植遥测。
- `RegFolder`（8）注册表路径。本项目不使用注册表。
- `ThemeUnlock`（68）主题解锁。本项目由 Hanafubuki 的主题系统承担。

其它开源版强制项：`ForcedSettings` 强制 `UiHiddenPageLink = True`（联机页隐藏）、
`UiHiddenSetupLink = True`。联机依赖外部二进制 EasyTier 与官方 `ServerConfig`，
开源版不可用（见 [06-pcl-instance-and-settings.md](06-pcl-instance-and-settings.md) §6）。

## 7. 子系统之间的耦合

```
ModLaunch ──→ ModMinecraft（McInstance/McVersion/PathIndie）、ModJava、ModDownload（DlClientFix）、
              ModLoader、ModNet、ModWatcher、ModCrash、Settings、Configs
ModDownload ──→ ModMinecraft（McLibNetFilesFromInstance/McAssetsFixList）、ModNet、ModLoader、
              ModJava（OptiFine/Forge 安装器）、PageSelectLeft（文件夹）
ModModpack ──→ ModDownloadLib（McInstallLoadersGet）、ResourceVersion、PageSelectLeft
ResourceSearcher ──→ ResourceProject、WikiEntry、ModNet
LocalResourceLoaders ──→ LocalResourceFile、ResourceProject/Version、PageInstanceLeft.Instance
PageInstance* ──→ McInstance、McInstanceLock、Settings、Configs、DlClientFix、McLaunchStart、
                 SelectOrDownloadJava、ModpackInstall
PageSetup* ──→ Settings、SettingService、Configs、ThemeRefresh、FormMain
FormMain ──→ 所有页面的 PageChange；WndProc；拖放（authlib-injector:/文件）
```

移植时，这些静态耦合要变成后端内部模块的显式依赖（见
[08-implementation-plan.md](08-implementation-plan.md)）。

## 8. 移植边界

**一比一移植**（功能与界面）：

- 版本扫描/解析/分类/卡片/收藏/隐藏/描述/图标（[04](04-pcl-launch-subsystem.md)、[06](06-pcl-instance-and-settings.md)）。
- Java 查找/校验/选择/下载（[04](04-pcl-launch-subsystem.md)）。
- 账号：微软（Device Code）、离线、统一通行证、Authlib-Injector，皮肤（[04](04-pcl-launch-subsystem.md)）。
- 文件补全、参数拼接、进程启动、日志监视、崩溃分析（[04](04-pcl-launch-subsystem.md)）。
- 下载：版本列表、镜像切换、多线程分段下载器、CurseForge/Modrinth 搜索与下载、
  整合包安装（含 MC 本体下载，**不带** `RestrictMcDownload` 开关）、本地 Mod 识别与更新
  （[05](05-pcl-download-subsystem.md)）。
- 实例管理、设置系统、Mod 管理、导出（[06](06-pcl-instance-and-settings.md)）。
- 设置页的全部设置项（全局 + 版本独立）。

**改为宿主能力或放弃**：

- 自绘窗口、标题栏、背景图/音乐、窗口隐藏/最小化、任务栏进度、托盘 → Hanafubuki 提供
  或不存在（[01](01-hanafubuki-extension-mechanics.md) §4.7）。
- 拖放文件到窗口 → frame 内改为 `pickFile`。
- `launcher_profiles.json`、`options.txt` 写入 → 保留（后端直接写文件）。
- Win32 窗口枚举/改标题/最大化 → 后端可用 `ctypes`，但受清洗环境影响；作为可选增强。
- 注册表（设置、GPU 偏好）→ 不移植；GPU 偏好作为可选增强（`winreg`）。
- 内存优化（`PageOtherTest.MemoryOptimize`）→ 不移植。
- 联机（EasyTier）→ 不移植（开源版不可用，依赖官方配置）。
- 遥测、赞助、主题解锁 → 不移植。
- 更新检查（PCL 自身）→ 由 Hanafubuki 的扩展更新机制承担。
