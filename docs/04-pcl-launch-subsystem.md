# PCL 启动子系统分析

启动子系统负责从"用户点击启动游戏"到"游戏窗口出现并被持续监视"的完整链路：
版本发现与解析、Java 发现与选择、账号登录、文件补全、参数拼接、进程启动、
日志监视、崩溃分析。移植时它是后端最大的一块。

来源：`E:\PrivateData\GitRepositories\tools\PCL`，HEAD `2595a74`。`PCL2/` 指
`Plain Craft Launcher 2\`。标注 **[推断]** 表示由代码逻辑推断、**[未确认]** 表示
未能从当前读取的文件中确认。

## 0. 文件清单

| 层次 | 文件 | 行数 | 角色 |
| --- | --- | --- | --- |
| 数据模型（C#） | `PCLCS/Minecraft/McVersion.cs` | 298 | 版本号解析与比较 |
| | `PCLCS/Minecraft/McInstallManifest.cs` | 71 | 安装清单 |
| | `PCLCS/Minecraft/MCUtils.cs` | 47 | 版本串比较 |
| | `PCLCS/Java.cs` | 252 | `Java` 实体 + `JavaUtils` 搜索/校验/排序 |
| | `PCLCS/Launch/LaunchUtils.cs` | 30 | 内嵌补丁 jar 释放 |
| 业务核心（VB） | `Modules/Minecraft/ModLaunch.vb` | 2221 | 启动总控 + 登录 + 参数 + 进程 |
| | `Modules/Minecraft/ModJava.vb` | 584 | Java 需求推断与选取/下载 |
| | `Modules/Minecraft/ModMinecraft.vb` | 2159 | `McInstance`、版本扫描、libraries、assets、皮肤 |
| | `Modules/Minecraft/ModWatcher.vb` | 394 | 游戏进程/窗口/日志监视 |
| | `Modules/Minecraft/ModCrash.vb` | 1122 | 崩溃分析器 |
| | `Modules/Minecraft/ModDownload.vb` | 1388 | `DlClientFix` 补全文件 |
| | `Modules/Base/ModLoader.vb` | 795 | `LoaderTask`/`LoaderCombo` 状态机 |
| 页面 | `Pages/PageLaunch/*` | — | 启动页、登录子页、皮肤控件、MS 登录弹窗 |
| | `Pages/PageSelectLeft/Right.xaml.vb` | 416 / 236 | 文件夹列表 + 版本卡片 |
| | `Pages/PageSpeedLeft/Right.xaml.vb` | 223 / 5 | 任务管理 |
| | `Pages/PageSetup/PageSetupLaunch.xaml.vb` | 515 | 启动设置 |
| | `FormMain.xaml.vb` | — | 页面栈、窗口显隐、快捷键 |

## 1. 数据模型

### 1.1 `McVersion`（`PCLCS/Minecraft/McVersion.cs`）

| 字段 | 含义 | 行 |
| --- | --- | --- |
| `VanillaName` | 原版版本名，setter 同步刷新 `Vanilla` | 12-19 |
| `Vanilla` | 可比较三段式；`1.20.1` → `20.0.1`（旧格式次版本挪到主版本），无法解析 → `9999.0.0` | 20-24 |
| `Reliable` | 版本号是否来自可靠依据 | 25-26 |
| `Valid` | `Vanilla.Major < 1000` | 27-28 |
| `Drop` | 比较用序数：`26.3.2`→263，`1.21.5`→210，无效→209 | 29-30 |
| `ModLoaders` / `ModLoaderVersions` | 各 Loader 版本（Flags / 字典） | 31-34 |
| `OptiFine`、`OptiFineAsMod`、`OptiFineCode` | OptiFine 版本与可比较序数 | 35-64 |
| `ReleaseTime` | 发布时间 | 39-40 |
| `IsFool` / `IsSnapshot` | 愚人节 / 快照、预发布、实验版 | 41-44 |
| `ForgelikeCode` | Forge/NeoForge 可比较序数 | 65-85 |

三个构造函数：仅版本名（92-97）、从安装清单（102-105）、核心解析器
`McVersion(instanceName, JObject json, JObject? jarVersionJson)`（113-152）。

**`GetVanillaName` 的优先级链**（154-210，移植时最需精确复刻）：

1. `releaseTime.Year ∈ (2000, 2013)` → `"Old"`
2. `type == "pending"` → `"pending"`
3. `json.clientVersion`（PCL 下载时写入）
4. `json.patches[]` 中 `id=="game"` 的 `version`（HMCL 格式）
5. `arguments.game` 中 `--fml.mcVersion` 的后继值
6. `inheritsFrom`，但若存在 `jar` 则优先 `jar`（LiteLoader）
7. `downloads` 中 `launcher.mojang.com/mc/game/` 后的段
8. `libraries` 中 Forge/fmlloader/OptiFine/fabric-intermediary 的 Maven 坐标版本
9. `json.jar`
10. jar 内 `version.json` 的 `name`，`"1.20 Snapshot 1"` 转为 `1.20-snapshot-1`
11. 以上都失败：`reliable = false`，从 `json.id` 正则提取
12. 再失败：从文件夹名提取
13. 最后：移除 `libraries` 后全文正则

静态工具：`IsStandardFormat`（237-242）、`VersionToDrop`（247-251）、
`DropToVersion`（256-261）、`NameToVersion`（269-297，含愚人节版本映射表）。

### 1.2 `McInstallManifest`（`PCLCS/Minecraft/McInstallManifest.cs`）

```text
McInstallManifest(SchemaVersion, McComponents Components, LastModifiedUtc, ManagedFiles)
ManagedFile(RelativePath[小写], Sha1, LastWriteTimeUtc, Component?/* null=整合包管理 */)
McComponents(MinecraftVersion, Dictionary<ModLoaders,string> ModLoaderVersions,
             OptiFineEntry?, FabricApiVersion?, OptiFabricVersion?)
