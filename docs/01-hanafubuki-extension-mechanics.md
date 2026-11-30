# Hanafubuki 扩展机制分析

本文是 Minecraft 启动器扩展的宿主侧依据：一个扩展能做什么、不能做什么、以何种方式
运行、如何与界面通信。内容来自 Hanafubuki 仓库（`E:\PrivateData\GitRepositories\ai\Hanafubuki-dev`，
版本 0.4.18）的规则文档与 SDK 源码：

- `AGENTS.md`、`docs/rules/extensions.md`、`docs/rules/extension-protocol.md`、
  `docs/rules/instance-types.md`、`docs/rules/lifecycle.md`
- `sdk/python/hanafubuki_extension/{backend,guest,protocol}.py`、`sdk/frame/frame.d.ts`、
  `sdk/ui/ui.d.ts`、`sdk/interfaces/{backend,frontend}/`

文中行号以该仓库当前工作树为准。

## 1. 一个扩展是什么

一个扩展是一个带 `hanafubuki-extension.toml` 清单的版本化包，由用户安装。它可以贡献：

- **实例类型**（`contributes.instanceTypes`）：声明式 TOML 描述符，或由后端规划的
  `provider = "backend"` 类型；
- **实例预设**（`contributes.presets`）、**设置表单**（`contributes.settings`）、
  **字符串**（`contributes.locales`）；
- **界面**（`contributes.ui`）：`schema` 面板（由应用渲染）或 `frame` 页面（扩展自己写的 HTML）；
- **后端**（`[backend]`）：每个操作系统一个程序，或在应用托管 Python 上运行的脚本。

扩展代码**永远不在应用进程内运行**：后端是独立的进程，页面只在沙箱 frame 中渲染
（`docs/rules/extensions.md` 开篇）。

### 1.1 清单（manifest）

```toml
schema = 1
id = "io.github.licyk.portable-downloader"   # 反向 DNS，[a-z0-9-] 以点连接
name = { en = "…", zh = "…" }               # 文本或按语言
version = "0.4.0"                            # semver
publisher = "licyk"
license = "GPL-3.0-only"
description = { en = "…", zh = "…" }

[engines]
hanafubuki = ">=0.4.16, <0.5"                # 应用版本范围
api = 2                                      # 有后端必填；Kardia 进程 guest

[update]
url = "https://github.com/…/releases/latest/download/latest.json"

[backend]
python = "backend/main.py"                   # 或 command = { windows = "bin/ext.exe", … }
requirements = "requirements.txt"
sdWebuiAllInOne = true                       # 可选：允许 import 内置启动器代码

[permissions]
instances = "own-types"                      # none | read | own-types | all
filesystem = "own-instances"                 # extension-data（默认）| own-instances
network = ["piston-meta.mojang.com", "*.example.org"]
processes = true                             # process.run / process.cancel
registerInstances = true                     # instances.scan / instances.import
management = "read"                          # none | read | confirm

[contributes]
instanceTypes = "types/*.toml"
settings = "schemas/settings.json"
locales = "locales/{locale}.json"
ui = [
  { slot = "pages", kind = "frame", entry = "ui/index.html", id = "launcher", title = { en = "…", zh = "…" } },
  { slot = "management.sections", kind = "frame", entry = "ui/overview/index.html", id = "overview",
    title = { en = "Overview", zh = "总览" }, icon = { lucide = "info" }, group = "minecraft",
    groupTitle = { en = "Minecraft", zh = "Minecraft" }, order = 10 },
]
```

清单解码是**宽容**的（未知字段被忽略），但每个问题都是 `ExtensionIssue`，有问题的清单
不能安装。检查项：schema 为 1；id、version、每个范围合法；不依赖自己；每个贡献路径
在包内相对（无 `..`、无根、`/` 分隔）；`[backend]` 的 `command` 与 `python` 互斥；
`network` 项是主机名或 `*.` 后缀；`ui` 条目的 `slot`/`kind`/`source`/`entry` 合法
（`docs/rules/extensions.md`，The manifest）。

`engines.hanafubuki` 范围不满足或 `api` 不是 2 时，扩展**仍可安装**，列为 `incompatible`
并给出原因（`ExtensionManifest::incompatibility`）。

### 1.2 包的布局与打包

