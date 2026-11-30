# 实现计划

本文是基于前七份分析文档编写的实现计划：先定范围与架构决策，再给出后端/前端的模块划分
（组件化、便于复用与管理、避免单文件堆砌），最后是里程碑与验证方式。
**本轮只做分析与方案，不开始实现。**

参考资料：

- [01 Hanafubuki 扩展机制](01-hanafubuki-extension-mechanics.md)：宿主能做什么、不能做什么。
- [02 参考扩展](02-reference-extensions.md)：可照搬的项目骨架、Python/Vue 模式、打包与测试。
- [03 PCL 整体架构](03-pcl-overview.md)：代码分布、页面栈、配置位置、移植边界。
- [04 PCL 启动子系统](04-pcl-launch-subsystem.md)：版本、Java、账号、参数、进程、崩溃。
- [05 PCL 下载子系统](05-pcl-download-subsystem.md)：ModNet、下载队列、CurseForge/Modrinth、整合包。
- [06 PCL 实例与设置](06-pcl-instance-and-settings.md)：实例操作、设置系统、Mod 管理、导出。
- [07 PCL 骨架与 UI 组件库](07-pcl-shell-and-ui-kit.md)：主窗口、页面栈、动画、控件映射、frame 中不可实现的部分。

## 1. 目标与范围

**目标**：把 PCL 的功能与界面一比一移植到 Hanafubuki 扩展，界面风格改为 Hanafubuki 的
（复用其公开组件与界面套件，缺少的部分自行实现）。

**范围内**（一比一移植，不含开源版的 `RestrictMcDownload` 开关——下载链路完整移植）：

| 领域 | 内容 | 来源 |
| --- | --- | --- |
| 版本/实例 | 文件夹列表、版本扫描/解析/分类/卡片、收藏/隐藏/描述/图标、重命名/删除/补全文件/导出启动脚本、导出整合包 | [04](04-pcl-launch-subsystem.md) §2、[06](06-pcl-instance-and-settings.md) §1 |
| Java | 搜索/校验/排序/导入/移除、需求推断、自动选择、Mojang 清单下载 | [04](04-pcl-launch-subsystem.md) §3 |
| 账号 | 微软 Device Code、离线、统一通行证、Authlib-Injector；皮肤/披风 | [04](04-pcl-launch-subsystem.md) §10 |
| 启动 | 校验、补全文件、参数拼接、`process.run`、日志监视、崩溃分析 | [04](04-pcl-launch-subsystem.md) §5–§9 |
| 下载 | 版本列表（MC/OptiFine/Forge/NeoForge/LiteLoader/Fabric/Fabric API/OptiFabric）、镜像切换、多线程分段下载器、CurseForge/Modrinth 搜索/详情/依赖、整合包安装（6 种格式）、安装页/修改页/兼容性规则、本地 Mod 识别与更新 | [05](05-pcl-download-subsystem.md) |
| 设置 | 全局设置与版本独立设置的全部键（含 Java 列表、下载源、线程/限速、文件名格式） | [06](06-pcl-instance-and-settings.md) §2、§5 |
| Mod 管理 | 扫描、启用/禁用、删除、更新、从文件安装、搜索/筛选/多选 | [06](06-pcl-instance-and-settings.md) §4 |
| 帮助 | 帮助条目与详情（改为 Markdown） | [07](07-pcl-shell-and-ui-kit.md) §7.1 |
| 任务 | 下载任务、启动任务、任务列表页 | [05](05-pcl-download-subsystem.md) §6、[04](04-pcl-launch-subsystem.md) §11 |

**范围外**（由宿主承担或放弃）：

| 内容 | 原因 | 来源 |
| --- | --- | --- |
| 自绘窗口、标题栏、背景图/音乐、窗口显隐、任务栏进度、托盘、单实例、全局快捷键 | frame 无窗口控制 | [01](01-hanafubuki-extension-mechanics.md) §4.7、[07](07-pcl-shell-and-ui-kit.md) §8.2 |
| 主题色/透明度/主页自定义 XAML | 由 Hanafubuki 主题系统承担；XAML 不能承载 | [07](07-pcl-shell-and-ui-kit.md) §0、§8.2 |
| 联机（EasyTier） | 开源版不可用，依赖官方配置 | [06](06-pcl-instance-and-settings.md) §6 |
| 遥测、赞助、主题解锁、更新检查（PCL 自身）、内存优化、愚人节 | 非功能或开源版桩 | [03](03-pcl-overview.md) §6 |
| 注册表（设置、GPU 偏好、自定义变量） | 改为 JSON；GPU 偏好作为可选增强 | [06](06-pcl-instance-and-settings.md) §8.5 |
| `RestrictMcDownload` | **不移植**此开关 | [05](05-pcl-download-subsystem.md) |

