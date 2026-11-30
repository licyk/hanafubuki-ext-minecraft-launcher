# PCL 下载与资源子系统分析

下载子系统负责游戏本体/加载器版本列表、文件补全、多线程下载器、CurseForge/Modrinth
资源搜索与下载、整合包安装、本地 Mod 识别与更新。**本项目一比一移植整条链路，
不携带开源版的 `RestrictMcDownload` 开关**（`ModSecret.vb:18`，它关闭了 MC 本体下载与
整合包安装；用户要求下载链路完整移植）。

来源：`E:\PrivateData\GitRepositories\tools\PCL`，HEAD `2595a74`。实际行数与早期统计略有出入：
`ModDownload.vb` 1388、`ModModpack.vb` 866、`ModNet.vb` 1933、`ModDownloadLib.vb` 2176、
`PageDownloadInstall.xaml.vb` 1199。

命名澄清：`CompProject/CompVersion/CompFile` 是旧命名，现行类型为 `ResourceProject`/`ResourceVersion`。

## 1. 分层与数据模型

| 层 | 文件 | 职责 |
| --- | --- | --- |
| 枚举 | `PCLCS/Constants.cs` | `ResourceTypes`（Mod=1, ModPack=2, ResourcePack=4, Shader=8, DataPack=16, Plugin=32, Map=64）、`ResourcePlatforms`（CurseForge=1, Modrinth=2）、`ModLoaders`（None=0, Forge=1, LiteLoader=2, Fabric=4, NeoForge=16）、缓存版本号（`LocalModCacheVersion=21`、`McInstallManifestVersion=1`） |
| 百科 | `PCLCS/Resource/WikiEntry.cs` + `WikiEntries.txt`（978 KB） | 中文名、双平台 Slug、热度 |
| 平台映射 | `PCLCS/Resource/Resource.cs` | CF `modLoaderType` ↔ `ModLoaders`（1→Forge、3→LiteLoader、4→Fabric、6→NeoForge） |
| 网络 | `Modules/Base/ModNet.vb` | HTTP、多线程分段下载器、限速、重试、速度统计 |
| 任务 | `Modules/Base/ModLoader.vb` | `LoaderBase/LoaderTask/LoaderCombo/LoaderDownload/LoaderTaskbar/LoaderFolderRun` |
| 游戏本体 | `Modules/Minecraft/ModDownload.vb` | 版本列表（MC/OptiFine/Forge/NeoForge/LiteLoader/Fabric）、源切换、镜像重写 |
| 整合包 | `Modules/Minecraft/ModModpack.vb` | 6 种格式识别与安装 |
| 资源模型 | `Modules/Resource/ResourceProject.vb`、`ResourceVersion.vb` | 工程/版本的统一模型 |
| 搜索 | `Modules/Resource/ResourceSearcher.vb` | 双平台并发搜索、中文转换、去重、排序、分页 |
| 本地资源 | `Modules/Resource/LocalResourceFile.vb`、`LocalResourceLoaders.vb` | 扫描 mods、哈希、匹配、更新检查 |
| 编排 | `Pages/PageDownload/ModDownloadLib.vb` | 组件→Loader、注入器、JSON 合并、Manifest |
| 页面 | `Pages/PageDownload/*` | 左栏、安装页、修改页、搜索页、详情页 |

### 1.1 `ResourceProject`（`ResourceProject.vb:4-754`）

| 字段 | 含义 |
| --- | --- |
| `Platform`、`Types`、`Slug`、`Id` | 平台、资源种类 flags、短名、ID |
| `CurseForgeFileIds` | CF `latestFiles`+`latestFilesIndexes` 的 fileId 并集 |
| `RawName`、`Description`、`Website` | 英文名、描述、工程页 |
| `LastUpdate`、`DownloadCount` | 更新时间、下载量 |
| `ModLoaders`、`Tags`（已译中文）、`LogoUrl`、`Drops` | 加载器、标签、Logo、MC 版本 Drop 列表 |
| `LoadersOfVersion` | 指定 MC 版本下实际支持的加载器 |
| `WikiEntry`/`WikiId`/`TranslatedName` | 百科条目与中文名 |