包根目录就是清单所在目录。一个扩展仓库通常把**包内文件**与**开发文件**放在一起，
由打包脚本只打包前者（见 [02-reference-extensions.md](02-reference-extensions.md) §6）：

| 包内（打进 zip） | 仅开发仓库 |
| --- | --- |
| `hanafubuki-extension.toml`、`README.md`、`LICENSE`、`requirements.txt` | `web/`（Vite 源码、`node_modules`） |
| `backend/`、`launcher/`、`types/`、`images/` | `tests/`、`scripts/` |
| `schemas/`、`locales/`、`ui/`（**构建产物提交进 git**） | `pyproject.toml`、`.gitignore` |

应用以**开发链接**方式读取仓库根时，目录内**任何符号链接都会被拒绝**，所以 `web/`
必须用 `bin-links=false` 安装依赖（两个参考扩展的 `web/.npmrc` 都是如此）。

### 1.3 存储布局

`AppPaths::extensions_dir`（`data/extensions`）下：

| 路径 | 内容 |
| --- | --- |
| `<id>/<version>/` | 安装版本包，安装后不再改动 |
| `<id>/settings.json` | 设置值 |
| `<id>/data/` | 后端工作数据（`HANAFUBUKI_EXTENSION_DATA`，`storage.path`） |
| `<id>/data/python-packages/cp<major><minor>/` | Python 后端的 requirements |
| `<id>/backend.log` | 后端日志（stderr 与 `log.write`），1 MiB 轮转 |
| `state.json` | 已安装、版本、启用、崩溃循环标记 |
| `updates.json` | 更新检查结果 |

## 2. 后端：Python Handler 与宿主 API

### 2.1 进程与传输

`[backend] python = "backend/main.py"` 由应用以**托管 Python**运行：
`<python> <version dir>/main.py`，工作目录为包目录；`PYTHONPATH` 含 SDK 与（可选）
内置启动器代码；环境被清洗（只保留 `PATH`、`HOME`、`APPDATA` 等基础变量）并设置
`PYTHONUTF8=1`、`PYTHONUNBUFFERED=1`、`PYTHONDONTWRITEBYTECODE=1`。
协议是 Kardia 进程 guest（`kardia-guest/3`）：stdin/stdout 上的换行分隔 JSON，
单帧上限 4 MiB；stderr 进日志。

**stdout 是协议**。任何第三方库或子进程直接写 fd 1 都会破坏协议帧，所以会派生子进程的
后端应像 portable-downloader 那样把 fd 1 复制给协议、把真正的 stdout 重定向到 stderr
（见 [02-reference-extensions.md](02-reference-extensions.md) §2.1）。

Python 后端的 requirements 在 row 挂载前由应用安装到 `<data>/python-packages/cp<major><minor>/`；
解释器是应用的（默认 3.15），没有 wheel 的编译依赖会让后端起不来——用环境标记规避
（`docs/rules/extensions.md`，Python backends）。

### 2.2 Handler

后端子类化 `hanafubuki_extension.Handler` 并调用 `run_guest(handler)`
（`sdk/python/hanafubuki_extension/backend.py:580-1053`）。Kardia 在**独立线程**上
运行每个请求，通知按顺序在调度线程上送达，两者都能调用 host；所以 Handler 的方法
必须假定被并发调用，共享状态要加锁。