```

`RefreshModComponents(gameFolder)`（14-31）按 `LastWriteTimeUtc` 检测以 Mod 形式安装的
OptiFine/Fabric API/OptiFabric 是否被删改。存储于版本 `PCL\Setup.ini` 的
`MinecraftInstallManifest` 键。

### 1.3 `Java` 与 `JavaUtils`（`PCLCS/Java.cs`）

| 成员 | 含义 |
| --- | --- |
| `Folder` / `JavaExePath` | `java.exe` 所在文件夹 / 可执行文件 |
| `Version` | `Version?`，`Major` 保证为主版本号 |
| `FileEncodingName` / `NativeEncodingName` | 从 `file.encoding` / `native.encoding` 读取 |
| `CheckAsync()` | 执行 `java -XshowSettings:properties -version`（15 s），解析 `version "..."`，拒绝 32 位、`/lib/ext exists`、`a fatal error`、`error: `（34-77） |
| `JavaUtils.CandidateFolders`（136-168） | 约 20 个固定路径：`.minecraft\runtime\`、`.hmcl\java\`、ATLauncher、ModrinthApp、PrismLauncher、CurseForge、`.jdks`、`.sdkman`、FTB AppX、官启、`ProgramFiles\Java`、Adoptium、Corretto、Zulu、`Microsoft\jdk-*`、`JDK_HOME`、`JAVA_HOME` |
| `SearchFoldersAsync`（194-248） | 4 路并行枚举 `java.exe`；排除重解析点但豁免 `.minecraft\runtime\`；排除 `java8path_target_`、`javapath_target_`、`javatmp`、`system32` |
| `SortAsync`（116-129） | 先按是否在候选目录内，再按 `|Major - 21|` 升序 |
| `RefreshListAsync`（174-189） | 新发现排前 + 旧列表保留 → 去重 → 剔除 `JavaRemovedList` → 写 `Configs.JavaList` |

### 1.4 运行期对象（`ModLaunch.vb`）

`McLaunchOptions{ServerIp, SaveBatch, Instance, ExtraGameArgs}`（6-26）、
`McLaunchLoader`（87）、`McLaunchLoaderReal`（88，`LoaderCombo` 10 个子任务）、
`McLaunchProcess`/`McLaunchWatcher`（89-90）、`McLoginType{Legacy=0, Nide=2, Auth=3, Ms=5}`（296-301）、
`McLoginData` 及子类（304-390）、`McLoginResult{Name, Uuid, AccessToken, Type, ClientToken, ProfileJson}`（393-403）。

## 2. 版本扫描与解析（`ModMinecraft.vb`）

| 功能 | 做什么 | 行 |
| --- | --- | --- |
| MC 文件夹列表 | 扫描 PCL 所在目录及子目录（含 `versions\` 或名为 `.minecraft`）、`%APPDATA%\.minecraft\`、设置 `LaunchFolders`（`名称>路径\|...`）；无可用则创建 | 57-141 |
| `launcher_profiles.json` | 不存在则写入含 PCL profile 与固定 clientToken 的 JSON（GB18030） | 146-168 |
| 版本列表加载（带缓存） | 枚举 `versions\` 子目录名，与 `PCL.ini` 的 `InstanceCache` 哈希比较 | 950-1027 |
| 全量扫描 | 跳过空文件夹、`cache`/`BLClient`/`PCL`（无同名 json）、`.pclignore` | 1137-1171 |
| 版本 JSON 定位 | 优先 `versions\<name>\<name>.json`，否则枚举 `*.json` 找含 `mainClass/type/id` 的 | 357-381 |
| HMCL `patches` 合并 | 按 `priority` 排序后逐个 `Merge`，改 `id`，删 `inheritsFrom` | 427-456 |
| `inheritsFrom` 链合并 | 循环向上合并；**libraries 子版本在前父版本在后**（#5978） | 457-485 |
| jar 内 `version.json` | 打开 `<name>.jar` 读 `version.json` | 514-535 |
| 版本检查 | 文件夹存在 → `mainClass` 存在 → 版本号非空 → 继承版本 json 存在 | 580-626 |
| 版本分类 | `Unknown→Error`、`Old`、`Fool`、`Snapshot`、`OptiFine`、`LiteLoader`、`Fabric`、`Forge`、`NeoForge`（后者覆盖前者） | 634-664 |
| 版本描述 | "正式版/快照版/预发布版/发布候选/实验性快照/远古版本/愚人节版本 + Loader 信息" | 728-781 |
| 卡片分类与排序 | 收藏 / Error / Fool / API / Old→不常用 / 最新快照→常用 / 每个 Drop 最新原版与 OptiFine→常用；卡内按发布时间→加载器→组件版本→名称 | 1175-1312 |
| 版本重命名 | 移动文件夹、`<old>-natives`、`<old>.jar`，替换 Setup.ini 内路径，改 json `id` | 814-851 |
| 版本独占锁 | `ConcurrentDictionary<path, IWorker>`，`TryAcquire/IsLocked/IsAnyLocked` | 872-896 |

## 3. Java（`ModJava.vb`）

| 功能 | 做什么 | 行 |
| --- | --- | --- |
| 初始化 | 从旧键迁移到 `Configs.JavaList`；为空则触发搜索 | 7-47 |
| 搜索 | `RedoableWorker` 包装 `JavaUtils.RefreshListAsync` | 52-65 |
| 手动导入/移除/搜索 | 文件对话框选 `java.exe` → `CheckAsync` → 插入列表顶部；移除记入 `JavaRemovedList` | 70-118 |
| 推断需求 `GetJavaRequirement` | 返回 `ValueRange(Of Version)` 与推荐组件名。约束链：版本设置强制范围 → 原版按版本/发布时间（1.20.5+≥21、1.18pre2+≥17、1.17+≥16、1.12+≥8、1.5.2-<9）→ Mojang `javaVersion.majorVersion`≥22 → OptiFine → Forge（十余条）→ NeoForge → Fabric（Loader<0.17 时 <25）→ LiteLoader <9 → Nide 登录 ≥8u141 | 128-273 |
| 选取 `SelectOrDownloadJava` | `VersionArgumentJavaV2`：2=版本文件夹内 Java；3=`Configs.JavaForced`；其他=按范围遍历 `JavaList` → 加锁重搜 → 从 Mojang `all.json` 选组件 → 自动下载 → 再选 | 280-472 |
| Mojang Java 清单 | `windows-x64` 下每项 `version.name`，支持 `12`、`8u51-...`、`17.0.8.1`、`21.0.7` | 376-406 |
| Java 下载 | 拉取 manifest，下载到 `.minecraft\runtime\<component>\`，失败/取消清理目录 | 545-580 |

## 4. 内存设置

| 功能 | 做什么 | 行 |
| --- | --- | --- |
| 自动内存 `GetRam` | `LaunchRamType=0`：按 Mod 数得四档目标，分四阶段按 100%/70%/40%/15% 分配可用内存 | `PageSetupLaunch.xaml.vb:273-348` |
| 手动内存 | `LaunchRamCustom` 滑块值分段映射到 GB | 335-345 |
| 启动时内存优化 | `VersionRamOptimize` 开启则插入"内存优化"子任务（`PageOtherTest.MemoryOptimize`，开源版桩） | `ModLaunch.vb:134-145, 212-228` |

## 5. 参数拼接（`ModLaunch.vb`）

| 功能 | 做什么 | 行 |
| --- | --- | --- |
| 新版 JVM 参数 | `arguments.jvm` 数组：字符串直取；对象需通过 `rules` 且有 `value`；沿 `inheritsFrom` 向上合并 | 1225-1254 |
| 旧版 JVM 参数 | 固定 `-XX:HeapDumpPath`、`-Djava.library.path=${natives_directory}`、`-cp ${classpath}` | 1256-1261 |
| 自定义 JVM 参数 | `VersionAdvanceJvm` 为空则用 `LaunchAdvanceJvm`（默认含 `-XX:-OmitStackTraceInFastThrow -Djdk.lang.Process.allowAmbiguousCommands=True -Dfml.ignoreInvalidMinecraftCertificates=True -Dfml.ignorePatchDiscrepancies=True`） | 1264-1266 |
| GC 策略 | `LaunchAdvanceGC`/`VersionAdvanceGC`：0 ZGC/1 分代 ZGC/2 G1/3 不指定/4 优化 G1；Java≥24 加 `UseCompactObjectHeaders`；Win10 1809 以下强制 G1 | 1325-1366 |
| `-Xmx` | `Floor(GetRam*1024)m` | 1317-1318 |
| Log4j 防御 | `-Dlog4j2.formatMsgNoLookups=true` | 1373 |
| 编码参数 | Java≥18 用 `native.encoding` 并加 `-Dfile.encoding=COMPAT`；<18 用 `file.encoding`；GBK→GB18030 | 1376-1393 |
| JLW（Java Wrapper） | 非 GBK 环境默认启用；自定义参数含 `-javaagent` 则禁用；`-jar JavaWrapper.jar` **必须放最后** | 1292-1305, 1396-1398 |
| LUA（LWJGL Unsafe Agent） | libraries 含 `org.lwjgl:lwjgl:3.4.1` 时加 `-javaagent:LwjglUnsafeAgent.jar` | 1308-1312 |
| 游戏参数（旧/新） | `minecraftArguments` 字符串 / `arguments.game`，总是追加 `--height --width` | 1409-1444 |
| 自定义游戏参数 | `VersionAdvanceGame` / `LaunchAdvanceGame` | 1447-1450 |
| OptiFineForgeTweaker 修正 | Forge/LiteLoader + OptiFine 时改 `--tweakClass` 并**回写版本 JSON** | 1453-1470 |
| 全屏 / 自动进服 | `--fullscreen`；`--quickPlayMultiplayer`（2023-04-04 后）或 `--server/--port` | 1479-1500 |
| 参数分割/去重 | `SplitJavaArguments`、`DeduplicateJavaArguments`（游戏参数后者覆盖前者，JVM 参数完全相同才丢弃） | 1584-1655 |
| 占位符替换 | `${classpath_separator}`、`${natives_directory}`、`${library_directory}`、`${pure_directory}`（PCL 自定义，延后替换）、`${launcher_name}`、`${version_name}`、`${game_directory}`、`${assets_root}`、`${auth_*}`、`${user_type}=msa`、`${classpath}`（OptiFine 放倒数第二位） | 1506-1579 |

## 6. 启动前校验与补全文件

校验（`ModLaunch.vb:31-70`）：未在启动中；强制指定版本存在；版本无错误；版本未被修改
（`McInstanceLock`）；路径不含 `!` `;`；已选版本；登录信息有效；离线登录的正版提示
（中文环境按次数弹"考虑一下正版"；Legacy 弹三选一，试玩 → `--demo`）；Java 兼容。

补全文件 `DlClientFix`（`ModDownload.vb:54-153`）：两个并行子 `LoaderCombo`——
支持库（权重 16）与资源（权重 27）；`ShouldIgnoreFileCheck` 时跳过资源。
`McLibNetFilesFromInstance`（`ModMinecraft.vb:1772-1847`）：主 jar + libraries + Nide
`nide8auth.jar` + `authlib-injector.jar`。URL 来源优先级：JSON url → Mojang 加镜像 →
maven 域替换为 BMCLAPI → 嵌入资源 → OptiFine 走 BMCLAPI。`McJsonRuleCheck`（1560-1601）
过滤 OS 规则（`os.name` 只接受 `windows`/`unknown`，`quick_play` 一律不满足）。
`McAssetsListGet`（2017-2052）按 `map_to_resources`/`virtual` 决定路径。

## 7. 版本隔离与工作目录

- `PathIndie`（`ModMinecraft.vb:240-279`）：首次访问时决定并持久化 `VersionArgumentIndieV2`。
  优先级：老设置迁移 → 版本文件夹下 `mods\` 有文件或 `saves\` 有子目录则自动开启 →
  按 `LaunchArgumentIndieV2`（0 关 / 1 仅可装 Mod / 2 仅非正式版 / 3 非正式或可装 Mod / 其他 全部）。
  返回 `If(隔离, PathVersion, McFolderSelected)`。
- 工作目录 = `PathIndie`（`ModLaunch.vb:2107`）；环境变量 `Path` 追加 Java 目录、`appdata` 设为 `McFolderSelected`。
- Natives 文件夹 `GetNativesFolder`（1726-1737）：默认 `<版本文件夹>\<name>-natives\`；
  非 GBK 且含非 ASCII 时回退到 `%APPDATA%\.minecraft\bin\natives\`，再不行到 `ProgramData\PCL\natives\`。

## 8. 进程启动与监视

`McLaunchRun`（`ModLaunch.vb:2093-2141`）：`ProcessStartInfo(JavaExePath)`（不用 `javaw.exe`，
#6263）、`UseShellExecute=False`、重定向 stdout/stderr、`StandardOutputEncoding=McLaunchEncoding`、
`CreateNoWindow=True`；启动后若已取消则 `Kill()`；优先级由 `LaunchArgumentPriority` 决定。

`Watcher`（`ModWatcher.vb:58-392`）：

- 主循环 64ms×3 节拍；`TimerLog` 取缓冲日志 → `GameLog` → Loading 时更新进度 → `HasExited`
  判定（Loading 时退出 → Crashed；Running 且 ExitCode≠0 且版本 ≥2012 → Crashed；否则 Ended）。
- `GameLog`（185-237）：`LatestLog` 保留 501 行；5 级进度关键字；崩溃关键字
  （`Someone is closing me!`、`Crash report saved to`、`/ERROR]: Unable to launch` 等）；跳过 `[CHAT]`。
- `TimerWindow`（263-307）：`EnumWindows` 找类名 `GLFW30`/`SDL_app`/`LWJGL`/`SunAwtFrame`，
  排除隐藏窗口与 Loader 窗口；`LaunchArgumentWindowType=4` 时 2 s 后 `ShowWindow(3)` 最大化。
- 主循环每 64ms×3 调 `SetWindowText` 替换 `{date}`/`{time}`。
- `Crashed()`（356-378）：置 Crashed → Hint → 2 s 后 `CrashAnalyzer`。
- 全局 `WatcherStateChanged`：有任一 Loading/Running → `MinecraftStart`；否则 `MinecraftStop`。

## 9. 崩溃分析（`ModCrash.vb`）

| 阶段 | 内容 | 行 |
| --- | --- | --- |
| 收集 | `crash-reports\*`、版本目录上两级 `*.log`、`logs\latest.log`、`logs\debug.log`（3 分钟内修改）；加 PCL 捕获的最后 500 行写 `RawOutput.log` | 21-85 |
| 导入 | 文件先试作压缩包解压，否则复制；只收 `.log/.txt` | 89-124 |
| 分类 | `hs_err*`→HsErr、`crash-*`→CrashReport、`latest.log`/`debug.log`/`RawOutput.log`→MinecraftLog、其他 `.log`→ExtraLogFile | 139-186 |
| 截取 | HsErr 头 200 尾 100；CrashReport 头 300 尾 700；MinecraftLog 头 1500 尾 500；Debug 头 1000 | 189-301 |
| 分析顺序 | `AnalyzeCrit1`（47 条精确匹配）→ `AnalyzeCrit2`（Mixin/Forge/Fabric 特征）→ 堆栈分析 → `AnalyzeStackKeyword` → `AnalyzeModName` → `AnalyzeCrit3` | 391-451 |
| 输出 | 三按钮弹窗：确定 / 查看输出 / 导出错误报告（zip：`LatestLaunch.bat`、`PCL 启动器日志.txt`、`游戏崩溃前的输出.txt`，打码 AccessToken/用户名） | 861-925 |
| 文案 | 47 种原因对应中文建议 | 929-1120 |

## 10. 账号系统

### 10.1 微软登录（`ModLaunch.vb:542-610`）

1. `CacheMsV2Expires` 未过期且用户名一致 → 直接用缓存。
2. 无 `OAuthRefreshToken` → `MsLoginStep1New`（Device Code）；有 → `MsLoginStep1Refresh`，`"Relogin"` 则回到 Device Code。
3. XBL：`user.auth.xboxlive.com/user/authenticate`，`RpsTicket="d=" + token`。
4. XSTS：`xsts.auth.xboxlive.com/xsts/authorize`，取 `Token` 与 `DisplayClaims.xui[0].uhs`；错误码 2148916227 封禁 / 2148916233 未注册 Xbox / 2148916235 地区 / 2148916238 年龄。
5. `api.minecraftservices.com/authentication/login_with_xbox`，`identityToken="XBL3.0 x={uhs};{xsts}"`；429/403/503/`ACCOUNT_SUSPENDED`。
6. `entitlements/mcstore`，无 `items` → 未购买/XGP 过期。
7. `minecraft/profile` 取 `id/name`；404 → 引导创建档案。
8. 写入 `CacheMsV2*` 与 `LoginMsJson[userName]=refreshToken`。

Device Code 弹窗（`MyMsgLogin.xaml.vb`）：POST `login.microsoftonline.com/consumers/oauth2/v2.0/devicecode`
（`client_id` 来自环境变量 `PCL_MS_CLIENT_ID`），scope `XboxLive.signin offline_access`；显示 `user_code`，
自动打开 `verification_uri` 并复制；按 `interval` 轮询 `.../token`。刷新用 `login.live.com/oauth20_token.srf`。
存储：`Settings.vb:51-57` 全部 `Encrypted:=True`（DES）。页面 `PageLoginMs`（账号下拉、删除、登录进度）
与 `PageLoginMsSkin`（名字、皮肤、右键菜单：修改/保存/刷新皮肤、披风、退出）。

### 10.2 离线登录（`ModLaunch.vb:685-703`）

`Uuid = McLoginLegacyUuidWithCustomSkin(...)`，`AccessToken=ClientToken=Uuid`。
`McLoginLegacyUuid`（1163-1166）：`len(hex16) + stableHash(hex16)`，第 13 位改 `3`、第 17 位改 `9`。
`LaunchSkinType`：0 默认 / 1 Steve / 2 Alex / 3 正版用户名 / 4 自定义（按 `LaunchSkinSlim`）；
1/2/4 通过递增 UUID 末 5 位直到 `McSkinSex` 匹配（`(hex[7]^hex[15]^hex[23]^hex[31]) mod 2` → Alex）。
页面 `PageLoginLegacy`：可编辑下拉（历史名以 `¨` 分隔），校验非空、无英文引号、1.20.3+ ≤16 字符。

### 10.3 统一通行证（Nide）与 Authlib-Injector（Auth）

共用 `McLoginServerStart`（`ModLaunch.vb:611-684`）：缓存账号密码一致且 Token 齐全 → `/validate`；
失败 → `/refresh`（带 `selectedProfile`）；再失败 → `/authenticate`（`agent.name=Minecraft`）；
`availableProfiles` 为空 → "你还没有创建角色"；多个角色 → 优先缓存 `Uuid`，否则弹 `MyMsgBoxSelect`。
`BaseUrl`：Nide 固定 `https://auth.mc-user.com:233/<VersionServerNide>/authserver`；
Auth 为 `<VersionServerAuthServer>/authserver`。页面 `PageLoginNide`/`PageLoginAuth`（账号下拉、密码、记住密码、
注册/找回链接）与各自的 Skin 页。