构造函数双模式（缓存 JSON / 平台原生 JSON）；CF 的 `Types` 从 Website URL 推断。
`IsLike`（707-737）是跨平台同一工程判定：不同平台 + 加载器一致 + Drops 一致 + 更新时间差 ≤7 天 + 名称/描述/Slug 任一相同。

### 1.2 `ResourceVersion`（`ResourceVersion.vb:4-427`）

`Id`、`ResourceType`、`Display`、`ReleaseDate`、`DownloadCount`、`Version`、`ModLoaders`、`GameVersions`、
`ReleaseType`（1 Release/2 Beta/3 Alpha）、`FileName`、`DownloadUrls`（官方 + CDN 变体 + MCIM 镜像）、
`Hash`（SHA1 或 MD5）、`Size`、`RawDependencies`/`Dependencies`。
CF：Hash 优先 algo=1(SHA1)；`downloadUrl` 为空时按 fileId 拼 `edge.forgecdn.net/files/...`；
排除 Fabric API(306612)/Quilt API(634179) 依赖。MR：取 `files[0]`；排除 Fabric API(P7dR8mSH)/Quilt API(qvIfYCYJ)；
`ParseModrinthTrackArguments` 给 `cdn.modrinth.com` 追加追踪参数。

### 1.3 `LocalResourceFile`（`LocalResourceFile.vb:4-277`）

`File`、`IsEnabled`（扩展名 ∈ jar/zip/litemod）、`EnabledName`（去掉 `.disabled`/`.old`）、
懒加载 `Display/Description/Version`（setter 只接受"更可信"的值）、`Project`/`ProjectVersion`/`UpdateFile`/
`ChangelogUrls`、`HasUpdate`。`CurseForgeHash` = **MurmurHash2**（剔除 `\t\n\r ` 字节，种子 1，188-238）；
`ModrinthHash` = SHA1。哈希缓存 `%Temp%\PCL\Cache\ModHash.ini`。

### 1.4 校验与搜索

`FileChecker{ActualSize, MinSize, Hash, IsJson}`（MeloongCore `FileUtils.cs:503-580`），按 Hash 长度自动选算法
（32→MD5、40→SHA1、64→SHA256、128→SHA512）。`Search(Entries, Query, MaxBlurCount, MinBlurSimilarity)`
（`ModBase.vb:729-759`）用自定义的贪心最长公共子串加权相似度（631-667）。

## 2. 游戏本体/加载器版本列表（`ModDownload.vb`）

每个列表一个主 `LoaderTask` + 若干源 `LoaderTask`，按 `ToolDownloadVersion` 决定源顺序与超时预算：

| 设置值 | 源顺序 |
| --- | --- |
| 0 自动/镜像优先 | BMCLAPI 30s → Mojang 再 60s |
| 1 自动/官方优先 | 官方 5s → 镜像再 30s |
| 2 官方 | 官方 60s → 镜像再 60s |

| 功能 | 代码 |
| --- | --- |
| MC 版本列表（Mojang `version_manifest.json` / BMCLAPI） | `DlClientListMojangMain :232-268`、`DlClientListBmclapiMain :273-292`（合并 `Cache\download.json` 特供项，校验镜像含目标版本） |
| 按版本 ID 取 JSON URL | `DlClientListGet :297-326` |
| 客户端 Jar / Assets 索引 | `DlClientJarGet :9-28`、`DlClientAssetIndexGet :34-49` |
| 补全某版本文件 | `DlClientFix :54-153`（支持库 + 资源，后台每日刷新索引） |
| OptiFine 列表 | 官方 `optifine.net/downloads` 正则（`:415-445`）；BMCLAPI `/optifine/versionList`（`:451-472`） |
| Forge 列表 | 官方 `files.minecraftforge.net/.../index_1.2.4.html` 正则（`:521-529`）；BMCLAPI `/forge/minecraft`（`:535-541`）、`/forge/minecraft/{ver}`（`:742-791`） |
| NeoForge 列表 | `maven.neoforged.net/api/maven/versions/releases/...`（`:905-917`）；BMCLAPI `/neoforge/meta/api/maven/details/...`（`:923-935`） |
| LiteLoader / Fabric 列表 | `:1030-1080`、`:1129-1153` |
| Fabric API / OptiFabric | MR `fabric-api`、CF `322385`（`:1158-1165`） |
| Mod 镜像源请求 | `DlModRequest :1175-1208`（按 `ToolDownloadMod` 生成 (URL, 超时) 序列） |
| 镜像 URL 重写 | `DlSourceModGet`（CF/MR → `mod.mcimirror.top`）、`DlSourceAssetsGet`、`DlSourceLibraryGet`（Forge/Fabric/NeoForge 库同时给 maven 与 libraries 两条镜像）、`DlSourceLauncherOrMetaGet`（`:1248-1313`） |
| 源自动切换引擎 | `DlSourceLoader :1316-1379`（10ms 轮询，首个源失败或达预算即启动下一源；全部失败抛"最有效"异常） |

