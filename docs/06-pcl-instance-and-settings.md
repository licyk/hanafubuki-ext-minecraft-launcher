# PCL 实例管理、设置系统与 Mod 管理分析

本文覆盖 PCL 的"实例"（= Minecraft 版本文件夹）相关的全部功能：实例列表与操作、
版本独立设置、总览页、Mod 管理页、导出、设置系统（两套并存的存储）、联机页。
所有结论基于实际源码；未读到实现、只能从调用点推断的地方标注 **[未验证]**。

来源：`E:\PrivateData\GitRepositories\tools\PCL`，HEAD `2595a74`。

## 0. 两套并存的设置存储

| 系统 | 定义 | 介质 | 用途 |
| --- | --- | --- | --- |
| 旧：`Settings` 类 | `Pages/PageSetup/Settings.vb:3-479` | `Setup.ini`（`Sources.Normal`，`<exe>\PCL\Setup.ini`）/ 注册表 `HKCU\Software\PCLDebug`（`Sources.Registry`）/ 每实例 `<版本>\PCL\Setup.ini`（`Sources.Instance`） | 几乎所有 UI 设置项 |
| 新：`ConfigEntry<T>`/`DynamicConfigEntry<T>` | `MeloongCore/Shared/General/Config.cs:141-215`；入口 `PCLCS/Configs.cs` | `%AppData%\<AppName>\config.json` 或 `<版本>\PCL\config.json` | 目前仅 Java 列表、`McInstallManifest`、`HintModifyInstanceWarning` |

两者都通过 `SettingService` 附加属性绑定到控件（§5.1）。这是移植时最重要的结构性事实：
PCL 的设置项分散在三个位置、两种格式，本项目需要统一成一个后端存储并**保留键名**
以便与 PCL 互通/迁移。

## 1. 实例管理

### 1.1 数据模型：实例 = `McInstance` = `versions\<name>\`