| 方法 | 何时调用 | 返回 |
| --- | --- | --- |
| `initialize(host, params)` | 第一次 | `{protocolVersion, hooks, tools}`；`params` 含 extension/permissions/dataDir/locale |
| `activate` / `deactivate` / `shutdown` | row 挂载 / 停止 / 有序关闭 | — |
| `migrate(host, from_version)` | 更新后，仅当 `initialize` 宣告 | — |
| `uninstall(host)` | 卸载前，仅当宣告 | — |
| `validate_spec(host, type_id, values, instance=None)` | 创建/导入/修改实例前 | `{参数名: 问题}`，`{}` 表示通过 |
| `install_plan(host, type_id, kind, values, instance, *, recreate_components=None)` | 安装/重装/更新 | `steps` 列表（声明式 step 文档） |
| `launch_preflight(host, type_id, values, launch_values, instance)` | `[launch] preflight = true` 时每次启动 | 抛 `RpcError` 拒绝 |
| `launch_options(host, type_id, instance)` | 表单的 `optionsSource` | `{source: [选项]}` |
| `launch_plan(host, type_id, role, port, values, instance, *, launch_values=None)` | 角色无静态 `command` | `{argv, env}` |
| `check_update(host, type_id, values, instance)` | 类型声明 `update-check` | `{current, latest, hasUpdate, notes?, components?}` |
| `manage(host, type_id, operation, instance, *, values=None)` | 类型自己的操作 | notice 或 `{steps, notice?}` |
| `maintenance(host, type_id, operation, instance, *, values)` | `[[contributes.maintenanceOperations]]` | 同上 |
| `panel_query(host, panel, block, context)` | schema 面板读取 | 块数据 |
| `panel_action(host, panel, action, values, context, row=None)` | 面板按钮 | notice |
| `frame_call(host, frame, method, params, context)` | 页面 `call()` | 任意 JSON |
| `ui_state(host, context)` / `ui_call(host, action, args, context)` | 覆盖任一即宣告 hook `ui` | 状态 / 应答 |
| `service(host, method, caller, params)` | 依赖扩展的调用或 MCP 工具 | 结果 |
| `request(host, method, params)` | 其它 | 结果 |
| `notification(host, method, params)` | 宿主事件、`process.output`、`process.exit`、`tasks.cancel`、`ui.prompt.result` | — |
| `diagnostics_collect` / `diagnostics_collect_instance` / `health_check` | 诊断 | 文档 |
| `model_catalog_list` / `model_catalog_resolve` | 模型目录 | — |

未覆盖的 provider 方法默认抛 `METHOD_NOT_FOUND`。`hooks()` 自动检测：覆盖
`activate/deactivate/migrate/uninstall` 任一即宣告；覆盖 `ui_state` 或 `ui_call`
即宣告 `ui`（`backend.py:591-606`）。

### 2.3 Host

`host` 可以在请求线程或后台线程上使用（`Host` 保存一个 detached 通道，
`backend.py:131-160`）。`host.cancelled()` 只在请求线程内有意义。

| 类别 | 方法 | 需要的权限 |
| --- | --- | --- |
| 信息 | `host_info()`、`host_preferences()`、`storage_path()`、`runtime_status()`、`runtime_resolve()` | 无（resolve 需 `processes`） |
| 设置 | `settings_get()`、`settings_patch(params)` | 无（只能读写自己声明的字段） |
| 实例 | `instances_list()`、`instances_get()`、`instances_of_type()`、`instance_configuration(id)` | `read` / `own-types` / `all` |
| 发现 | `instances_scan(path)`、`instances_import(params)` | `registerInstances`（import 还需 `own-types` 或 `all`） |
| 服务器 | `servers_status()` | `own-types` 或 `all` |
| Webview | `webview_pages/show/close/reload/navigate` | `own-types` 或 `all` |
| 进程 | `process_run(argv, cwd, env, instanceId?, useHostProxy?)` → `taskId`、`process_cancel(taskId)` | `processes` |
| 网络 | `http_request(params)`、`download_fetch/start/status/cancel` | `network` 主机匹配 |
| 任务 | `tasks_begin(title, instanceId?)`、`tasks_update`、`tasks_finish` | 无 |
| 进度 | `ui_progress(params)`、`ui_notify(params)`、`ui_task_center_open(tab)` | 无 |
| 提问 | `ui_prompt(params)` → 应答经 `ui.prompt.result` 通知 | 无 |
| 登录 | `auth_begin(loopback)`、`auth_open`、`auth_callback`、`auth_end` | `network` |
| 凭据 | `credentials_get/set/delete(account, key)` | 无（系统钥匙串，按扩展隔离） |
| 事件 | `events_subscribe({topics})`：`settings/preferences/instance/server/task` | 视主题 |
| 推送 | `emit_state(state, instance_id?)`、`emit_frame(frame, event, payload, instance_id?)` | 需 hook `ui` / 自己的 frame |
| 工具 | `list_tools()`、`call_tool(name, args)`、`register_tools`、`unregister_tools` | `management` |
| 扩展间 | `services_call(params)` | 依赖 + 目标 `exports` |
| 其它 | `python_ensure`、`git_clone`、`git_pull`、`log(level, message)`、`call(method, params)`、`notify` | — |

### 2.4 `process.run` 的边界