## 2. 关键架构决策

### 2.1 实例 = Hanafubuki 的实例类型（`provider = "backend"`）

**决策**：每个 Minecraft 版本文件夹是一个 Hanafubuki 实例，类型
`io.github.licyk.minecraft-launcher:minecraft`（`types/minecraft.toml`）。

理由：Hanafubuki 的实例模型（[01](01-hanafubuki-extension-mechanics.md) §3）提供实例列表、
创建/导入/删除、组件路径管理、`management.sections` 页面、Home 卡片、Task Center 归属——
正是 PCL"版本"概念需要的宿主能力；`filesystem = "own-instances"` 让后端能读写实例目录，
`process.run` 的 cwd 也能落在实例目录内。

组件设计：

```toml
components = [
  { name = "core", label = "版本文件夹", defaultPath = "." },     # versions/<name>/，含 .json/.jar/-natives/PCL/
  { name = "game",  label = "游戏目录", external = "allowed" },     # PathIndie：隔离时 = core，否则 = .minecraft 根
  { name = "java",  label = "Java", external = "allowed",
    executable = { unix = "bin/java", windows = "bin/java.exe" }, rebuildable = false },
]
```

- `core` 是根（`core` 可以等于根），`versions/<name>/` 就是实例根；`PCL\Setup.ini`、`PCL\config.json`
  放在 `core/PCL/`，与 PCL 兼容。
- `game` 外部组件承载"版本隔离"：隔离实例的 `game` = `core`；非隔离实例的 `game` = 共享的 `.minecraft`
  根（用户文件夹，外部、不删除）。PCL 的 `PathIndie` 逻辑映射为"选择 `game` 还是 `core`"。
  **需要验证**：宿主是否允许两个组件指向同一目录（`game` = `core` 时）——若不允许，隔离实例的
  `game` 改为 `defaultPath = "."`、非隔离实例由后端按设置计算 `PathIndie`，不用组件表达。