定义于 `Modules/Minecraft/ModMinecraft.vb:218-870`。没有独立的实例清单文件，列表直接枚举
`versions\` 子目录。

| 成员 | 含义 | 行 |
| --- | --- | --- |
| `PathVersion` | 版本文件夹（以 `\` 结尾） | 236 |
| `PathIndie` | 版本隔离后的游戏根目录（隔离→`PathVersion`，否则→`McFolderSelected`）；首次访问自动判定并写入 `VersionArgumentIndieV2` | 240-282 |
| `Name`、`State`（`Error/Original/Snapshot/Fool/OptiFine/Old/Forge/NeoForge/LiteLoader/Fabric`，优先级 Fabric > Forge > NeoForge > LiteLoader > OptiFine） | 284-297 |
| `Modable` | `Version.ModLoaders.Flags.Any OrElse DisplayType = API` | 316-321 |
| `Version` | `McVersion`（懒加载） | 325-345 |
| `JsonText/JsonObject/JsonVersion/InheritName` | 版本 JSON（含 HMCL `patches` 与 `inheritsFrom` 合并） | 385-556 |
| `Logo`、`IsStar`、`DisplayType`（`Star=-1, Auto=0, Hidden=1, API=2, OriginalLike=3, Rubbish=4, Fool=5, Error=6`）、`Info` | 294-308 |
| `Config` | `<PathVersion>PCL\config.json` 的新式 provider | 558, 574 |

每实例持久化文件 `<PathVersion>\PCL\Setup.ini`（`key:value` 每行）。`Load()`（630-691）写入缓存键
`State, Info, Logo, ReleaseTime, VersionFabric/OptiFine/LiteLoader/Forge/NeoForge/VanillaName/Vanilla`；
用户可改：`DisplayType, Logo, LogoCustom, CustomInfo, IsStar`。
实例级独占锁 `McInstanceLock`（872-892）：`TryAcquire(Worker, InstancePath)`。

### 1.2 全局状态

`McFolderSelected`（当前 `.minecraft` 根，setter 写 `<McFolder>\PCL.ini` 的 `Version`）、
`McInstanceSelected`（当前启动的实例）、`PageInstanceLeft.Instance`（版本设置页正在展示的实例，
`SettingService` 读写的 `Instance:=` 参数）。

### 1.3 实例列表加载 `McInstanceListLoader`（`ModMinecraft.vb:950-1030`）

1. 枚举 `versions\` 子目录名；为空则清空 `InstanceCache`。
2. 计算 `StableHash(McInstanceCacheVersion#文件夹名列表)`（`McInstanceCacheVersion = 39`）。
3. 与 `PCL.ini` 的 `InstanceCache` 相同且非强制刷新 → `InitMcInstanceListWithCache`（按 `CardCount/CardKey{i}/CardValue{i}` 重建）。
4. 否则 `InitMcInstanceListWithoutCache`：跳过空目录、`cache/BLClient/PCL`（无同名 json）、`.pclignore`；
   `New McInstance(folder).Load()`；分类到卡片（收藏 → Error → Fool → API → Old→Rubbish → 最新快照→常用 →
   其余快照→Rubbish → 每个 Drop 最新原版/OptiFine → 常用；其余 → Rubbish）；自定义 `DisplayType` 覆盖；
   卡片顺序 `Star, API, OriginalLike, Rubbish, Fool, Error, Hidden`；写回 `PCL.ini`。
5. 恢复选择：读 `PCL.ini` 的 `Version`，否则选第一个。

页面通过 `LoaderFolderRun(..., RunOnUpdated|ForceRun|UpdateOnly, MaxDepth:=1, ExtraPath:="versions\")` 触发。
任何修改实例元数据的操作都写 `InstanceCache=""` 让下次必定重算。

### 1.4 实例操作

| 操作 | 入口 | 实现 |
| --- | --- | --- |
| 新建（安装新版本） | 下载页 `PageDownloadInstall`：构造 `McInstallRequest{NewInstanceName, InstanceFolder, Components, MinecraftJson, ForgeEntry, NeoForgeEntry, FabricApi, OptiFabric, LiteLoaderEntry}` → `StartInstall` → 安装 Mod 加载器且全局未隔离时弹"版本隔离提示" → `McInstallStart` | 见 [05](05-pcl-download-subsystem.md) §8 |
| 导入整合包 | `ModpackInstall()`（拖拽或按钮） | 见 [05](05-pcl-download-subsystem.md) §4 |
| 重命名 | `PageInstanceOverall.BtnDisplayRename_Click`（`:105-126`）：锁检查 → `MyMsgBoxInput("重命名版本", 验证: ValidateFolderName(<Mc>\versions, IgnoreList=旧名))` → `Instance.Rename` | `McInstance.Rename`（`ModMinecraft.vb:814-847`）：重新读原始 JSON → `Config.Save()` → 移动文件夹 → 移动 `<old>-natives`、`<old>.jar` → 替换 `PCL\Setup.ini` 内旧路径 → 更新 `PCL.ini:Version` → 写 `json("id")=新名` 并删旧 json → `New McInstance(NewPath).Load()` |
| 删除 | `PageInstanceOverall.BtnManageDelete_Click`（`:262-298`）与 `PageSelectRight.DeleteInstance`（`:191-245`） | 锁检查 → 确认弹窗（Shift=永久；隔离时列出将被删的存档）→ `DirectoryUtils.Delete(PathVersion, 进回收站)` → 列表 ForceRun → PageBack |
| 收藏 / 改描述 / 改图标 / 改分类（隐藏） | `PageInstanceOverall` 的按钮与下拉 | 写 `IsStar`/`CustomInfo`/`Logo`+`LogoCustom`（自定义图标复制到 `<ver>\PCL\Logo.png`）/`DisplayType`（隐藏前提示 F11 可查看） |
| 导出 | `PageInstanceExport` | §1.5 |
| 补全文件 | `BtnManageCheck_Click`：`LoaderCombo("<name> 文件补全", DlClientFix(Instance, True, False))` | 见 [04](04-pcl-launch-subsystem.md) §6 |
| 导出启动脚本 | `BtnManageScript_Click`：`McLaunchStart(New McLaunchOptions With {.SaveBatch=路径, .Instance=...})` | 生成 `.bat` |

### 1.5 实例导出（`PageInstanceExport`）

**输出格式：Modrinth 整合包格式**（`.mrpack`/`.zip` 同一结构）。核心是 `modpack\modrinth.index.json`
（`xaml.vb:649-663`）：

```json
{ "game":"minecraft", "formatVersion":1, "versionId":"<整合包版本>", "name":"<整合包名称>",
  "summary":"<实例 Info>", "files":[{"path":"overrides/...","hashes":{"sha1":..,"sha512":..},"downloads":[url...],"fileSize":n}],
  "dependencies":{"minecraft":"1.x.x","forge":".."|"fabric-loader":".."|"neoforge":".."} }
```

- `overrides/` = 按规则从 `PathIndie` 复制的文件。若勾选"打包资源文件"，Mod/资源包保留在 overrides 且
  `downloads` 为空；否则从 Modrinth `version_files`(sha1) 与 CurseForge `fingerprints/432` 查询下载地址，
  **删除本地副本**只留 `files[]`。
- 两种容器：勾选"PCL 启动器程序"→ `modpack.mrpack` + `Plain Craft Launcher.exe` + 个性化内容二次压缩成 `.zip`；
  未勾选时直接 `.mrpack`。**没有 CurseForge 导出格式**。
- 选项模型 `ExportOption{Title, Description, Rules（"|" 分隔，"!" 前缀=排除）, ShowRules, DefaultChecked,
  RequireModLoader, RequireOptiFine, RequireModLoaderOrOptiFine}`。XAML 中的静态选项（`xaml:48-262`）：
  游戏本体（固定）、本体设置（`options.txt`、`configureddefaults/`）、本体个人信息、OptiFine 设置、Mod（含子项：
  已禁用的 Mod、整合包重要数据、Mod 设置、TaCZ、沉浸画、已绘制地图、JEI/EMI/帕秋莉个人信息）、
  资源包（子项动态生成）、光影包、截图、结构、录像回放、存档（子项 = 每个非空存档）、协议、服务器列表、
  版本文件夹中的 Java、PCL 启动器程序 + 个性化内容。规则列表很长，移植时需原样照搬。
- 高级选项：打包资源文件（`DontCheckHostedAssets`）、仅从 Modrinth 下载（`ModrinthUploadMode`，互斥）、
  读取/保存配置（`export_config.txt` 三段：INI 段 / 规则段 / 追加内容段）。
- 可见性判定（`RefreshAllOptionsUI :96-165`）：枚举 `PathIndie` 下至多两级条目，对每个选项用 `Like` 匹配。
- 导出流程（`StartExport :420-700`）：4 个 `LoaderTask`——（非 Release 且含 PCL）下载正式版 PCL；
  "复制导出内容"（递归 `PathIndie`，按 `AllRules` 顺序应用 `!` 取反，后者覆盖前者）；
  "联网获取文件信息"（两线程并行 POST Modrinth `version_files` 与 CurseForge `fingerprints/432`，失败弹"继续/取消"）；
  "生成压缩包"（写 `modrinth.index.json`，删除已建立映射的本地文件，`CreateZipFromDirectory`）。

## 2. 版本独立设置页 `PageInstanceSetup`

顶部蓝条"这些设置只对该游戏版本生效"。绝大多数控件带 `SettingService.Key="VersionXxx"`，改动即写
`<ver>\PCL\Setup.ini`。

| 分组 | 项 | 键 | 类型/默认 | 备注 |
| --- | --- | --- | --- | --- |
| 启动选项 | 版本隔离 | `VersionArgumentIndieV2` | Boolean / False | 切换前弹红色警告（需手动迁移文件） |
| | 游戏窗口标题 | `VersionArgumentTitle` | String / "" | 空=跟随全局；支持替换标记 |
| | 自定义信息 | `VersionArgumentInfo` | String / "" | 禁止引号 |
| | Java | `VersionArgumentJavaV2` | Integer / 0 | 0 自动 / 1 指定版本 / 2 版本文件夹内 / 3 指定 |
| | Java 版本区间 | `VersionArgumentJavaRange` | String / "" | 仅模式 1；自动填 `GetJavaRequirement` |
| | 指定 Java | `Configs.JavaForced`（新系统） | `null` | 写 `<ver>\PCL\config.json` |
| 内存 | 内存类型 / 自定义 / 启动前优化 | `VersionRamType`(2) / `VersionRamCustom`(15) / `VersionRamOptimize`(0) | | 换算见 [04](04-pcl-launch-subsystem.md) §4 |
| 服务器 | 登录方式 | `VersionServerLogin` | Integer / 0 | 0 正版或离线 / 1 仅正版 / 2 仅离线 / 3 统一通行证 / 4 Authlib |
| | 服务器 ID / 认证服务器 / 注册链接 / 服务器名称 / 自动进入 | `VersionServerNide`(32 位) / `VersionServerAuthServer` / `VersionServerAuthRegister` / `VersionServerAuthName` / `VersionServerEnter` | String | "设置为 LittleSkin"按钮覆盖前三项 |
| 高级 | JVM 参数 / 游戏参数 / 内存管理 / 启动前命令 / 等待命令 / 禁止更新 Mod / 关闭文件校验 / 禁用 JLW / 禁用 LUA | `VersionAdvanceJvm` / `VersionAdvanceGame` / `VersionAdvanceGC` / `VersionAdvanceRun` / `VersionAdvanceRunWait` / `VersionAdvanceDisableModUpdate` / `VersionAdvanceAssetsV2` / `VersionAdvanceDisableJLW` / `VersionAdvanceDisableLUA` | | 注意 GC 数值与全局页不同 |

Java 预览（`_UpdateJavaRelatedUi :389-435`）：异步给出"将会使用：…"/"没有可供该版本使用的 Java，PCL 会在启动游戏时自动下载"/
"版本文件夹中没有发现任何 Java"。初始化（`Reset :86-105`）：删除本页所有键并重置。

## 3. 实例总览页 `PageInstanceOverall`

顶部实例卡片（`Instance.ToListItem()`：版本名、描述、Logo）+ 三张卡片：

| 卡片 | 控件 |
| --- | --- |
| 个性化 | 图标下拉（自动/自定义.../圆石/命令方块/金块/草方块/土径/铁砧/红石块/红石灯开/关/鸡蛋/布料/狐狸）；分类下拉（自动/隐藏/可安装 Mod/常规/不常用/愚人节）；修改版本名/描述、收藏 |
| 快捷方式 | 版本文件夹 / 存档文件夹 / Mod 文件夹（仅 `Modable`）/ 截图文件夹 |
| 高级管理 | 导出启动脚本 / 补全文件 / 删除版本（红色） |

没有"资源包""服务器"快捷按钮，也没有实例背景图。

## 4. Mod 管理页 `PageInstanceMod`

### 4.1 列表加载（`Modules/Resource/LocalResourceLoaders.vb`）

- 入口 `LoaderRun` → `LoaderFolderRun(LocalResourceLoader, PathIndie & "mods\", ...)`。
- `LocalResourceFileLoad`（`:5-99`）：等待同文件夹的更新任务；递归枚举；仅 `.jar/.zip/.litemod`（可带 `.disabled/.old`）；
  子目录仅当 Forge 且 MC 主版本 <13 且子目录名 == `1.<major>.<build>` 时加载；读缓存 `LocalMod.json`（`version: 21`）；
  同名启用/禁用重复时保留启用的；按文件名排序；然后启动 `LocalResourceOnlineLoader`。
- `LocalResourceOnlineLoad`（`:102-335`）：Modrinth 与 CurseForge 两线程并发匹配（见 [05](05-pcl-download-subsystem.md) §7）。
- **不读 jar 元数据**：`Display/Description/Version` 默认是文件名；真实信息全部来自 Modrinth/CurseForge 匹配。
  移植时可保留此行为，并补充 `fabric.mod.json`/`META-INF/mods.toml`/`mcmod.info`/`quilt.mod.json` 解析作为离线回退（增强）。

### 4.2 UI 与操作

- 筛选：全部/启用/禁用/可更新（带计数）。搜索：带权重的 `SearchSource`（Display 1、文件名 1、版本 0.2、描述 0.4、
  RawName/TranslatedName 1、Project.Description 0.4、Tags 0.2）→ `Search(..., MaxBlurCount:=6, MinBlurSimilarity:=0.35)`。
- 多选：Ctrl+A、滑动勾选、底部 `CardSelect`（已选 N 个 + 更新/启用/禁用/删除/取消）。
- 启用/禁用 `EDMods`：重命名加 `.old`（若已存在 `.old`）或 `.disabled`；启用改回；目标冲突时弹窗；文件被占用时提示关闭游戏。
- 删除 `DeleteMods`：Shift=永久，否则回收站；同时删同名启用/禁用副本；无确认弹窗。
- 更新检查：进入页面/`RunOnUpdated` 时自动；"刷新"清缓存强制重载。
- 更新 `UpdateMods`：首次或 ≥15 个时弹警告；计算新文件名；下载到临时目录；"替换旧版 Mod 文件"。
- 从文件安装 `InstallMods`：接受 jar/litemod/disabled/old；复制到 `PathIndie\mods\`。
- 详情 `Info_Click`：有 `Project` → 跳资源详情页；否则弹窗 + "百科搜索"。
- 卡片 `MyLocalModItem`：34×34 Logo、标题（禁用时删除线）、副标题（版本）、更新按钮（弹"是否要更新"三选）、
  描述、标签；禁用角标；勾选动画；标题三级压缩自适应。
- `PageInstanceModDisabled`：`Modable=False` 时替换"Mod 管理"项（"该版本不可使用 Mod" + 转到下载页面/版本选择）。

## 5. 设置系统

### 5.1 `SettingService.vb`（81 行）

两个 WPF 附加依赖属性 `Key`（String）与 `Value`（单选/复选写入的值）；
`ResetSettings(Target)` 递归逻辑树对每个带 `Key` 的控件 `Settings.Reset`；
`RefreshSettings(Target)` 递归 `Settings.Get` 后调 `ISettingControl.RefreshSetting`；
`SaveSetting(sender)`：`AniControlEnabled <> 0` 时忽略；控件实现 `ISettingControl.GetCurrentSetting()`，
返回 Nothing 则不写；`Settings.Set(Key, value, Instance)`。

### 5.2 `Settings.vb`（479 行）

- `Entries: Dictionary(Of String, Setting)`（5-204）：全部设置项的声明式清单。
- `Setting{Key, Encrypted, DefaultValue, Source, Type, OnChanged}`；`ValueCache` 按实例路径分桶；
  `Save(Instance)`：加密项用 DES（key=`"PCL"+Identify` 稳定哈希前 8 位，IV `95168702`）。
- `Sources`：`Normal`（`Setup.ini`）/ `Registry` / `Instance`。
- API：`[Set]`（值相同不写；先 Save 再触发 `OnChanged`）、`SetSafe/GetSafe`、`[Get]`（缓存优先；
  `ForcedSettings` 强制 `UiHiddenPageLink=True, UiHiddenSetupLink=True`——联机页在开源版被强制隐藏）、
  `[Get](Of T)`、`Reset`、`GetDefault`、`HasSaved`。

### 5.3 持久化位置与格式

| 来源 | 位置 | 格式 |
| --- | --- | --- |
| `Normal` | `<exe>\PCL\Setup.ini` | `Key:Value` 每行（按第一个 `:` 切分，重复键后者覆盖，无节、无转义，换行被剥离） |
| `Registry` | `HKCU\Software\PCLDebug` | 字符串 |
| `Instance` | `<Instance.PathVersion>PCL\Setup.ini` | 同 `Normal` |
| 新系统 | `%AppData%\<AppName>\config.json` 与 `<ver>\PCL\config.json` | JSON，500ms 限流原子写；`encrypted` 未实现 |

其它：`<Mc>\PCL.ini`（`Version`、`InstanceCache`、`CardCount/CardKey*/CardValue*`）、`%Temp%\PCL\Cache\LocalMod.json`、
`Cache\ModHash.ini`、`Help\`、`TaskTemp\`。

### 5.4 `PageSetupLeft` 导航

4 个单选：启动(0) / 联机(1) / 个性化(2) / 其他(3)，每项带"初始化本页设置"；子页面按 `PageSubType`
（`SetupLaunch=0, SetupLink=1, SetupUI=2, SetupSystem=3`）。联机项被强制隐藏。

### 5.5 各页设置项

**PageSetupLaunch**：默认版本隔离 `LaunchArgumentIndieV2`(4：0 关 / 1 可装 Mod / 2 非正式版 / 3 两者 / 4 全部)、
窗口标题、自定义信息、启动器可见性 `LaunchArgumentVisible`(5：1 立即关闭 / 2 隐藏后自动关闭 / 3 隐藏后重新打开 / 4 最小化 / 5 不变)、
进程优先级、窗口大小 `LaunchArgumentWindowType`(1：0 全屏 / 1 默认 / 2 与启动器一致 / 3 自定义 / 4 最大化) + 宽高(854/480)、
内存类型 `LaunchRamType`(0) / 自定义(15) / 启动前内存优化、离线皮肤（`LaunchSkinType` 0 随机 / 1 Steve / 2 Alex / 3 正版 / 4 自定义、
`LaunchSkinID`、`LaunchSkinSlim`、更改/重置/保存皮肤）、高级（`LaunchAdvanceJvm`、`LaunchAdvanceGame`、
`LaunchAdvanceRun`/`RunWait`、Java 列表（新系统）、`LaunchAdvanceGC`(4：0 ZGC / 1 分代 ZGC / 2 G1 / 3 不指定 / 4 调优 G1)、
禁用 JLW / LUA / 高性能显卡（注册表）/ 验证 SSL）、"版本独立设置"按钮。

**PageSetupUI**：透明度 `UiLauncherTransparent`(600)、自定义主题色 `UiLauncherHue/Sat/Delta/Light`、主题 `UiLauncherTheme`(0~14)、
Logo、隐藏邮箱、背景图片（`UiBackgroundSuit`、`Opacity`、`Blur`、`Colorful`；打开/随机/清空 `PCL\Pictures\`）、
背景音乐（`UiMusicVolume/Random/Auto/Start/Stop`；`PCL\Musics\`）、标题栏 Logo（`UiLogoType`、文本、图片）、
主页（`UiCustomType` 0 空白 / 1 本地 XAML / 2 联网 / 3 预设；`UiCustomPreset`、`UiCustomNet`）、
功能隐藏（`UiHiddenPage*`、`UiHiddenSetup*`、`UiHiddenOther*`、`UiHiddenFunction*`）。
**本项目不移植**：主题色/透明度/背景图/背景音乐/标题栏/主页（由 Hanafubuki 承担）；功能隐藏可简化为"显示哪些页面"的开关。

**PageSetupSystem**：下载源 `ToolDownloadSource`(1) / `ToolDownloadVersion`(1)、线程 `ToolDownloadThread`(63)、
限速 `ToolDownloadSpeed`(42)、社区资源 `ToolDownloadMod`(2) / `ToolDownloadTranslateV2`(1) / `ToolModLocalNameStyle`(0)、
辅助功能 `ToolUpdateRelease/Snapshot`(F)、`ToolHelpChinese`(T)、启动器更新 `SystemSystemUpdate`、活动、缓存目录、遥测、
检查更新、导出/导入设置（"尚在开发中"）、识别码、调试选项。

**PageSetupLink**：`LinkLatencyMode`、`LinkCustomPeer`（联机，不移植）。

### 5.6 无 UI 的键

`Identify`、`WindowHeight/Width`、`Hint*`（一次性提示标记）、`SystemEulaVersion/Count/LaunchCount/...`、
`Cache*`（OAuth/MS/Nide/Auth 令牌，加密）、`Login*`、`LaunchFolderSelect/LaunchFolders`、`ToolUpdate*Last`、
`UiLauncherThemeHide`、`VersionArgumentIndie`（旧）、`VersionAdvanceAssets`（旧）等。

## 6. 联机页 `PageLinkMain`（不移植）

开源版强制隐藏，且 `InitConfig` 在 `VersionBranchMain <> "Official"` 时抛"开源版无法联网获取配置"。
依赖外部二进制 EasyTier（`联机模块.exe`）、官方 `ServerConfig`、Windows 进程/端口/UDP 广播；
当前源码中 CLI 查询被注释（`vb:897`），"延迟/人数/NAT"实际不可用。
外部服务：`uptime.easytier.cn/api/nodes`、`easytier.meloong.com`。**本项目不移植联机功能**，设置页也不保留相关项。

## 7. 耦合点

`Settings.Get/Set/Reset`（全部页面）、`WriteIni/ReadIni`、`RegistryUtils`、`JsonConfigProvider`、
`LoaderTask/LoaderCombo/LoaderDownload/LoaderTaskbarAdd`、`LoaderFolderRun`、`McInstanceLock`、
`McInstanceListLoader/McInstanceSelected/McFolderSelected`、`McLaunchStart`、`DlClientFix`、
`SelectOrDownloadJava/GetJavaRequirement`、`ShouldIgnoreFileCheck`、`ModpackInstall`、`McInstallStart`、
`DlModRequest`、`ResourceProject/ResourceVersion`、`MyMsgBox*`、`ArgumentReplace`、`FrmMain.PageChange`、
`OpenExplorer/OpenWebsite/ClipboardSet`、`ThemeRefresh`。

## 8. 移植要点

### 8.1 数据模型

- 实例 = `versions/<name>/` 目录，无清单文件。Python 模型 `McInstance{path_version, name, state, display_type,
  is_star, logo, info, version, config}`；`path_indie` 作为带缓存的属性（首次计算并持久化，逻辑照搬 `ModMinecraft.vb:242-280`）。
- 列表缓存沿用"`versions/` 子目录名列表哈希 → 缓存命中"策略，但改为 JSON（`instances.json`）而非 `PCL.ini` 的 `CardKey*/CardValue*`。
- 分类算法（`InitMcInstanceListWithoutCache`）需 1:1 移植以保持卡片一致。

### 8.2 设置系统

- 统一成**一个 JSON 存储**（`settings.json` 全局 + `versions/<n>/PCL/config.json` 实例），提供
  `get/set/reset/has_saved(key, instance=None)` 与 `on_changed` 事件；**键名保持不变**。
- 注册表项改为 JSON；Windows 上做一次 `winreg` 导入迁移（可选）。DES 加密令牌：用 `pycryptodome` 复刻以读取旧值（可选），
  新令牌用 `credentials.set`。
- `SettingService` 对应 Vue 的 `useSetting(key, instance?)` composable；页面级 `resetPage()` 遍历本页声明的键。
  下拉的"按索引存整数"语义要显式建模（与 PCL 存储的整数值对齐）。
- `ForcedSettings`（强制隐藏联机）与 `HiddenForceShow`（F12）在权限/策略层复刻——联机不移植，所以只需隐藏。

### 8.3 实例操作

- 重命名/删除/改图标/收藏/描述：改文件系统 + 改设置 + 让列表缓存失效。Python 用 `shutil`/`send2trash`；
  重命名需同步 `-natives`、`.jar`、json `id`、设置内路径、`PCL.ini:Version`。
- 删除确认文案需列出受影响存档：后端提供 `preview_delete(instance)` 返回 `affects_indie_files` 与存档列表。
- `McInstanceLock` → 后端路径集合锁；前端所有按钮先查 `is_locked`。
- 导出：核心是 Modrinth `modrinth.index.json` 生成 + 规则引擎。规则是 VB `Like` 通配（`* ? []`，`!` 反选，顺序覆盖，
  `/`→`\`），Python 需实现同语义匹配器。联网查 Modrinth（sha1）与 CurseForge（MurmurHash2，需 API key）两路。
  "打包 PCL 本体"在 Hanafubuki 语境下**去掉**（没有可打包的 exe）。

### 8.4 Mod 管理

- 扫描规则简单；启用/禁用 = 改扩展名；删除 = 回收站（`send2trash`）。
- 哈希算法需精确复刻：CurseForge MurmurHash2 过滤 `\t\n\r `、种子 1、无符号 32 位溢出。
- 更新检查与下载规则见 [05](05-pcl-download-subsystem.md) §7。
- 前端：虚拟滚动列表 + 多选 + 四筛选计数 + 模糊搜索。

### 8.5 WPF/Windows 特有

| API | 替代 |
| --- | --- |
| `DependencyProperty.RegisterAttached`（SettingService） | Vue composable/props |
| `LogicalTreeHelper.GetChildren` 递归 | 显式键列表 |
| `ComponentDispatcher.PushModal` + `Dispatcher.PushFrame`（同步弹窗） | Vue 异步对话框 `await confirm()` |
| `DispatcherTimer`、`RunInUi*` | asyncio / 前端 `nextTick` |
| `My.Computer.Info`、`Keyboard.ShiftKeyDown` | `psutil`、前端键盘事件 |
| `Microsoft.Win32.Registry` | JSON / `winreg`（仅 Windows，迁移用） |
| `DESCryptoServiceProvider` | `pycryptodome`（迁移用） |
| `pack://application:,,,/images/…` | 前端静态资源（方块图标需随包分发） |
| `Dialogs.SelectFile/SaveFile` | `pickFile` |
| `OpenExplorer` | 后端 `os.startfile`/`xdg-open` |
| `ClipboardSet` | Clipboard API |
| `LazyLoadBehavior` | 虚拟列表 |

### 8.6 建议的移植顺序

1. 设置系统（统一 JSON + 键名兼容）。
2. 实例模型 + 列表加载/分类 + 重命名/删除/收藏/描述/图标。
3. Mod 扫描/启停/删除 + Modrinth/CurseForge 哈希匹配。
4. 导出（Modrinth 格式 + 规则引擎）。
5. 版本设置页的 Java 选择（依赖 Java 子系统）。