`process.run` 运行 `argv`（无 shell），cwd **必须在扩展数据目录内**，或
`filesystem = "own-instances"` 时在自己的实例目录内；环境是清洗后的环境加调用方
传入的变量；进程在 Task Center 列为可取消活动，stdout/stderr 有界缓冲；
`process.exit` 通知带回 `exitCode`。**cwd 不能是任意的用户目录**（例如用户自选的
`.minecraft`）。这是 Minecraft 启动器架构决策的关键约束（见
[08-implementation-plan.md](08-implementation-plan.md)）。

### 2.5 下载

`download.fetch` / `download.start` 把 URL 下载到**数据目录内**（或自己的实例目录），
走应用的代理与镜像策略，`source = github | huggingface` 可套用宿主镜像，
sha256 校验与缓存。宿主的下载器**不暴露多线程分段、断点续传的细节**，只给
`completed/total` 字节。这对一比一移植 PCL 的多线程下载器是一个硬约束：要么接受
宿主下载器的行为，要么后端自己实现分段下载（`http.request` 只给 UTF-8 文本且
上限 512 KiB，不能用于二进制下载）。

### 2.6 错误码

| 码 | 名 | 用法 |
| --- | --- | --- |
| -32601 | `METHOD_NOT_FOUND` | 未知方法 |
| -32602 | `INVALID_PARAMS` | 参数不读/不允许 |
| -32603 | `INTERNAL_ERROR` | 应答无法构建（`_reply` 把所有非 RpcError 异常转为此码） |
| -32001 | `PERMISSION_DENIED` | 未授权 |
| -32002 | `TIMED_OUT` | 超过调用界限 |
| -32003 | `REQUEST_FAILED` | 业务失败 |
| -32004 | `UNAVAILABLE` | 通道断开 |
| -32005 | `BUSY` | 16 个调用并发中 |

调用界限：`initialize` 10 s、`migrate`/`activate` 10 s、`deactivate`/`shutdown` 1 s、
其它 30 s；连续三次超时结束通道。`tools.call` 的 mutation 等待用户确认（60 s），
`instances.scan/import` 不设界限。后台线程里的 `host.call` 同样受这些界限约束。

## 3. 实例类型

### 3.1 声明式描述符

`types/*.toml`（`docs/rules/instance-types.md`，Declarative types）：

```toml
name = "dsh"
displayName = { key = "ext.<id>.type.name" }
preview = "images/preview.png"
attachOnly = false
components = [
  "core",
  { name = "node", label = { … }, external = "allowed",
    executable = { unix = "bin/node", windows = "node.exe" }, rebuildable = true },
]
runtime = { kind = "none" }              # none | python { version = "3.11" } | system-binary

[environment]
unset = ["npm_config_*", "NODE_OPTIONS"]  # `*` 结尾为前缀
path = ["{component.core}/bin"]
[environment.vars]
KEY = "{instance.root}/x"

[[install.parameters]]                   # form-schema 字段
name = "version"
kind = "text"
default = "latest"
advanced = true
visibleWhen = { key = "source", equals = "file" }

[[install.steps]]                        # 省略则由后端规划
kind = "download"                        # download | unpack | git-clone | git-pull | run | python-env | write-file | probe
url = "{param.releaseUrl}"
sha256 = "{param.sha256}"
unpackTo = "{component.core}"
strip = 1
replace = true

[management]
operations = ["update", "terminal", "update-check"]

[[servers]]
role = "web"                             # 无 command → provider.launchPlan
port = { allocate = true }               # allocate | fixed = N | param = "x" | launch = "y"
readiness = { captured = true, timeoutSeconds = 180 }   # http | tcp | stdout | captured
restart = "on-failure"
webview = true

[[launch.parameters]]                    # 启动表单，值经 launch_values 传给 launch_plan
name = "listenPort"
kind = "number"
default = 8080

[launch]
preflight = true

[[discovery]]
markers = ["core/node_modules/@deepseek-ai/dsh/package.json", "node"]
external = ["node"]
```

占位符：`{component.<name>}`、`{param.<name>}`、`{launch.<name>}`、`{instance.id}`、
`{instance.root}`、`{port}`、`{endpoint.<role>}`（仅 server）、`{extension.root}`（文本）、
`{host.python}`。双写花括号是字面花括号。路径必须从一个组件开始。

### 3.2 后端提供的类型