### 10.4 皮肤

`McSkinGetAddress(UUID, Type)`（`ModMinecraft.vb:1411-1457`）：按 Type 拼 URL
（Mojang/Ms：`sessionserver.mojang.com/session/minecraft/profile/`；Nide/Auth：`<server>/sessionserver/session/minecraft/profile/`）
→ `properties[name=textures].value` Base64 → `textures.skin.url` → 缓存 `Cache\Skin\<hash>.png`。
`MySkin` 控件裁剪脸层 `(8,8,8,8)` 与头发层 `(40,8,8,8)`，提供保存/刷新/更换披风
（`PUT/DELETE minecraft/profile/capes/active`）。正版换皮肤：`POST minecraft/profile/skins` multipart。

## 11. 页面

- **启动页**（`PageLaunchLeft`）：版本选择、账号选择、启动按钮（状态机：加载中 / 无版本 / 下载游戏 / 有版本）、
  启动进度（`PanInput` 淡出放大 1.2×，`PanLaunching` 淡入回弹；进度条向实际进度靠 10%+0.0025；"你知道吗"提示）、
  取消按钮。`PageLaunchRight`：自定义主页（本地 `PCL\Custom.xaml` / 联网 / 24 个预设 URL，XAML 动态实例化）。
- **登录子页**：`PageLoginMs`、`PageLoginMsSkin`、`PageLoginLegacy`、`PageLoginNide`/`PageLoginAuth`、
  `PageLoginNideSkin`/`PageLoginAuthSkin`；切换时 100ms 淡出 → 120ms 淡入。