## 3. CurseForge / Modrinth 资源搜索（`ResourceSearcher.vb`）

| 功能 | 说明 | 行 |
| --- | --- | --- |
| 请求模型 | `SearchRequest{Storage, TargetResultCount, Type, Tag("406/worldgen"), ModLoaders, GameVersion, SearchText, Sources}` | 6-132 |
| 分页 | `RESULT_PAGE_SIZE = 40` | 2 |
| CF 请求 | `GET /v1/mods/search?gameId=432&sortField=2&sortOrder=desc&pageSize=40&classId={6/4471/6945/6552/12}[&categoryId][&modLoaderType][&gameVersion][&searchFilter][&index]` | 70-92 |
| MR 请求 | `GET /v2/search?limit=40&index=relevance[&query][&offset]&facets=[[project_type:x],[categories:'y'],[categories:forge,categories:fabric],[versions:'v']]` | 96-112 |
| Tag 语义 | `406/worldgen`：`/` 前 CF 类目、后 MR 类目；以 `/` 开头 = 仅 MR，以 `/` 结尾 = 仅 CF | 22-40 |
| 中文搜索 | 仅 Mod/数据包；繁→简；`WikiEntry.All` 本地相似搜索（阈值 0.25，最多 100）；CF 取一个最佳英文词；MR 多关键词直接按 Slug 批量取工程 | 184-288 |
| 并发 | 3 种工作线程（CF 搜索 / MR 搜索 / MR 直接获取） | 296-403 |
| 旧版 Forge 特例 | 1.14 以下老 Mod 不筛加载器，结果本地 `KeepIf(None Or Forge)` | 299-301, 410-412 |
| 去重 | CF 排前；`Distinct(a.IsLike(b))` | 449-457 |
| 自动翻页 | 去重后总数 < 目标 且 `CanContinue` 且无源错误 | 464-472 |
| 排序分 | 无搜索词：`DownloadCount × 平台系数`；有搜索词：`0.2×有百科 + log10(下载量×系数)/9 + 相对相似度` | 478-518 |
| 错误提示 | 单源失败但有结果 → "无法连接到 X，目前仅显示 Y 的内容" | 415-437 |

## 4. 整合包安装（`ModModpack.vb`）

- 从详情页安装（`PageDownloadCompDetail.xaml.vb:330-375`）：输入版本名 → 下载到 `versions\{name}\原始整合包.{zip|mrpack}` → `ModpackInstall`。
- 本地文件安装（`:10-26`）；格式识别（`:31-115`）：`mcbbs.packmeta`→MCBBS、`mmc-pack.json`→MMC、`modrinth.index.json`→Modrinth、`manifest.json`（有 `addons`→MCBBS 否则 CurseForge）、`modpack.json`→HMCL、`modpack.zip/.mrpack`→带启动器压缩包；未识别→普通客户端压缩包；rar 拒绝。
- **CurseForge**（`:162-363`）：`manifest.json` → 版本名 → `modLoaders` 解析 → overrides 解压+复制（`CopyOverrideDirectory` 强制版本隔离）→ `POST /v1/mods/files {fileIds}` 取文件信息（缺失 fileId 映射回 projectID，弹窗确认）→ 按 `modules` 判断资源类型（`META-INF/mcmod.info`/`fabric.mod.json`/`.jar`→mods；`pack.mcmeta`→resourcepacks；`shaders`→shaderpacks；否则 saves）→ `ToNetFile(..., ModPack)` → `LoaderDownload("下载 Mod")` → `McInstallLoadersGet` 安装游戏 → 最终整理（Logo、解压 saves 下的 zip 地图、删原始整合包）。
- **Modrinth**（`:366-491`）：`dependencies`（minecraft/forge/neoforge|neo-forge/fabric-loader）→ overrides + client-overrides → `files[]`（`env.client` optional 弹窗、unsupported 跳过）；URL 变体 + MCIM 镜像 + 追踪参数；路径越界校验 `IsParentOf`；只校 SHA1 不校大小。
- **HMCL**（`:494-540`）：`modpack.json` + `minecraft/` overrides。
- **MMC/Prism**（`:543-674`）：`mmc-pack.json` components + `instance.cfg` 迁移（PreLaunchCommand 变量替换、自动进服、图标、JVM 参数）；优先 `minecraft/` 而非 `.minecraft/`。
- **MCBBS**（`:677-761`）：`mcbbs.packmeta`/`manifest.json` 的 `addons` + `launchInfo`；OptiFine 通过 BMCLAPI 反查。
- **带启动器压缩包**（`:764-823`）：选空文件夹解压 → 找 exe → 可换用并退出 → `AddFolder` → 递归 `ModpackInstall`。
- **普通客户端压缩包**（`:826-862`）：正则定位 `versions/X/X.json` 得 `.minecraft` 根 → 解压 → `AddFolder`。