`provider = "backend"`（`docs/rules/instance-types.md`，Types an extension's backend
provides）：静态部分（id、组件、参数、servers、operations）仍在 TOML；安装阶段、
无 `command` 的角色、类型自己的操作、更新检查由后端规划。`install_plan` 返回的
steps 按 `instance` 的组件映射解析；一个会离开组件、命名未声明占位符、未知 kind、
或替换外部组件持有物的 step 会让**整个计划**在运行前被拒绝。

**外部组件**（`external = "allowed"`）：用户可指向自己的文件夹（Paths 面板）；
宿主从不创建、清空、替换或删除它；`unpack`/`unpackTo`/`git-clone` 到外部组件会被拒绝，
`download.to`、`write-file`、`git-pull` 可以写入；`run` step 的效果由程序自己负责。

**发现**（`[[discovery]]`）：扫描时在每个目录尝试签名，首个全部 marker 存在的
成为候选，导入为 ready 实例；`attachOnly = true` 的类型只能由发现附加。

**服务器角色**（`docs/rules/lifecycle.md`，Server roles）：每个 `command` 角色是一个
Instance 任务，持 `InstanceStartKind::Server` 许可；`port` 每次启动分配（除非
`fixed`/`param`）；readiness 探针通过才算 ready；`on-failure` 在预算内重启
（3 次/10 分钟）；`captured` 角色通过 runtime broker 上报 `browser.open` 地址。
停止通过 `InstanceLifecycleCoordinator`。

### 3.3 更新检查

类型声明 `update-check` 时，应用的每日检查与卡片按钮调用 `provider.checkUpdate`，
只读，无许可，实例可运行中；结果记录为版本更新摘要，`components` 可逐组件报告。
提供 `update` 操作的类型在安装完成时撤回记录。

## 4. 界面：frame 与组件包

### 4.1 槽位

| slot | 放什么 | 上下文 |
| --- | --- | --- |
| `pages` | 应用页面（标题栏 Pages 菜单，静态路由 `/extensions/<id>/<frame>`），`home = true` 可加入 Home 网格 | 无实例 |
| `settings.sections` | 设置页的分区 | 无实例 |
| `management.sections` | 实例管理页的侧栏分区（`icon`/`group`/`groupTitle`/`order`） | `instanceId`（仅自己类型的实例） |
| `management.overview` / `management.diagnostics` | 实例总览/诊断的只读块 | `instanceId` |
| `home.sections` | Home 选择器网格之下（`placement` 为 `status`、`tiles` 或 `sections`） | 无实例 |
| `taskCenter.tabs` | 任务中心的标签 | 无实例 |
| `dialogs` | 由同扩展的 frame 用 `openDialog` 打开 | 继承 |
| `windows` | 独立原生窗口（`open-window`） | 继承 |
| `shell.toolbar` | 标题栏小部件（`anchor`） | 可选 `types` |

### 4.2 安全模型

frame 是 `iframe` 加 `sandbox="allow-scripts"`，**没有 `allow-same-origin`**，来源不透明。
页面策略：`default-src 'none'; script-src <self>; style-src <self> 'unsafe-inline';
img-src <self> data: blob:; font-src <self>; connect-src 'none'`。
页面**不能 fetch、不能内联脚本、不能连接任何主机**，所有数据都经 frame client 的
`call`/`state`/`onState` 走后端。页面用相对 URL；Windows 上包根是 `/<id>/`。

### 4.3 宿主提供的模块

| URL | 内容 |
| --- | --- |
| `__hanafubuki/frame.js` | frame client（`ready/call/on/state/onState/pickDirectory/pickFile/updateInstance/navigateInstance/openSettings/openExternal/openDialog/closeDialog/getSettings/patchSettings/setInstallValues/locale/onLocale/...`） |
| `__hanafubuki/ui.css` | 界面套件：两套主题的设计 token、共享 class（`btn*`、`surface-*`、`card-list/card-row`、`tabs/tab`、`info-bar*`、`progress-bar*`、`text-input`、`form-grid`、`checkbox/check-row`、`menu-item`、`focus-inset`、`spin`、`pulse`、`text-secondary`、`mono`）、滚动条 |
| `__hanafubuki/ui.js` + `vue.js` + `ui-components.css` | 应用的 Vue 组件包（UI API 1），83 个组件 |
| `__hanafubuki/lucide-icons.js` | Lucide 图标表（按需） |