- **版本选择页**：左 `PageSelectLeft`（文件夹列表，齿轮菜单：重命名/打开/刷新/删除；新建 .minecraft/添加已有/导入整合包；
  删除需输入 `Potato`）；右 `PageSelectRight`（按卡片生成 `MyCard`，每项"收藏""删除""设置"按钮；F11 切换隐藏）。
- **任务管理页**：`PageSpeedLeft` 300ms 定时器更新每个 `LoaderTaskbar` 项的进度/速度/子任务状态，右上角取消。
- **启动设置页**：离线皮肤卡、游戏内存卡（三段内存条）、Java 列表（上移/下移/移除/打开文件夹/导入/搜索）、
  窗口大小/可见性/版本隔离、高级（JVM 参数/游戏参数/启动前命令）。

## 12. 外部服务 URL

| 类别 | URL | 用途 |
| --- | --- | --- |
| 微软 OAuth | `login.microsoftonline.com/consumers/oauth2/v2.0/devicecode`、`.../token`、`login.live.com/oauth20_token.srf` | Device Code / 刷新 |
| Xbox | `user.auth.xboxlive.com/user/authenticate`、`xsts.auth.xboxlive.com/xsts/authorize` | XBL / XSTS |
| Minecraft Services | `api.minecraftservices.com/authentication/login_with_xbox`、`/entitlements/mcstore`、`/minecraft/profile`、`/minecraft/profile/skins`、`/minecraft/profile/capes/active` | 登录 / 所有权 / 档案 / 皮肤 / 披风 |
| Mojang API | `api.mojang.com/users/profiles/minecraft/<name>`、`sessionserver.mojang.com/session/minecraft/profile/<uuid>` | UUID / 皮肤 |
| Mojang 下载 | `piston-meta.mojang.com/v1/products/java-runtime/.../all.json`、`piston-data.mojang.com`、`launchermeta.mojang.com`、`launcher.mojang.com`、`resources.download.minecraft.net`、`libraries.minecraft.net` | Java / 版本 / 库 / 资源 |
| BMCLAPI | `bmclapi2.bangbang93.com`（`/maven`、`/libraries`、`/assets`、`/v1/products/java-runtime/...`、`/mirrors/authlib-injector/artifact/latest.json`） | 镜像 |
| Forge | `maven.minecraftforge.net` | Forge universal |
| 统一通行证 | `auth.mc-user.com:233/<server>/authserver/{authenticate,refresh,validate}`、`auth.mc-user.com:233/<server>`（`jarHash`）、`login.mc-user.com:233/index/jar` | 登录 / nide8auth.jar |
| Authlib-Injector | `authlib-injector.yushi.moe/artifact/latest.json` | 最新版 |
| LittleSkin | `littleskin.cn/api/yggdrasil`、`littleskin.cn/auth/register` | 拖拽特判 |