## 5. 资源版本列表 / 文件选择 / 依赖（`PageDownloadCompDetail.xaml.vb`）

- 版本分组策略（`:104-116`）：筛选器项 ≥9 时依次尝试 [按小版本 / 按 Drop / 折叠远古 / 两者]。
- 卡片归类（`:158-243`）：`[Loader ]VerName`；"X（所选版本）"卡片置顶。
- 前置资源区（`:247-283`）：列出 `Dependencies` 对应工程。
- `Save_Click`（`:378-539`）：智能默认目录（`CachedFolder[类型]` → 当前实例（`IsInstanceSuitable`）→ 合适实例 → MC 根目录）；子目录 mods/resourcepacks/shaderpacks；文件名按 `ToolDownloadTranslateV2` 加中文前/后缀，Mod 文件名 `~`→`-`。

## 6. 下载队列（`ModNet.vb` + `ModLoader.vb`）

### 6.1 任务模型

`LoaderBase`（状态机 Waiting/Loading/Finished/Failed/Canceled，`Block`/`Show`/`ProgressWeight`，UI/工作线程两套事件）；
`LoaderTask(Of TIn,TOut)`（`InputDelegate` 延迟取，`ReloadTimeout`，`ShouldStart` 比较输入）；
`LoaderCombo`（按顺序遍历子加载器，`Block=True` 的未完成则后续不启动，Output 作为下一个的 Input，进度按 `ProgressWeight` 加权）；
`LoaderTaskbar`（全局任务栏）；`LoaderFolderRun`（以文件夹最后修改时间决定是否重跑）。

### 6.2 下载管理器 `NetManagerClass`（`ModNet.vb:1639-1841`）

`AllFiles` 以本地路径为键去重；两个调度线程每 20ms 扫描：为等待文件开首线程，为进行中文件在全局速度低于
`NetTaskSpeedLimitLow` 时追加线程；BMCLAPI 源每开一个线程 sleep 100ms；刷新线程每 100ms 补充限速令牌。

### 6.3 分段下载 `NetFile`

- `<1MB` 或大小未知不分割；对 `pcl2-server/meloong.com/bmclapi/github.com/optifine.net/momot.rs` 域名禁用多线程；
  找到最大未完成碎片，从其剩余 40% 处切分；线程链表按区间有序（`:808-898`）。
- 线程执行（`:902-1069`）：超时 = `min(max(平均连接耗时,15s)×(1+源失败数),30s)`；非首线程加 `Range: start-`；
  首线程校验 MinSize/ActualSize，>50MB 校验磁盘空间；ContentLength 与预期不符 → `RangeNotSupportedException`；
  16KB 缓冲循环，限速等待；"速度过慢"判定（数据包间隔 >5s 且 <1K/s）。