`ui.js` 导入 `./vue.js`，页面必须也从这个 URL 导入 Vue，才能共享同一运行时。
Vue 是 runtime-only（无模板编译器，策略不允许 `eval`），模板必须在构建时编译。
构建时把三个 import 保持为 external 并映射到相对 URL（见
[02-reference-extensions.md](02-reference-extensions.md) §4.1）。

### 4.4 可用组件（UI API 1）

AsyncRegion, AttachmentTile, BaseCollapsible, BaseColorPicker, BaseColorPickerPopover,
BaseDialog, BaseDropdown, BaseInput, BaseSelectableList, BaseSlider, BaseSwitch, BaseTabs,
BaseTextarea, CardHeader, ChoiceCard, CodeEditor, CommandOutput, ConfirmDialog,
ContextMenu, CornerStatusStack, DataTable, DecisionPrompt, DescriptionList, DetailSummary,
EmptyState, ExtensionIcon, FileAttachmentTile, FloatingWindow, FormField, FormPage,
FormSection, IconSwap, InfoBar, InfoBarDetails, InfoTooltip, KeyValueEditor, LinkPreview,
LoadMoreSentinel, LoadingState, LogViewer, MarkdownDocument, NativeTooltipHost, NavList,
NavRail, NavigationLayout, OperationDisclosure, PanelHeader, PathBreadcrumb, PathInput,
PlanItemList, PopoverPill, ProgressBar, ProgressSplash, ProgressStepper, RadioMarker,
RefreshButton, RemovableTokenGroups, SchemaFieldControl, SchemaFormFields, ScrollRegion,
SectionShell, SettingsGroup, SettingsRow, SettingsSwitch, ShimmerText, Skeleton, StatusBadge,
StatusBanner, StatusBannerStack, StepList, SurfaceHeader, TabbedPage, TerminalScrollbar,
TextPromptDialog, TitledToolbar, TokenListInput, ToolbarSlot, Tooltip, TooltipBubble,
UpdateDot, UpdateHint, VersionEntryList, WorkingStatus。

另有类型（`SchemaField`、`SchemaText`、`SchemaCondition`、`BaseDropdownOption`、
`BaseTabItem`、`ContextMenuItem`、`CornerStatusEntry`、`HostOptions`、`UiStringKey`）、
常量（`UI_API_VERSION`、`SCHEMA_FIELD_KINDS`、`ICON_SIZES`、`DEFAULT_THEME_COLOR`、
`THEME_COLOR_PRESETS`）、函数（`frameUi()`、`useUiStrings()`、`motionDurationMs()`、
`motionTiming()`、`prefersReducedMotion()`、`deriveAccentRamp()`、`playFlip()`、
`settle()`、`liftLeaving()`、`useSizeFollow()`、`captureLayout()`、
`usePersistentIndicator()`、`useDirectionalTransition()`、`useDeferredPresence()`）。
每个组件的 props/emits/slots 见 `sdk/interfaces/frontend/components.json`。

组件库**没有**：卡片列表项的可变体（`card-list`/`card-row` 只有 kit class）、
树形视图、chip 组（`RemovableTokenGroups`/`TokenListInput` 之外）、向导步骤条之外的
分步表单、图标网格选择器、图像裁剪器。这些需要自行实现。

### 4.5 schema 面板

`kind = "schema"` 的面板由应用渲染，块种类：`info`、`table`、`log`、`actions`、
`progress`、`status`、`list`、`markdown`、`empty`、`loading`；数据来自
`ui.panel.query` 或 `"source": "state"` 的推送状态。面板可以 `toolbar: "button"`
出现在标题栏，`cardMenu: true` 出现在 Home 卡片菜单。对 Minecraft 启动器而言，
schema 面板适合**总览页的只读信息**（版本、Java、内存、Mod 数）和 Home 的状态卡，
而复杂交互（版本选择、Mod 管理）用 frame。

### 4.6 frame 的通信

页面到宿主：`ready`、`call {id, method, params}`、`state {id}`、`subscribe {event}`、
`subscribe-state`、`resize {height}`、`pong`、`focus-exit`、`pick-directory`、
`pick-file`、`update-instance`、`navigate-instance`、`open-management-section`、
`settings-get`、`settings-patch`、`open-settings`、`open-external`、
`open-task-center-tab`、`open-dialog`、`close-dialog`、`set-install-values`、
`open-window`。
宿主到页面：`theme {scheme, tokens, locale}`、`result`、`error {kind}`、`event`、
`state`、`dialog-closed`、`task-center-tab.shown`、`ping`。