## 13. 耦合点

`ModBase`（线程调度、弹窗、INI、外部进程）、`ModMain.ArgumentReplace`、`Settings`（`Launch*`/`Login*`/`Cache*`、
实例键 `Version*`）、`Configs`（`JavaList`/`JavaRemovedList`/`JavaForced`/`McInstallManifest`）、
`ModNet`（HTTP/下载）、`ModDownload`（`DlClientFix`/`DlSource*`）、`ModLoader`（任务状态机）、
`ModAnimation`、`ModMusic`（启动时暂停/恢复）、`PageInstance*`、`PageSetup*`、`PageDownload*`、
`FormMain`（页面栈、窗口）、Win32（`EnumWindows`/`SetWindowText`/`ShowWindow`/`SetForegroundWindow`）。

## 14. 移植要点

### 14.1 可直接翻译的纯逻辑

`McVersion.cs` 全部、`MCUtils.CompareVersion`、`McInstallManifest`、`GetJavaRequirement` 约束表、
`SelectOrDownloadJava` 分支、版本 JSON 合并、`McJsonRuleCheck`、`McLibListGetWithJson`、
`McAssetsListGet/FixList`、参数拼接与去重、占位符替换、微软登录六步、Nide/Auth 的三个端点、
皮肤获取与 `McSkinSex`、`McLoginLegacyUuid`、`ModCrash.vb` 的全部规则与堆栈分析
（.NET 正则 → Python `re`，`RegexOptions.Multiline` → `re.M`）。