- 合并（`:1163-1247`）：内存直写/单文件复制/多文件顺序拼接，校验失败重试合并 3 次。
- 断点续传：失败线程的 `DownloadDone` 保留，优先从失败点续；`SourcesOnce` 逐源重试。
- 源禁用规则（`:1070-1146`）：合并失败、416/Range 不支持、502/404/解析失败/无数据/空间不足、403/429（BMCLAPI 除外）、连续失败达阈值。
- 已存在文件复用 `CheckExistingFile`（`LoaderDownload :1509-1564`）：目标已存在且校验通过直接完成；跨 MC 文件夹找同路径文件。
- 失败熔断：连续失败 ≥ `min(10000, max(剩余×8, 线程上限×8+3))` 强制失败。
- 进度：`NetFile.Progress` 非线性 `1-(1-p)^0.9`；全局速度用最近 30 个 100ms 采样加权。
- 限速档位 `NetTaskSpeedLimitHigh`（`:323-339`）：0..14 → 0.1..1.5 MB/s；15..31 → 2..10 MB/s 步 0.5；32..41 → 11..20 MB/s；≥42 不限。线程上限 `ToolDownloadThread+1`。

### 6.4 HTTP 客户端

- `NetRequestByClient`（`:10-38`）：`RequireJson` 检查首尾 `{}`/`[]`（GFW 截断触发重试）。
- `NetRequestByClientRetry`（`:44-88`）：10s → 30s → 快速重试；403/404 不重试；429 sleep 10s。
- `NetRequestByClientMultiple`（`:93-138`）：3 线程错峰并发，取首个成功。
- `SendRequest`（`:216-296`）：单例 CacheCow `HttpClient`（磁盘 HTTP 缓存，`PathTemp\Cache\Http`）；
  `SecretHeadersSign`：UA `PCL2/{版本}`、`Referer: http://{VersionCode}.open.pcl2.server/`，
  `api.curseforge.com`/`forgecdn.net` 加 `x-api-key`（环境变量 `PCL_CURSEFORGE_API_KEY`）。
- 未发现显式代理设置（依赖 `HttpClientHandler` 默认系统代理）。

## 7. 本地 Mod 识别与更新（`LocalResourceLoaders.vb`）

- `LocalResourceFileLoad`（`:5-99`）：扫描 mods（递归；仅 Forge 1.13- 允许同名版本子文件夹）；扩展名
  jar/zip/litemod（可带 `.disabled/.old`）；读缓存 `LocalMod.json`（`version: 21`）；同名启用/禁用重复时保留启用的。
- `LocalResourceOnlineLoad`（`:102-335`）：缓存键 `ModrinthHash & VanillaName & ModLoaders`，6 小时内有效则跳过；两线程并发：
  - **Modrinth**：`POST /v2/version_files {hashes, algorithm:"sha1"}` → `GET /v2/projects?ids=` → `POST /v2/version_files/update_individual {algorithm, hashes:[{hash, loaders, game_versions}]}` → 校验 loaders 序列一致、发布日期更新且 Hash 不同 → `UpdateFile` + `ChangelogUrls`；与另一平台同 Hash 则合并下载源并优先 MR。
  - **CurseForge**：`POST /v1/fingerprints/432`（MurmurHash2）→ `POST /v1/mods` → 从 `latestFilesIndexes` 筛 loader 兼容 + **精确等于**当前 MC 版本的 fileId → `POST /v1/mods/files` → loader 严格相等 → `UpdateFile`。
- Mod 更新执行（`PageInstanceMod.UpdateMods :538-659`）：计算新旧文件名的公共前后缀得到替换名，下载到临时目录，再"替换旧版 Mod 文件"（旧文件进回收站）。

## 8. 安装编排（`ModDownloadLib.vb`）