- `java` 外部组件：用户可指向自己的 Java（`bin/java.exe`）；自动下载的 Java 放在实例目录内
  （`core/java/`，作为 `java` 组件的非外部默认路径），而不是 PCL 的 `.minecraft\runtime\`——后者
  超出实例目录，宿主不允许写入。设置中说明与 PCL 的 `.minecraft\runtime\` 不互通。

`install.parameters`：`minecraftVersion`（select，`optionsSource = "minecraftVersions"`，由
`launch_options` 提供列表）、`loaderType`（select：vanilla/forge/neoforge/fabric/optifine/liteloader）、
`loaderVersion`（select，`optionsSource = "loaderVersions"`，`visibleWhen` loaderType≠vanilla）、
`optifineVersion`/`fabricApi`/`optiFabric`（可选）、`isolation`（boolean，默认按全局设置）。
`install.steps` 省略，由 `install_plan` 规划（下载版本 JSON、客户端 jar、libraries、assets、加载器安装）。

`[[launch.parameters]]`：`account`（select，`optionsSource = "accounts"`）、`javaMode`/`javaRange`/`javaPath`、
`ramType`/`ramCustom`、`serverEnter`、`windowType`/`width`/`height`、`extraJvm`/`extraGame`、`gc`、
`skipAssetsCheck`、`disableModUpdate`——即 PCL 的 `Version*` 键，值经 `launch_values` 传给后端。
`[launch] preflight = true`：`launch_preflight` 做 PCL 的启动前校验（Java 兼容、版本状态、路径字符、登录有效）。

**启动游戏不走 `[[servers]]`**：Minecraft 不是 HTTP 服务，`readiness` 四种探针都不适用；
`process.run` 更贴合（Task Center 活动、`process.output` 回传日志、`process.cancel` 停止）。
`[[servers]]` 不声明。

`[management] operations = ["terminal", "update-check", "export-script", "fix-files", "export-modpack",
"install-modpack", "open-folder", "check-mod-updates", "update-mods"]`：标准操作 `terminal`（在 `game`
目录打开终端）与 `update-check`（`provider.checkUpdate` 比较 Mojang/加载器版本），其余为类型自己的操作
（`provider.manage.<op>`，可用 `[management.forms.<op>]` 声明表单）。`update` 操作**不声明**：Minecraft
实例的"更新"是修改版本（走修改页），不是重装。

`[[discovery]]`：`markers = ["<name>.json"]` 不可行（marker 是固定路径）。改为扫描 `.minecraft/versions/*`
时由后端 `instances.import`（`registerInstances = true`，`instances = "own-types"`）批量导入：
主页面"添加 .minecraft 文件夹"操作 → 后端枚举 `versions/` → 对每个版本 `instances_import`。
声明一个 `[[discovery]] markers = ["PCL/config.json"]` 作为可选签名（识别本扩展管理过的版本）。

### 2.2 "启动器"的界面形态

**决策**：

1. **一个 `pages` frame（`ui/index.html`，id `launcher`）作为主界面**，占满内容区，内部实现 PCL 的
   `PageType` 导航（启动 / 下载 / 设置 / 更多）与页面栈，布局用 `NavigationLayout` + `NavRail`/`NavList`，
   内容区用 `ScrollRegion`。这就是"整个启动器"的画布。
2. **`management.sections` frames**（挂在每个实例上）：`overview`（总览：版本信息、快捷方式、操作）、
   `settings`（版本独立设置）、`mods`（Mod 管理）、`export`（导出整合包）。这四个页面**只处理
   `context.instanceId` 指定的实例**，由应用的实例管理页承载。
3. **`home.sections` schema 面板**（`placement = "status"`）：当前选中实例的"启动"卡（版本名、账号、
   启动按钮、启动进度），让用户不进页面也能启动。`ui.panel.action` 触发启动，`ui.emit` 推送进度。
4. **`settings.sections`**：全局设置里放扩展级设置（下载源、线程/限速、默认 `.minecraft` 文件夹、
   CurseForge API key、微软 Client ID）；PCL 的"启动设置"（内存、Java 列表、窗口大小等）放在主界面
   的"设置"页，因为它们需要更复杂的 UI（Java 列表管理、内存条）。
5. **`dialogs` frame**：确认/输入/选择对话框的统一入口（替代 `MyMsgBox` 三件套），由各页面
   `openDialog("prompt", { title })` + `closeDialog(result)` 使用。
6. **`taskCenter.tabs`**：可选的"任务"schema 面板（`tasks` 块，`own = true`），让 Task Center
   显示本扩展的下载/启动活动。

### 2.3 下载器：后端自实现多线程分段下载

**决策**：移植 PCL 的 `NetFile`/`NetThread`/`NetManager`（[05](05-pcl-download-subsystem.md) §6），
用 Python `http.client` 直接联网；**不使用**宿主的 `download.fetch`（不暴露分段/续传，无法一比一）。

理由：用户要求下载链路一比一移植；宿主下载器只给字节进度。后端进程不被沙箱化，可以直接联网。
代价：绕过宿主代理与镜像策略。缓解：`activate` 时读 `host_info().mirrors` 与 `host_preferences()`
（只能拿到 `proxyMode`/`proxyConfigured`，拿不到地址），在设置中提供"代理地址"字段（`secret`）
供用户填写；Mojang/GitHub 镜像从 `host_info().mirrors` 读取并映射为 PCL 的 `ToolDownloadSource` 选项。
`http.request` 仍用于小的 JSON API（版本列表、Modrinth/CurseForge 查询），因为它走宿主代理与白名单。

### 2.4 设置存储：统一 JSON，键名兼容

**决策**：后端在扩展数据目录维护 `settings.json`（全局，键名 = PCL 的 `Launch*`/`Tool*`/`Login*`）
与每个实例 `core/PCL/config.json`（版本独立，键名 = PCL 的 `Version*`）。不使用 Hanafubuki 的
`schemas/settings.json` 存放这些键（它适合少量扩展级设置，不适合上百个键与实例作用域）。
`schemas/settings.json` 只放扩展级：默认 `.minecraft` 文件夹（path）、CurseForge API key（secret）、
微软 Client ID（secret/text）、代理地址（secret）、下载源镜像偏好。

令牌：微软 refresh token、Nide/Auth 密码用 `credentials.set`（钥匙串）；可选读取 PCL 的 DES 加密值做迁移。

### 2.5 账号：Device Code 由后端发起

**决策**：微软登录用 PCL 的 Device Code 流程（后端 POST `login.microsoftonline.com`，前端弹窗显示
`user_code` 并轮询后端状态），不用宿主的 `auth.begin/open/callback`（那是 loopback 重定向流，与 PCL 不同）。
`network` 白名单包含微软/Xbox/Mojang 主机。统一通行证与 Authlib-Injector 的 `/authenticate`/`/refresh`/`/validate`
由后端直接请求。

### 2.6 崩溃分析与窗口监视

**决策**：崩溃分析纯翻译（读取 `crash-reports/`、`logs/`、`process.output` 缓冲）。
Win32 窗口枚举/改标题/最大化（`EnumWindows`/`SetWindowText`/`ShowWindow`）作为**可选增强**
（`ctypes`，仅 Windows，失败时静默），不阻塞主流程；"游戏窗口出现"的判定改为日志关键字
（PCL 的 `GameLog` 5 级进度）+ `process.exit`。

### 2.7 帮助与自定义主页

帮助条目改为 Markdown（`MarkdownDocument` 渲染），内容由后端从包内 `help/` 读取并做
`ArgumentReplace` 等价替换；搜索用移植的 `SearchSimilarity`。PCL 的自定义 XAML 主页**不移植**
（安全边界），改为"主页预设"的 Markdown/声明式卡片。

## 3. 后端模块划分（Python 包 `backend/mc_launcher/`）

原则：按领域分模块，每个模块一个职责，单文件 ≤ 600 行代码（参考 Hanafubuki 的
`module-size-policy`）；纯逻辑（解析、规则、算法）与 I/O 分离，便于测试。Handler 只做路由与组装。

```
backend/
├── main.py                         # fd 保护 + 延迟导入 + run_guest(Backend())
└── mc_launcher/
    ├── __init__.py
    ├── app.py                      # Backend(Handler)：路由到各模块；持依赖容器；线程安全
    ├── container.py                # 依赖容器：paths、settings、http、downloader、tasks、accounts、instances
    ├── settings/
    │   ├── store.py                # 全局/实例 JSON 设置读写（键名兼容 PCL），on_changed
    │   ├── defaults.py             # 全部设置键的默认值与类型（照搬 Settings.vb Entries）
    │   └── migrate.py              # 可选：从 PCL 的 Setup.ini/注册表导入
    ├── mcversion/
    │   ├── model.py                # McVersion：三段式、Drop、Loader 识别（照搬 McVersion.cs）
    │   ├── compare.py              # MCUtils.CompareVersion、ValueRange
    │   └── fools.py                # 愚人节版本映射与描述
    ├── instance/
    │   ├── model.py                # McInstance：路径、PathIndie、状态、DisplayType、Logo
    │   ├── scan.py                 # versions/ 枚举、缓存哈希、分类与排序（卡片）
    │   ├── json_merge.py           # 版本 JSON 读取、inheritsFrom/patches 合并、jar version.json
    │   ├── operations.py           # 重命名/删除/收藏/描述/图标/隐藏/补全文件/导出脚本
    │   ├── lock.py                 # 实例锁（路径集合）
    │   └── folders.py              # .minecraft 文件夹列表（LaunchFolders）、launcher_profiles.json
    ├── java/
    │   ├── detect.py               # Java 校验（-XshowSettings）、候选目录搜索、排序
    │   ├── requirement.py          # GetJavaRequirement 约束表
    │   ├── select.py               # SelectOrDownloadJava
    │   └── mojang.py               # Mojang java-runtime 清单解析与下载计划
    ├── auth/
    │   ├── ms.py                   # 微软 Device Code + XBL + XSTS + MCS
    │   ├── yggdrasil.py            # Nide / Authlib-Injector（authenticate/refresh/validate）
    │   ├── offline.py              # 离线 UUID（McSkinSex、LegacyUuid）
    │   ├── store.py                # 账号列表、令牌（credentials）、当前选择
    │   └── skin.py                 # 皮肤/披风获取与上传
    ├── launch/
    │   ├── precheck.py             # 启动前校验
    │   ├── libraries.py            # McLibListGetWithJson、rules、McJsonRuleCheck
    │   ├── assets.py               # assets 索引与对象列表
    │   ├── arguments.py            # JVM/游戏参数拼接、GC、编码、JLW/LUA、占位符替换、去重
    │   ├── natives.py              # natives 解压
    │   ├── runner.py               # process.run 调用、WatchTask（日志缓冲、进度、崩溃判定）
    │   ├── windows.py              # 可选：ctypes 窗口枚举/改标题
    │   ├── crash/
    │   │   ├── collect.py          # 日志收集/导入/分类/截取
    │   │   ├── rules.py            # Crit1/2/3 规则表
    │   │   ├── stack.py            # 堆栈关键词、Mod 名识别
    │   │   └── report.py           # 结果文案与导出报告
    │   └── batch.py                # 导出 .bat 启动脚本
    ├── download/
    │   ├── net.py                  # HTTP 客户端封装（重试/多路并发/UA/x-api-key/超时）
    │   ├── sources.py              # 源顺序、镜像重写（DlSource*）、源自动切换
    │   ├── segmented.py            # NetFile/NetThread/NetManager 的分段下载器（含限速/续传/合并/校验）
    │   ├── tasks.py                # LoaderTask/LoaderCombo 语义的任务图与进度权重
    │   ├── queue.py                # 下载队列（单 worker，可取消）+ throttle
    │   ├── mojang.py               # 版本列表（Mojang/BMCLAPI）、客户端 jar、DlClientFix
    │   ├── loaders.py              # OptiFine/Forge/NeoForge/LiteLoader/Fabric/Fabric API/OptiFabric 列表与安装
    │   ├── modpack.py              # 6 种整合包格式解析与安装
    │   ├── install.py              # McInstallRequest/McInstallLoadersGet/MergeJson/Manifest/修改页
    │   └── compat.py               # 安装页兼容性规则（*GetError、IsFabricApiCompatible…）
    ├── resources/
    │   ├── project.py              # ResourceProject/ResourceVersion（CF/MR 解析、IsLike、排序分）
    │   ├── search.py               # ResourceSearcher（并发、中文转换、去重、分页）
    │   ├── wiki.py                 # WikiEntries 数据（JSON）与相似搜索
    │   ├── fingerprints.py         # MurmurHash2（CF）、SHA1（MR）
    │   ├── local_mods.py           # LocalResourceFile/Loaders：扫描、匹配、更新检查
    │   ├── mod_ops.py              # 启用/禁用/删除/安装/更新 Mod
    │   └── export.py               # PageInstanceExport：规则引擎、modrinth.index.json、打包
    ├── help/
    │   ├── entries.py              # 帮助条目索引、搜索
    │   └── markdown.py             # 帮助内容读取与替换标记
    ├── util/
    │   ├── fs.py                   # 安全解压（路径越界校验）、原子写、回收站删除、短路径
    │   ├── hash.py                 # FileChecker（按长度选算法）
    │   ├── search.py               # SearchSimilarity、Search
    │   ├── ini.py                  # Setup.ini 读写（兼容 PCL）、options.txt KV
    │   ├── ziputil.py              # zip 读（jar version.json、整合包）
    │   ├── platform.py             # 内存、OS 版本、编码、进程创建标志
    │   └── i18n.py                 # locales 读取与 frame 字符串下发
    └── tasks/
        ├── manager.py              # Task Center 活动（tasks_begin/update/finish）、ui.progress
        └── events.py               # emit_state 节流、emit_frame 事件
```

每个模块只暴露少量函数/类；`app.py` 的 `frame_call/ui_call/panel_*`/provider 方法按 `method` 路由
到 `instance.operations`、`java.select`、`launch.runner` 等模块，不写业务逻辑。

## 4. 前端模块划分（`web/src/`）

原则：复用 Hanafubuki 组件包（[01](01-hanafubuki-extension-mechanics.md) §4.4）与 kit class；
样式只写布局；一个组件一个文件；composable 作为单一 store；i18n 字符串由后端从 `locales/*.json`
下发（B 的做法）；纯逻辑放 `model.ts`/`format.ts` 并用 vitest 测试。

```
web/src/
├── main.ts                         # createApp(View).use(frameUi(frame)).mount
├── pages.ts                        # PAGES + currentPage()
├── App.vue                         # 壳：错误 InfoBar + 刷新 + <slot/>
├── env.d.ts、style.css
├── types.ts                        # 与后端应答对应的 TS 类型
├── format.ts                       # 字节/速度/百分比/时间
├── i18n.ts                         # locale、t()、后端 strings 合并
├── api/
│   ├── client.ts                   # call<T>() 封装、describeFailure、防竞态
│   ├── state.ts                    # useLauncherState()：onState/ready/state() 顺序、节流快照
│   └── dialogs.ts                  # prompt/confirm/select 的 Promise 封装（openDialog）
├── stores/                         # 模块级单例 store
│   ├── useAccounts.ts
│   ├── useInstances.ts             # 文件夹、版本卡片、当前选择
│   ├── useJava.ts
│   ├── useLaunch.ts                # 启动任务状态、进度、日志
│   ├── useDownloads.ts             # 任务列表、速度、限速
│   ├── useResources.ts             # 搜索请求/结果/分页/详情
│   ├── useSettings.ts              # get/patch/reset（全局 + 实例）
│   └── useMods.ts                  # 本地 Mod 列表、筛选、选择、更新
├── screens/                        # 每页入口：<App><XxxView/></App>
│   ├── LauncherPage.vue（pages 槽主页面）
│   ├── OverviewPage.vue、InstanceSettingsPage.vue、ModsPage.vue、ExportPage.vue（management.sections）
│   └── PromptPage.vue（dialogs）
├── views/                          # 内容视图
│   ├── LaunchView.vue              # 启动页：版本/账号选择、启动按钮、进度
│   ├── VersionSelectView.vue       # 文件夹列表 + 版本卡片
│   ├── DownloadView.vue            # 搜索/结果/详情/安装/修改
│   ├── SettingsView.vue            # 全局设置（启动/下载/其他）
│   ├── TasksView.vue               # 任务管理
│   ├── MoreView.vue                # 帮助/关于
│   ├── OverviewView.vue、InstanceSettingsView.vue、ModsView.vue、ExportView.vue
│   └── PromptView.vue
├── components/
│   ├── layout/                     # NavRail、PageStack 路由、标题栏内导航
│   ├── instance/                   # VersionCard、FolderList、InstanceBadge（状态/加载器）、IconPicker
│   ├── launch/                     # LaunchProgress、AccountPicker、SkinAvatar、RamBar
│   ├── download/                   # SearchBar、ResourceItem、ResourceDetail、LoaderCards、InstallWizard、CompareTable
│   ├── mods/                       # ModItem、ModFilter、ModSelection
│   ├── settings/                   # SettingRow（useSetting）、JavaListEditor、SliderWithHint
│   ├── tasks/                      # TaskItem、TaskProgress
│   └── feedback/                   # Toast 队列（Hint）、LoaderBlock（<400ms 规则）
└── *.test.ts                       # 纯逻辑测试
```

组件映射遵循 [07](07-pcl-shell-and-ui-kit.md) §6.3：`MyCard`→`surface-card` + `PanelHeader`/`CardHeader`
（折叠用 `BaseCollapsible`）、`MyListItem`→`BaseSelectableList`/`NavList`/`ChoiceCard`、`MyTextBox`→`BaseInput`
+`FormField`、`MyComboBox`→`BaseDropdown`、`MyHint`→`InfoBar`、`MyLoading`→`AsyncRegion`、
`MyMsgBox`→`BaseDialog`/`ConfirmDialog`/`TextPromptDialog`（异步）、`MySlider`→`BaseSlider`、
版本列表→`VersionEntryList`、日志→`LogViewer`、事实→`DescriptionList`。自行实现：toast 队列、
悬浮附加按钮、Java 列表编辑器、内存条、图标网格选择器、安装向导卡片。

## 5. 数据流与通信

- **拉**：页面 `call(method, params)` → `frame_call` → 模块 → JSON 应答。复杂列表（搜索结果、版本卡片）
  分页/按需加载；详情页按需拉取。
- **推**：后端 `emit_state({...})` 全量状态（当前实例、账号、Java、启动任务、下载任务摘要），节流 0.25 s；
  页面 `onState` + 显示时 `state()`。实例管理页用 `emit_frame(frame, event, payload, instance_id)` 推送
  实例级事件（Mod 更新完成、导出进度）。
- **任务**：下载/启动/导出/Mod 更新都用 `tasks_begin/update/finish` 登记 Task Center 活动，
  `tasks.cancel` 通知 → 取消；页面内进度用 `ui.progress`（`showOnHome`/`showOnManage`）。
- **对话框**：前端 `openDialog("prompt", { title })` → `PromptPage`（dialogs frame）→ `closeDialog(result)`；
  需要后端参与的（如"存在文件冲突"）先 `call` 再弹。
- **设置**：扩展级用 `getSettings/patchSettings`；PCL 键用 `call("settings.get"/"settings.patch", { scope, instanceId })`。

## 6. 里程碑

每个里程碑独立可验证；后端纯逻辑模块先于 I/O；前端页面在后端接口稳定后接入。

| # | 里程碑 | 内容 | 验证 |
| --- | --- | --- | --- |
| M0 | 骨架 | 清单、`types/minecraft.toml`、`backend/main.py` + `app.py` 路由、`web/` Vite 多页构建、`scripts/package.py`、测试夹具（FakeHost、ExtensionGuest） | 开发链接可加载；`initialize/activate/shutdown` 通过协议测试；打包 zip 通过 `test_package` |
| M1 | 设置与实例模型 | `settings/*`、`mcversion/*`、`instance/{model,scan,json_merge,folders,lock}` | 单元测试：版本解析（录制 fixture）、分类、缓存；`frame_call` 列出文件夹与版本卡片 |
| M2 | Java 与账号 | `java/*`、`auth/*` | Java 搜索/校验（本机 fixture）；Device Code 用录制应答模拟；离线 UUID 单元测试 |
| M3 | 下载器与版本列表 | `download/{net,sources,segmented,tasks,queue,mojang}` | 本地 HTTP 服务器：分段、续传、限速、失败切换、校验；版本列表（录制 manifest） |
| M4 | 安装与补全 | `launch/{libraries,assets}`、`download/{loaders,install,compat}`、`install_plan` | 对录制版本 JSON 生成下载清单；安装计划通过宿主校验；`DlClientFix` 补全 |
| M5 | 启动与崩溃 | `launch/{precheck,arguments,natives,runner,batch}`、`launch/crash/*` | 参数拼接 golden（对照 PCL 输出）；`process.run` 启动一个假游戏脚本；崩溃规则单元测试 |
| M6 | 资源搜索与 Mod 管理 | `resources/{project,search,wiki,fingerprints,local_mods,mod_ops}` | MurmurHash2 对照已知值；搜索去重/排序；本地 Mod 识别与更新判定 |
| M7 | 整合包与导出 | `download/modpack.py`、`resources/export.py` | 6 种格式的 fixture 解析；导出 `modrinth.index.json` 与规则引擎 |
| M8 | 前端主页面 | `pages` frame：启动页、版本选择、下载、设置、任务、帮助 | vitest 纯逻辑；`vue-tsc`；手工走查 |
| M9 | 实例管理页与 Home 面板 | `management.sections` 四页 + `home.sections` schema 面板 + `dialogs` | 实例页随实例切换；Home 卡启动；面板状态推送 |
| M10 | 打磨与发布 | i18n 完整性、`check_frame_keys`、主题/深色模式、减少动画、`latest.json`、README | `test_manifest`/`test_package` 全绿；发布流程演练 |

## 7. 验证方式

- **后端单元测试**：纯逻辑模块用录制的 fixture（Mojang manifest、版本 JSON、CF/MR 应答、崩溃日志），
  不联网；算法（MurmurHash2、`McVersion`、`SearchSimilarity`、参数拼接）有 golden 对照。
- **后端 dispatch 测试**（`tests/test_dispatch.py`）：直接经 SDK 的 `_reply` 驱动 Handler，覆盖
  `initialize → activate → frame_call → ui.state → shutdown` 与错误映射。**为什么不是进程测试**：
  参考扩展的 `ExtensionGuest`（`pykardia.hmr` 的 `GuestHost`）在本机的 pykardia 上，`CALL` 阶段的
  host 调用一律得到 "host calls are unavailable while reading module metadata"（`GuestHost._ctx`
  在 CALL 期间为 `None`），`initialize` 能过而 `activate` 不能；这是夹具与该 pykardia 版本的
  不兼容，不是后端的问题。装上匹配的 `pykardia[host]` 后可恢复进程测试。
- **下载器测试**：A 的本地 HTTP 服务器（慢速分块、失败码、Range 支持/不支持）。
- **前端**：`vue-tsc --noEmit`；vitest 测 `model.ts`/`format.ts`/store 的纯逻辑；
  `test_package` 检查无内联脚本、import 全相对、无 `fetch(`、kit 样式顺序、无符号链接。
- **手工**：开发链接安装 → 版本扫描 → 下载一个版本 → 启动（用假 Java 脚本验证参数）→ Mod 搜索/下载 → 导出。

## 8. 风险与待验证项

| 风险 | 影响 | 应对 |
| --- | --- | --- |
| 宿主对组件指向同一目录（`game` = `core`）的校验 | 实例类型设计 | M0 用一个最小类型验证；不允许则 `game` 不作为组件，`PathIndie` 由后端计算 |
| `process.run` 的 stdout 缓冲上限 | 长时间游戏日志可能截断 | 只保留尾部用于崩溃分析；完整日志由游戏自己写 `logs/latest.log` |
| 后端自建下载绕过宿主代理 | 用户在代理后无法下载 | 设置中提供代理地址；默认读系统代理（`urllib` 的 `getproxies()`） |
| CurseForge API key 的获取 | 搜索/指纹匹配不可用 | 设置项（secret）；无 key 时禁用 CF 源并提示 |
| Python 3.15 的第三方 wheel | `psutil`/`pycryptodome`/`zhconv` 可能缺失 | 优先纯 Python（`ctypes` 取内存、`zhconv` 纯 Python、DES 仅迁移用并标记可选） |
| Win32 窗口操作在清洗环境下不可用 | 最大化/改标题失效 | 可选增强，失败静默 |
| 实例数量多时 `instances.import` 逐个调用慢 | 添加 `.minecraft` 文件夹等待久 | 后端并行调用 + 进度上报；首次导入后由宿主管理 |
| 页面高度与菜单溢出 | 设置页长、下拉菜单可能被裁剪 | 固定高度的日志区；菜单打开时保持页面高度稳定 |

## 9. 下一步

按 M0 开始实现：先搭骨架与测试夹具，用一个最小实例类型验证 §2.1 的组件设计与 §8 的第一个风险，
再按里程碑推进。每个里程碑结束时同步更新 `docs/` 中对应文档的实现偏差。

## 10. 实现进度（截至 0.1.0）

| 里程碑 | 状态 | 提交 |
| --- | --- | --- |
| M0 骨架 | 完成 | `a4fbc46` |
| M1 设置与实例模型 | 完成 | `a4fbc46`、`1f7949c` |
| M2 Java 与账号 | 完成（Java 探测/需求/选择、离线与微软设备码、Nide/Auth 设置项） | `1f7949c`、`a4fbc46` |
| M3 下载器与版本列表 | 完成（分段、续传、源切换、校验、取消） | `ccc5d31` |
| M4 安装与补全 | 完成（版本清单、加载器列表、补全客户端/库/资源/natives） | `84a8c0d`、`ccc5d31` |
| M5 启动与崩溃 | 完成（参数、natives、process.run、输出监视、崩溃规则与报告） | `0e69335` |
| M6 资源与 Mod 管理 | 完成（双平台搜索、详情、下载、指纹匹配、更新入队） | `1c328b1`、`ceb70cf` |
| M7 整合包与导出 | 完成（6 种格式、overrides、Modrinth 导出） | `84a8c0d` |
| M8 前端主页面 | 完成（启动、下载、任务、崩溃提示） | `1c328b1`、`0e69335` |
| M9 实例页与 Home 面板 | 完成（总览、版本设置、Mod、导出、Home 状态卡） | `ceb70cf` |
| M10 打磨与发布 | 进行（locale 自检、README、打包；发布演练待做） | `ceb70cf` |

与计划的偏差，如实记录：

- **协议级进程测试未启用**：见 §7 的说明，本机 pykardia 在 `CALL` 阶段拒绝 host 调用。
  改用 `tests/test_dispatch.py` 经 SDK 的 `_reply` 覆盖同一条 dispatch 路径。
- **加载器安装**：Fabric 直接取官方 profile（不跑安装器）；Forge/NeoForge/OptiFine 只把
  安装器下载入队并给出参数，尚未真正执行 `java -jar` 安装（需要 Java 与后续步骤串联），
  LiteLoader 给出"手动安装"的说明。
- **Java 自动下载**：需求推断与选择已完成，Mojang java-runtime 的自动下载尚未实现
  （`java/` 目前只有探测、需求与选择）。
- **实例导入**：通过 `instances.import` 逐个版本导入，`[[discovery]]` 只声明了
  `PCL/config.json` 一个签名。