### 14.2 Windows / .NET 特有

| 难点 | PCL 实现 | 移植注意 |
| --- | --- | --- |
| 进程启动 | `ProcessStartInfo` + 重定向 + `StandardOutputEncoding` | `subprocess.Popen(stdout=PIPE, stderr=PIPE, env=...)`，按 `McLaunchEncoding` 解码；Windows 环境变量名不区分大小写 |
| 窗口枚举与控制 | Win32 `EnumWindows` 等 | `ctypes`，仅 Windows；在 Hanafubuki 中作为可选增强 |
| 注册表 | GPU 偏好、设置 | 不移植 |
| `My.Computer.Info` | 物理内存、OS 版本 | `psutil`（有 wheel）或 `ctypes`/`platform` |
| `RunAsAdmin --gpu` | 提权重启写注册表 | 不移植 |
| 短路径 | classpath 用 8.3 短名 | 直接传参数列表 `Popen(args_list)` 规避引号问题 |
| `launcher_profiles.json` GB18030 | 官启兼容 | `open(..., encoding="gb18030")` |
| `options.txt` KV | `ReadIni/WriteIni` 自带缓存 | 自写 KV 解析并保留注释/顺序 |
| 皮肤资源包打包 | `CreateZipFromFiles` + `MyBitmap.Clip` | `zipfile` + Pillow |
| jar 内 `version.json` | `ZipArchive` | `zipfile` |
| Device Code 弹窗 | WPF 弹窗 + 工作线程轮询 | 前端 Dialog + 后端轮询任务；`ui.prompt` 也可 |
| 任务栏进度 | `TaskbarItemInfo` | 不移植 |
| 线程模型 | `RunInNewThread` + `Sleep` + `SyncLock` | 后端 `threading` + 队列；"工作线程阻塞等待 UI 弹窗结果"改为 `ui.prompt` 或前端状态机 |
| `ReloadTimeout`/`ShouldStart` | 输入相同时不重跑 | 登录/Java 选取缓存保留此语义 |
| `ValueRange(Of Version)` | MeloongCore 泛型区间 | 自写 `VersionRange` |
| `Version` 类型 | .NET `System.Version` | 元组或 `packaging.version.Version`；注意 `1.20.1` → `20.0.1` 的特殊约定 |
| 编码探测 | `file.encoding`/`native.encoding` | `codecs.lookup`；`GB18030` 映射 |
| `GetStableHashCode` | 缓存键 | 复刻同一算法或忽略旧缓存 |
| XAML 动态主页 | `GetObjectFromXML` | Vue 不能承载；改为 Markdown/声明式 JSON，或 iframe 加载 HTML 版主页 |