| 类别 | 函数 | 行 |
| --- | --- | --- |
| 游戏本体 | `McDownloadClientLoader` | 9-69 |
| MC 列表项/菜单/另存/服务端/更新日志 | `McDownloadListItem`、`McDownloadMenuBuild`、`McDownloadMenuSave`、`McDownloadMenuSaveServer`（生成 `Launch Server.bat`）、`McUpdateLogShow` | 77-319 |
| OptiFine | `McDownloadOptiFineSave`、`McDownloadOptiFineInstall`（Java 子进程 + JavaWrapper 回退）、`McDownloadOptiFineLoader`（新版 / 旧版手写 JSON） | 325-662 |
| LiteLoader | `McDownloadLiteLoaderSave`、`McDownloadLiteLoaderLoader` | 728-812 |
| Forgelike | `McDownloadForgelikeSave`、`ForgelikeInjector`（`com.bangbang93.ForgeInstaller` 注入器）、`ForgelikeInjectorLine`（输出行映射进度）、`McDownloadForgelikeLoader`（新版：解析 install_profile 下载库与 MOJMAPS；旧版两种 Legacy） | 882-1335 |
| Forge/NeoForge 菜单 | `ForgeDownloadListItemPreload`（推荐版/最新版置顶）、`NeoForgeDownloadListItemPreload` | 1341-1574 |
| Forge 推荐版本缓存 | BMCLAPI `/forge/promos` → `Cache\ForgeRecommendedList.json` | 1434-1483 |
| Fabric | `McDownloadFabricLoaderSave`、`McDownloadFabricLoader`（`/versions/loader/{mc}/{loader}/profile/json`） | 1580-1678 |
| 安装编排 | `McInstallRequest`、`McInstallLoadersGet`（.pclignore → Fabric API/OptiFabric → 原版 → OptiFine → Forge → NeoForge → LiteLoader → Fabric → 合并安装 → 补全库 → 记录清单）、`MergeJson`（`minecraftArguments` 去重拼接）、`McInstallStart`、`McModificationStart`（Natives 占用检查、临时目录构建、`McInstallCommit`、重命名）、`McInstallFailedClearFolder` | 1687-2163 |
| 同步锁 | `InstallSyncLock`（OptiFine/Forge 安装器串行）、`VanillaSyncLock`（复制原版 jar 串行） | 2170-2174 |

## 9. 页面与界面

- **下载页左栏**（`PageDownloadLeft.xaml`）：原版游戏 / Mod / 整合包 / 数据包 / 资源包 / 光影包，每项带刷新按钮。
- **社区资源页**（`PageResource.xaml` + 5 个子类）：搜索卡片（名称、来源、版本、加载器、类型；搜索/重置/安装已有整合包）；
  结果列表（`MyResourceItem` 高 64）；分页；单源失败提示；`TargetInstance/TargetName` 预设（从 Mod 管理页跳转）。
- **资源详情页**（`PageDownloadCompDetail.xaml`）：`CardIntro`（转到平台/百科/复制名称）→ Mod/数据包互跳 → 版本筛选 → 按卡片分组（可折叠）。
- **游戏安装页**（`PageDownloadInstall.xaml`，360 行）：`PanMinecraft`（最新版本卡片 + 正式版/预览版/远古版/愚人节版）
  ⇄ `PanSelect`（Logo、版本名、`CardMinecraft`、OptiFine/LiteLoader/Forge/NeoForge/Fabric/Fabric API/OptiFabric 卡片，每个含当前选择/对比/候选列表/清除/还原；三条警告；`BtnStart`）；
  各 `*GetError` 封装兼容性规则（OptiFine↔NeoForge、Forge 1.13-1.14.3、Fabric 1.20.5+ 等）。
- **修改页**（`PageDownloadModify.vb`）：复用安装页 XAML，显示"旧→新"对比与还原按钮；`LoadInstance` 优先读 Manifest，否则从版本 JSON 推断，扫描 mods 按 SHA1 识别以 Mod 形式安装的 Fabric API/OptiFabric/OptiFine。
- **实例 Mod 管理页**（见 [06](06-pcl-instance-and-settings.md) §4）。

## 10. 外部服务 URL