`call` 30 s 超时；`state` 10 s；frame 不 ready 10 s 不可用；12 s 不回答 ping 不可用。
`ui.emit` 推送在 100 ms 内合并，状态上限 256 KiB；`activate` 期间的推送被丢弃，
页面显示时主动读 `state()`。`pages` 槽的 frame 占满高度、自己滚动、忽略 `resize`；
其它槽的 frame 高度跟随页面（96–4096）。

### 4.7 对 Minecraft 启动器意味着什么

PCL 的主窗口是一个自定义的无边框窗口，左侧导航 + 右侧内容，页面之间有栈与动画。
在 Hanafubuki 里：

- **不能**自绘标题栏、窗口边框、背景图/背景音乐、隐藏/最小化窗口、系统托盘、
  任务栏进度；这些由应用提供或不存在。
- 一个 `pages` 槽的 frame 就是"整个启动器"的画布：它占满内容区，页面内可以自己实现
  左侧导航 + 右侧内容的布局（用 `NavList`/`NavRail`/`TabbedPage`/`NavigationLayout`），
  页面栈与切换动画在 Vue 内部完成。
- 实例相关的操作（Mod 管理、版本设置）更适合放在 `management.sections`，由应用的
  实例管理页承载；"启动游戏"的按钮与进度适合 Home 的 `home.sections` 面板
  （`placement = "status"`）与 Task Center。
- 文件夹/文件选择用 `pickDirectory`/`pickFile`；打开外部链接用 `openExternal`；
  对话框用 `openDialog` 或组件包的 `BaseDialog`/`ConfirmDialog`。
- 沙箱 frame **不能拖放文件**（`allow-scripts` 没有文件系统访问），PCL 的"拖拽
  整合包/Mod/崩溃日志到窗口"在 frame 内需要改为 `pickFile`。

## 5. 设置与字符串

`schemas/settings.json` 是 `SchemaField[]`：`key`、`kind`（text/number/boolean/select/
multiselect/path/secret/slider/textarea）、`label`/`help`（`SchemaText`：按键引用 locales，
或按语言的字面文本）、`default`、`min/max/step`、`options`、`pathKind`、`commit`、
`visibleWhen/requiredWhen/disabledWhen`。后端用 `settings_get()` 读，`settings_patch()` 写；
页面也可以 `getSettings()`/`patchSettings()` 直接读写（无需后端）。
`contributes.settingsGroups` 可把字段分组到内置设置分类。

`locales/{locale}.json` 是 `ext.<id>.<key>` 前缀的扁平键；描述符、设置表单、面板的
文本都可以用 `{ key = "ext.<id>.…" }` 引用。frame 页面的字符串**不自动**来自
locales——要么页面自己带（i18n 表），要么后端在应答里下发（deepseek-harness 的做法）。

## 6. 对本项目的影响

1. **"启动器"的形态**：一个 `pages` frame 作为主界面 + 若干 `management.sections`
   frame 作为实例页 + 一个 `home.sections` 面板作为启动入口；后端一个 Python 包。
2. **实例 = Minecraft 版本文件夹**：用 `provider = "backend"` 的类型，`core` 组件
   指向 `versions/<name>/`，`java` 组件外部可选；详见
   [08-implementation-plan.md](08-implementation-plan.md) 的架构决策。
3. **进程边界**：启动游戏只能经 `process.run`，cwd 受限；Win32 窗口枚举/改标题/
   最大化在 frame 与后端都做不到（后端可以 `ctypes`，但受清洗环境影响有限）。
4. **下载**：宿主下载器不暴露分段与续传；要一比一移植 PCL 的多线程下载器，后端
   需要自己实现 HTTP 分段下载，而 `http.request` 只给文本且 512 KiB 上限——
   后端本身不被沙箱化，可以用 Python 的 `http.client`/`urllib` 直接联网，只是绕过了
   宿主代理与镜像，需要自己处理。
5. **凭据**：微软登录的 refresh token 用 `credentials.set` 存钥匙串，而非 PCL 的
   DES 加密 INI。