### 14.3 行为细节

1. libraries 合并顺序：子版本在前、父版本在后；Java 8 的 `-cp` 先命中优先。
2. OptiFine 在 classpath 倒数第二。
3. JLW 的 `-jar JavaWrapper.jar` 必须在 JVM 参数最后，`${pure_directory}` 不能以 `\` 结尾。
4. 先分割去重再替换 `${pure_directory}`。
5. 游戏参数去重规则与 JVM 不同：`--width` 等后者覆盖，`--tweakClass` 保留多个。
6. `McJsonRuleCheck` 对 `quick_play` 一律 false，PCL 自己加 `--quickPlayMultiplayer`。
7. `LaunchArgumentVisible=0`（启动后直接关闭）会失去崩溃检测——在 Hanafubuki 中后端是独立进程，不受此限。
8. 版本隔离首次判定即持久化；添加文件夹时"根目录整合包"判定会显式关闭隔离。
9. 切换版本时 Nide/Auth 服务器地址变化会清空 Access Token。
10. `.pclignore` 只在首次启动清理。
11. 版本列表缓存哈希 = `McInstanceCacheVersion#版本名列表`。
12. Java 排序优先候选目录，再按离 21 的距离；手动导入的在列表顶部。
13. 崩溃分析只看 3 分钟内修改的日志；`LatestLog` 保留 501 行。
14. `Watcher` 退出码判定：Running 且 ExitCode≠0 且版本 ≥2012 才算崩溃；Loading 期间任何退出都算崩溃。
15. 微软登录 `ClientToken = UUID`；离线 UUID 修改末 5 位时 `FFFFF` 回绕到 `00000`。

### 14.4 在 Hanafubuki 中的架构落点

- **启动游戏**：`process.run`（`processes = true`），cwd 在实例目录内（`filesystem = "own-instances"`），
  argv = `[java, ...jvm, mainClass, ...game]`；游戏进程成为 Task Center 活动，可取消；
  `process.output` 通知带回 stdout/stderr 用于日志监视与崩溃分析。窗口枚举/改标题作为可选增强。
- **启动前的多步任务**（Java → 登录 → 补全 → 参数 → 启动 → 等待）：后端的 `LaunchTask` 状态机
  （移植 `LoaderCombo` 的语义），进度通过 `ui.progress` + `emit_state` 推送。
- **崩溃分析**：后端读取 `crash-reports/`、`logs/`、实例目录与 `process.output` 缓冲，规则纯翻译。
- **账号令牌**：`credentials.set/get`（钥匙串）替代 DES INI。
- **Device Code 登录**：后端发起（`network` 白名单含微软主机），前端弹窗显示 `user_code` 并轮询后端状态；
  或用 `auth.begin/open/callback/end` 的宿主登录流（loopback 回调），但 PCL 的 Device Code 流程更贴近一比一。