| 服务 | 端点 | 用途 |
| --- | --- | --- |
| Mojang | `launchermeta.mojang.com/mc/game/version_manifest.json`、`piston-meta.mojang.com`、`piston-data.mojang.com`、`launcher.mojang.com`、`resources.download.minecraft.net`、`libraries.minecraft.net` | 版本/库/资源 |
| CurseForge API | `api.curseforge.com/v1/mods/search`、`/v1/mods`、`/v1/mods`（POST 批量）、`/v1/mods/{id}/files`、`/v1/mods/files`（POST）、`/v1/fingerprints/432`（POST） | 搜索/工程/版本/文件/指纹（Header `x-api-key`） |
| CurseForge CDN | `edge.forgecdn.net`、`media.forgecdn.net`、`mediafilez.forgecdn.net`、`*-service.overwolf.wtf` | 文件下载（5 种变体） |
| Modrinth API | `api.modrinth.com/v2/search`、`/v2/project/{id}`、`/v2/projects?ids=`、`/v2/project/{id}/version`、`/v2/versions?project_ids=`、`/v2/version_files`（POST）、`/v2/version_files/update_individual`（POST） | 搜索/工程/版本/指纹/更新 |
| Modrinth CDN | `cdn.modrinth.com`（+ 追踪参数） | 文件下载 |
| MCIM | `mod.mcimirror.top/modrinth`、`/curseforge`、根 | API 与 CDN 镜像 |
| BMCLAPI | `bmclapi2.bangbang93.com`：`/mc/game/version_manifest.json`、`/optifine/versionList`、`/optifine/{mc}/HD_U[/{ver}]`、`/forge/minecraft`、`/forge/minecraft/{ver}`、`/forge/promos`、`/maven/net/minecraftforge/forge/...`、`/neoforge/meta/api/maven/details/...`、`/maven/net/neoforged/...`、`/maven/com/mumfrey/liteloader/versions.json`、`/fabric-meta/v2/versions`、`/assets`、`/maven`、`/libraries` | 镜像 |
| Forge 官方 | `files.minecraftforge.net/maven/net/minecraftforge/forge/index_{ver}.html`、`.../forge/{mc}-{ver}/forge-...-installer.jar`、`-changelog.txt` | 列表/下载/日志 |
| NeoForge Maven | `maven.neoforged.net/api/maven/versions/releases/net/neoforged/{neoforge,forge}`、`/releases/net/neoforged/...-installer.jar` | 列表/下载 |
| OptiFine | `optifine.net/downloads`、`/adloadx?f=`、`/downloadx?f=`、`/changelog?f=` | 列表/下载/日志 |
| LiteLoader | `dl.liteloader.com/versions/versions.json`、`/redist/{mc}/liteloader-installer-....jar`、`jenkins.liteloader.com/...` | 列表/安装器 |
| Fabric Meta | `meta.fabricmc.net/v2/versions`、`/v2/versions/loader/{mc}/{loader}/profile/json` | 列表/profile |
| 百科/跳转 | `zh.minecraft.wiki/w/{页名}`、`www.mcmod.cn/class/{id}.html`、`modrinth.com/{type}/{slug}`、`www.curseforge.com/minecraft/mc-mods/{slug}/files/{id}` | 更新日志/详情 |

鉴权：CurseForge 用 Header `x-api-key`（环境变量注入）；Modrinth、BMCLAPI、MCIM 无 key。

## 11. 移植要点

### 11.1 分层映射

| PCL | Hanafubuki（Python） | Vue |
| --- | --- | --- |
| `ModNet.NetRequest*` | `http.client`/`urllib` 封装（连接池、超时、重试、UA/Referer/x-api-key 注入） | — |
| `NetFile/NetThread/NetManager` | 移植的多线程分段下载器：每文件 N 个 `Range` 线程 + 令牌桶限速 + 源健康表 | 进度条/速度/剩余时间（`emit_state` 推送） |
| `LoaderBase/LoaderTask/LoaderCombo` | 任务图（分层 Pipeline）+ 状态机 | 任务列表页 |
| `ResourceProject/ResourceVersion` | dataclass（保留 `DownloadUrls[]`、`Hash`、`Size`、`Drops`、`ModLoaders`） | 资源卡片、详情页 |
| `ResourceSearcher` | 后端聚合两平台 + 中文转换（`WikiEntries.txt` 迁移为 JSON） | 搜索栏、筛选、分页 |
| `LocalResourceFile/Loaders` | 扫描 mods、MurmurHash2/SHA1、指纹匹配、更新检查 | Mod 列表页 |
| `ModModpack` | 6 种格式解析（`zipfile`）+ overrides 复制 + 安装编排 | 安装确认/进度 |
| `PageDownloadInstall` 兼容性规则 | `*GetError`、`IsFabricApiCompatible` 等纯函数搬到后端 | 卡片式选择 UI |
| `McInstallManifest` | 版本目录下 `manifest.json` | 修改页对比 |

### 11.2 宿主约束与决策

- **宿主下载器不暴露分段/续传**（`download.fetch/start` 只给字节进度）。一比一移植 PCL 的多线程下载器
  需要后端**自己实现 HTTP 分段下载**：后端进程不被沙箱化，可以直接用 `http.client` 联网
  （`network` 权限只约束宿主 API，不约束后端进程），但会绕过宿主代理与镜像策略，需要后端自己
  读取 `host_info().mirrors` 并应用，并通过 `host_preferences` 跟随代理设置（只能拿到 `proxyMode`/
  `proxyConfigured`，拿不到地址——需在设置里让用户单独配置代理，或退化到系统代理）。
  详见 [08-implementation-plan.md](08-implementation-plan.md)。
- `http.request` 只给 UTF-8 文本且 512 KiB 上限，适合版本列表 JSON 与 API 调用，不适合文件下载。
- CurseForge API key 通过设置项（`secret` 字段）或环境变量提供，不写进清单；也可以用 `credentials.set` 存钥匙串。
- 下载目标在实例目录内（`filesystem = "own-instances"`），临时文件在扩展数据目录。

### 11.3 .NET/WPF 特有

1. CacheCow 磁盘缓存（ETag/Last-Modified）：Python 需自实现（按 URL+时间缓存 JSON），版本列表有 `ReloadTimeout`（60s）。
2. `HttpRequestMessage.Clone()`、`ResponseHeadersRead`、两段超时：`http.client` 直接重发，`readinto` 分块，`socket.settimeout` 分段计时。
3. `Thread.Interrupt()`：Python 用 `threading.Event` 取消。
4. `NetManager` 的调度线程与 `Interlocked` 限速：`threading` + 令牌桶。
5. `MyResourceItem`/`MyCard`/动画/虚拟化：Vue 组件 + CSS；`ToResourceItem()` 拆成"模型 → DTO → 组件"。
6. `Dialogs.SelectFile/SaveFile`：`pickFile`（frame 内）；"打开文件位置"需后端 `os.startfile`/`explorer /select,`。
7. `StrConv(..., SimplifiedChinese)` 繁→简：`zhconv`/`opencc`（纯 Python）。
8. `FileVersionInfo`（整合包找启动器 exe）：可选增强或放弃。
9. Newtonsoft `JObject` 动态索引：`dict`/dataclass；注意 JToken 隐式转换语义。
10. 嵌入资源：`OptiFineHashes.json`、`WikiEntries.txt`（`¨` 分隔条目、`|` 分隔字段、`@` 区分平台 slug、86 进制热度）、
    `ForgeInstaller`（注入器 jar）、`JavaWrapper.jar`、`LwjglUnsafeAgent.jar`、`Images\Blocks\*.png`——需作为包内文件随扩展分发。
11. MeloongCore 的 `FileUtils.ExtractToDirectory`（带进度与取消）、`Retrier`、`CryptographyUtils`、`PathUtils.IsParentOf`：Python 等价实现。

### 11.4 行为细节

1. `NetState` 8 态、`Sources`/`SourcesOnce` 两级源、Range 不支持检测（416 或 ContentLength 不等于剩余）、BMCLAPI 特殊待遇（403/429 不禁源、线程限频、禁多线程）、磁盘空间预检、已存在文件复用。
2. `ProgressWeight` 决定进度条比例；`NetFile.Progress` 非线性映射；全局速度加权平均。
3. `LoaderCombo` 的 `Block`/输入传递语义：`Block=False` 允许并行（整合包中"解压"与"下载 Mod"并行，"游戏安装"等待两者）。
4. 源自动切换的超时预算：10ms 轮询、按预算累加、全部失败时挑"最有效"异常。
5. 中文搜索两套策略与本地 `SearchSimilarity` 公式需逐行移植。
6. `IsLike` 与排序分公式需原样移植。
7. MurmurHash2 必须与 CF 指纹算法一致；更新判定规则（CF loader 严格相等、MC 版本精确匹配；MR loaders 序列相等；同 Hash 合并下载源并优先 MR）。
8. Mod 更新文件名对齐算法（去公共前后缀后替换）。
9. 整合包安全：overrides 路径越界校验、`!;` 字符禁止、rar 拒绝。
10. 缓存版本号迁移逻辑（`LocalModCacheVersion=21`）。
11. MCIM 镜像不支持 URL 编码后的文件名；Modrinth 追踪参数只加在 `cdn.modrinth.com`。
