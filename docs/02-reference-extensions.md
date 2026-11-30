# 参考扩展分析：portable-downloader 与 deepseek-harness

本文分析两个已有的 Hanafubuki 扩展，提炼出"Minecraft 启动器"扩展可以直接照搬的
项目骨架与实现模式。两份参考实现定位不同，合起来正好覆盖本项目需要的两种形态：

| 维度 | A：portable-downloader | B：deepseek-harness |
| --- | --- | --- |
| 本质 | **页面 + 后台队列**型：无实例类型，一个 `pages` 槽 frame，下载整合包后调 `instances.scan` 注册为**别的类型**的实例 | **完整的实例类型提供者**：两个 `provider = "backend"` 类型，后端规划安装/更新/启动，三个 `management.sections` frame |
| Handler 覆盖 | `activate/deactivate/shutdown/notification/ui_state/ui_call/frame_call` | `validate_spec/install_plan/launch_plan/manage/check_update/frame_call` |
| 线程模型 | `JobQueue`（单 worker 线程）+ `Throttle`（0.25 s 合并推送） | 请求线程内同步应答，仅"copy-home"开一个后台线程 |
| 状态推送 | `host.emit_state`（全量 state）+ `ui.progress` + `ui.notify` | 不用 `ui_state`；frame 通过 `call` 拉数据，后台任务用 `emit_frame` 推送事件 |
| 网络 | 自行 `urllib`（下载走 `sd_webui_all_in_one.downloader`） | 通过 `host.call("download.fetch")`（需 `network` 白名单），`PERMISSION_DENIED` 时 urllib 兜底 |
| 前端 | 单页 `ui/index.html`，vitest 测纯逻辑 | 三页 `ui/{versions,node,configuration}/`，`--mode` 多页构建，无前端测试 |
| 国际化 | 后端 `_TEXT` 字典写死 | 从 `locales/*.json` 读，frame 字符串随 `status` 下发 |

来源：`E:\PrivateData\GitRepositories\ai\hanafubuki-ext-portable-downloader`（0.4.0）、
`E:\PrivateData\GitRepositories\ai\hanafubuki-ext-deepseek-harness`（0.6.0）、
Hanafubuki-dev 的 `sdk/` 与 `examples/extensions/greeter`。行号以各仓库当前工作树为准。

## 1. 目录结构与清单

### 1.1 包内文件与开发文件

| 路径 | A | B | 说明 |
| --- | --- | --- | --- |
| `hanafubuki-extension.toml` | ✓ | ✓ | 清单，必须在 zip 根 |
| `LICENSE`、`README.md`、`requirements.txt` | ✓ | ✓ | |
| `backend/main.py` | ✓ | ✓ | 入口 |
| `backend/<pkg>/…` | 包结构 `portable_downloader/{app,jobs,pipeline,catalog,archive,gpu,settings,sevenzip,throttle,extract_child}.py` | 平铺 `spec/layout/plans/home/copied/remote/node_release.py` | A 用包结构因为有子进程 `python -m portable_downloader.extract_child`；B 平铺并直接 `import layout`（宿主把 `backend/` 放进 `sys.path`） |
| `launcher/` | — | `launch.py`、`start-dsh.mjs`、`intercept.mjs`、`open-stub.mjs` | 由 `launch_plan` 以 `{extension.root}/launcher/launch.py` 引用 |
| `types/*.toml`、`images/preview.png` | — | ✓ | 实例类型描述 |
| `schemas/settings.json`、`locales/{en,zh}.json` | ✓ | ✓ | |
| `ui/`（**构建产物提交进 git**） | `index.html`、`index-*.js`、`index-*.css` | `ui/{versions,node,configuration}/index.*` | 打包脚本和测试都直接读它 |
| `web/`、`tests/`、`scripts/`、`pyproject.toml`、`.gitignore` | 仅开发 | 仅开发 | 不打包 |

### 1.2 清单逐行

A（`hanafubuki-extension.toml:1-33`）：

```toml
schema = 1
id = "io.github.licyk.portable-downloader"
name = { en = "Portable package downloader", zh = "整合包下载器" }
version = "0.4.0"
publisher = "licyk"
license = "GPL-3.0-only"
description = { en = "…", zh = "…" }

[engines]
hanafubuki = ">=0.4.16, <0.5"
api = 2

[update]
url = "https://github.com/licyk/hanafubuki-ext-portable-downloader/releases/latest/download/latest.json"

[backend]
python = "backend/main.py"
requirements = "requirements.txt"
sdWebuiAllInOne = true

[permissions]
instances = "read"
registerInstances = true

[contributes]
settings = "schemas/settings.json"
locales = "locales/{locale}.json"
ui = [
  { slot = "pages", kind = "frame", entry = "ui/index.html", id = "downloader", title = { en = "Portable packages", zh = "整合包下载" } },
]
```

- `id` 同时是 **locale 键前缀**（`ext.<id>.…`）和 **zip 文件名**；发布后不可改。
- `version` 行必须独占一行（`package.py` 用正则读取）。
- `engines.hanafubuki` 与 `requirements.txt` 的 SDK 版本对齐（A 钉 `hanafubuki-extension==0.4.16`）。
- `sdWebuiAllInOne = true` 让后端能 `import sd_webui_all_in_one`（A 用它的 downloader 与 archive manager）；代价是对内置启动器内部 API 的耦合。
- `instances = "read"` 只需 `instances.get`；`registerInstances = true` 允许 `instances.scan`。
- `slot = "pages"`：标题栏 Pages 菜单里的独立页面；`id` 是 frame id，后端 `frame_call` 的 `frame` 参数收到它。

B 与 A 的差异：

```toml
[permissions]
instances = "own-types"        # instances.ofType / instances.configuration / servers.status
filesystem = "own-instances"   # 读写自己类型实例的目录
network = ["nodejs.org", "unofficial-builds.nodejs.org", "registry.npmjs.org", "registry.npmmirror.com", "npmmirror.com", "cdn.npmmirror.com"]

[contributes]
instanceTypes = "types/*.toml"
ui = [
  { slot = "management.sections", kind = "frame", entry = "ui/versions/index.html", id = "versions", title = {...} },
  { slot = "management.sections", kind = "frame", entry = "ui/node/index.html", id = "node", title = {...} },
  { slot = "management.sections", kind = "frame", entry = "ui/configuration/index.html", id = "configuration", title = {...} },
]
```

- `management.sections` 的 frame 在实例管理页侧栏出现，`context` 带 `instanceId`。
- `network` 是 `download.fetch` 的主机白名单（主机名或 `*.` 后缀）。
- greeter 示例还展示了 `dialogs`、`settings.sections`（schema 面板）、`taskCenter.tabs`、
  `mcpToolsFiles`、`agent.skills` 等贡献（`examples/extensions/greeter/package/hanafubuki-extension.toml:28-37`）。

## 2. Python 后端模式

### 2.1 入口 `main.py`

B（最简）：

```python
if __name__ == "__main__":
    run_guest(Backend())
```

A（带 fd 保护，**会派生子进程的后端应采用**）：

```python
def _protocol_stream():
    protocol = os.fdopen(os.dup(1), "w", encoding="utf-8")  # 复制 fd 1 给协议
    sys.stdout.flush()
    os.dup2(2, 1)            # fd 1 指向 stderr
    sys.stdout = sys.stderr
    return protocol

def main() -> None:
    protocol = _protocol_stream()
    from hanafubuki_extension import run_guest   # 延迟导入：在 fd 重定向之后
    sys.stdout = protocol    # 只把协议流交给 Kardia
    run_guest(backend)
```

原因（A `backend/main.py:9-16`）：SDK 只重绑 `sys.stdout`，但导入时创建的 logging handler
或子进程若直接写 fd 1 会破坏协议帧；A 的 `test_protocol.py:184-185` 验证库的日志行进了
stderr 而非协议。Minecraft 启动器会派生 `java` 进程与解压子进程，必须采用 A 的写法。

### 2.2 Handler 结构

SDK 基类所有方法都有默认实现，未覆盖的 provider 方法默认抛 `METHOD_NOT_FOUND`。
`hooks()`（`backend.py:591-606`）自动检测覆盖。

A 的 `Backend`（`app.py:60-386`）：

| 方法 | 做什么 |
| --- | --- |
| `__init__(list_urls, fetch, detect_gpu, sevenzip)` | 全部依赖可注入（测试用）；创建 `_lock`、`Throttle`、`JobQueue` |
| `activate(host)` | 保存 `_host`；`host.info` → 平台/locale/instancesDir；`settings.get`；订阅 `settings`；数据目录；加载缓存；起 `prepare` 线程 |
| `deactivate` / `shutdown` | 都调 `_stop()`：取消队列、关闭 throttle |
| `notification(host, method, params)` | 只处理 `method == "event"` 且 `topic == "settings"`，更新 `_settings` 后 `throttle.poke()` |
| `ui_state` / `ui_call` / `frame_call` | 都走 `dispatch(action, params)` |
| `state()` | 锁内读设置与目录元数据，返回全量状态；必须便宜（宿主每次推送都会问） |
| `dispatch(action, params)` | 字符串路由；未知 → `RpcError(INVALID_PARAMS)` |

B 的 `Backend`（`main.py:43-415`）：

| 方法 | 做什么 |
| --- | --- |
| `validate_spec(host, type_id, values, instance=None)` | 形状校验（不联网）+ 外部 node 的可运行性；返回 `{参数名: 消息}` |
| `install_plan(host, type_id, kind, values, instance, *, recreate_components=None)` | `kind` 为 `install/reinstall/update`；返回 steps |
| `launch_plan(host, type_id, role, port, values, instance, *, launch_values=None)` | 只接受 `role == "web"`；返回 `{argv, env}` |
| `manage(host, type_id, operation, instance, *, values=None)` | 只处理 `copy-user-home`；返回 notice |
| `check_update(host, type_id, values, instance)` | `{current, latest, hasUpdate, components}` |
| `frame_call(host, frame, method, params, context)` | 先校验 `frame`，再按 `method` 路由；`instance_id` 来自 `context["instanceId"]` |

`validate_spec` 原则（B `spec.py:1-7`）：发现附加已有安装时也会被问，**这里不能联网**。

### 2.3 Host 调用风格与线程语义

SDK 提供类型化包装（`host.settings_get()`、`host.instances_of_type()`…）与通用
`host.call(method, params)` / `host.notify`。A 几乎全用字符串（测试里 `FakeHost` 只需
实现 `call/notify/emit_state/log` 四个方法，`tests/support.py:253-291`）；B 混用。

`Host` 保存 `channel.detached()`，`_current` 是 `threading.local()`：请求线程内用当前通道，
后台线程用 detached 通道——**后台线程也能调用 host**。A 的 throttle 线程与 B 的复制线程
正是这样做的。`host.cancelled()` 只在请求线程内有意义。

### 2.4 线程模型

Kardia 在独立线程上运行每个请求，通知按顺序在调度线程送达；Handler 方法必须假定并发。

A 的后台工作：

- `JobQueue`（`jobs.py:85-213`）：单 worker 线程、`threading.Condition`、懒启动；
  `_work()` 循环调用 runner，`JobCancelled` → `cancelled`，其它异常 → `failed`；每次变化调 `on_change`。
- 取消：每个 `Job` 持 `threading.Event cancel`；队列中的立即标 `cancelled`；运行中的由
  runner 在各步检查——下载交给 `download_file(cancel_event=)`，解压时父进程轮询 `cancel.wait(0.2)`
  后 `process.kill()`。
- 子进程：解压放在 `python -m portable_downloader.extract_child`，因为库的 `extract_archive`
  不可中断，杀进程是唯一取消手段；子进程用 stdout 写 JSON 行进度（0.2 s 节流）。
  `subprocess` 一律 `stdin=DEVNULL`、`creationflags=CREATE_NO_WINDOW`。
- `Throttle`（`throttle.py:11-55`）：`poke()` 若无 pending timer 则起一个 `threading.Timer`，
  延迟 = `max(0, last + interval - now)`；保证"最多每 interval 一次，且最后一次一定 flush"。
  A 用 0.25 s（`ui.emit` 在宿主侧 100 ms 内合并）。
- `_publish`：`host.emit_state(state)` 后对每个 job 调 `ui.progress`，终态时 `ui.notify` 一次（去重）。
- `emit_state` 前提：只有覆盖了 `ui_state`/`ui_call` 的 handler 才会被听见；`activate`
  期间的推送被丢弃，窗口显示时主动调 `ui_state`。

B 的后台工作：只开一个 daemon 线程做复制；用 `_copying: set[str]` + 锁防重入；进度用
`ui.progress`；完成后 `ui.notify` 并 `host.emit_frame("configuration", "home-copied", payload)`；
frame 用 `client.on("home-copied")` 接收。`_report` 包装吞掉 `RpcError` 只记日志。

`host.call` 的阻塞边界：`call_tool` 文档要求"从自己的线程调用，永远不要在宿主等待的
handler 里调用"；frame 调用 `ui.frame.call` 有 30 s 上限。B 的 `_start_copy` 先同步校验再起线程。

### 2.5 设置读写

- 读：`host.call("settings.get")` → `{"values": {...}}`。
- 跟随变化：`activate` 时 `events.subscribe({"topics": ["settings"]})`，在 `notification`
  里过滤 `method == "event" and params["topic"] == "settings"`，读 `params["data"]["values"]`。
- 写：两者都不在后端写（设置由 Settings 页写）；SDK 提供 `settings_patch`，frame 也可
  `patchSettings()`。
- A 的容错解析（`settings.py:27-45`）：`_choice(value, allowed, default)`、`_flag(value, default)`，
  任何不合法的值回退默认；**默认值只在后端一处定义**，`schemas/settings.json` 的 `default`
  用于表单显示。

### 2.6 错误处理

| 码 | 常量 | 参考实现中的用法 |
| --- | --- | --- |
| -32601 | `METHOD_NOT_FOUND` | 未知 frame/method |
| -32602 | `INVALID_PARAMS` | 参数不读：A 的 `_required_text/_folder/_choice`、未知 action；B 的未知 role/operation/frame/method |
| -32603 | `INTERNAL_ERROR` | `_reply` 自动转换所有非 RpcError 异常（`backend.py:1054-1061`） |
| -32001 | `PERMISSION_DENIED` | 宿主返回；A 降级为 warning；B 用 urllib 兜底 |
| -32003 | `REQUEST_FAILED` | 业务失败：Node 解析失败、未安装、实例运行中、未知实例 |
| -32004 | `UNAVAILABLE` | `Host.call` 把 Kardia/OSError 转为此码 |

模式：参数问题 → `INVALID_PARAMS`；业务失败 → `REQUEST_FAILED`。`INVALID_PARAMS` 在 frame
端变成 `kind: "invalid"`，其它 `"failed"`。`_reply` 保证异常不会让循环崩溃，但消息形如
`TypeName: str(e)`，**不应依赖它**：面向用户的错误必须本地化（A 用 `_text()`，B 用
`locale_strings(locale)["notices"]`）。后台线程的失败不走 RpcError，而是写进 job.error
并 `ui.notify(level="error")`。

### 2.7 日志与依赖

`host.log(level, message)` 是 `log.write` 的封装，level ∈ `error/warn/info/debug`。
子进程/第三方库的 stdout 应重定向到 stderr（A 的 `main.py`）。

`requirements.txt` 是运行时依赖，由宿主 pip 安装。A：`hanafubuki-extension==0.4.16`、
`requests>=2.31`、带环境标记的 `py7zr>=0.21; sys_platform == "win32" and python_version < "3.15"`
（3.15 无 wheel，装不上会让整个后端起不来）。B 只有 SDK。`pyproject.toml` 只放开发工具
配置（ruff/pytest/ty），**不是 Python 包**。`useBundledSdk = true` 时 requirements 中不要写 SDK。

## 3. 实例类型描述文件与后端的配合

### 3.1 `types/dsh.toml` 逐段

```toml
name = "dsh"                              # 类型名；完整 id = "<extension id>:<name>"
defaultName = "DeepSeek Harness"          # 生成实例名的前缀
provider = "backend"                      # 安装/启动由后端规划
displayName = { key = "ext.<id>.type.name" }
preview = "images/preview.png"            # B 的测试要求 1280×720 PNG < 200 KB
components = [
  { name = "core", label = {...} },       # core 必需；默认路径 = 实例根/<name>
  { name = "node", label = {...}, external = "allowed",
    executable = { unix = "bin/node", windows = "node.exe" }, rebuildable = true },
]
runtime = { kind = "none" }

[environment]
unset = ["npm_config_*", "NPM_CONFIG_*", "NODE_OPTIONS", "NODE_PATH"]
path = ["{component.core}/node_modules/.bin", "{component.core}/bin", "{component.core}",
        "{component.node}", "{component.node}/bin"]
[environment.vars]
npm_config_userconfig = "{component.core}/.npmrc"
DSH_HOME = "{instance.root}/dsh-home"

[[install.parameters]]
name = "version"; kind = "text"; default = "latest"
[[install.parameters]]
name = "nodeVersion"; kind = "text"; default = "24"; advanced = true

[management]
operations = ["update", "terminal", "update-check", "copy-user-home"]

[[servers]]
role = "web"
port = { allocate = true }
readiness = { captured = true, timeoutSeconds = 180 }
restart = "on-failure"
webview = true

[[discovery]]
markers = ["core/node_modules/@deepseek-ai/dsh/package.json", "node"]
```

要点：

- `components`：`core` 必需；`defaultPath` 默认为名字；`external = "allowed"` 允许用户指向
  自己的文件夹；`executable` 是该文件夹里的程序；`rebuildable` 在 reinstall 时提供重建勾选
  （`core`/`python` 默认 true）。组件在模板里写作 `{component.<name>}`。
- `[environment]`：`unset`（`*` 结尾为前缀）、`path`（置于 PATH 前）、`vars`；应用于 run steps、
  servers 和 terminals。
- `[[install.parameters]]`：form-schema 字段；`select` 可带 `optionsSource`，由
  `Handler.launch_options` 提供选项（greeter 示例）。
- `[management.operations]`：`update-check` 让宿主每日调 `provider.checkUpdate`；自定义操作
  到达后端为 `provider.manage.<operation>`，可用 `[management.forms.<op>]` 声明表单。
- `[[servers]]`：`command` 省略且 `provider = "backend"` 时走 `provider.launchPlan`；
  `readiness` 四选一；`captured` 让程序通过 runtime broker 上报 `browser.open` 地址。
- `[[discovery]]`：`markers`、`root`、`components`、`external`、`values`。
- 其它可用字段：`install.steps`、`install.frames`、`reinstall`、`terminal`、`update`、
  `quickPaths`、`management.adopts`。

### 3.2 `attachOnly` 与多签名（`dsh-global.toml`）

`attachOnly = true` 的类型创建表单不提供，宿主拒绝创建或导入，只能由发现附加。两个
`[[discovery]]` 分别匹配 Unix 与 Windows 的 npm 全局前缀；`external = ["core","node"]`
让删除/重装实例绝不删用户的 Node.js；`values = { version = "latest" }` 给磁盘上看不出的
参数一个默认值。宿主的组件布局规则：**组件不能等于根，除非它是 `core`；只有 `core`
可以是根，且此时另一个组件可以位于其内**。

### 3.3 `launch_plan` 与占位符

B 的 `launch_plan` 返回：

```python
{"argv": ["{host.python}", "{extension.root}/launcher/launch.py", "--core", layout.dsh_prefix,
          "--node", layout.node, "--port", "{port}"],
 "env": {}}
```

占位符由宿主解析：`{host.python}` 托管 Python、`{extension.root}` 包根、`{port}` 分配的端口、
`{component.*}` 组件路径。`env: {}` 表示不覆盖。后端自己写的文本里的花括号要双写
（B 的 `literal()`，`plans.py:136-138`）。

### 3.4 `install_plan` 的 steps

```python
{"kind": "download", "url": literal(node.url), "sha256": node.sha256,
 "unpackTo": "{component.node}", "strip": 1, "replace": True}
{"kind": "write-file", "path": "{component.core}/.npmrc", "content": literal(...)}
{"kind": "run", "command": ["{component.node}/bin/node", ".../npm-cli.js", "install", "--prefix",
        "{component.core}", "--no-fund", "--no-audit", "@deepseek-ai/dsh@<version>"],
 "cwd": "{component.node}", "env": {}}
```

`download`：`url`（模板）、`sha256`、`to` 或 `unpackTo` 二选一、`strip`、`replace`
（目标整体原子替换，失败不破坏旧内容）。`install_plan` 的决策逻辑（B `main.py:72-118`）：
attachOnly 类型只做最小操作；外部 `node` 校验可运行性且不下载；读 marker
`core/hanafubuki-install.txt` 判断是否保留现有 Node；`recreate_components` 含 `node` 时必重下；
离线时若 marker 版本未变且程序存在，保留旧 Node 并记 warn；遗留布局拒绝。

## 4. 前端模式

### 4.1 Vite 配置

A（单页）：

```ts
const HOST_MODULES = {
  "@hanafubuki/extension-sdk/frame": "../__hanafubuki/frame.js",
  "@hanafubuki/extension-sdk/ui": "../__hanafubuki/ui.js",
  vue: "../__hanafubuki/vue.js",
};
export default defineConfig({
  base: "./",
  plugins: [vue()],
  build: {
    outDir: "../ui", emptyOutDir: true, assetsDir: "",
    modulePreload: { polyfill: false },   // polyfill 会 fetch，而 connect-src 是 'none'
    rollupOptions: { external: Object.keys(HOST_MODULES), output: { paths: HOST_MODULES } },
  },
  test: { include: ["src/**/*.test.ts"], environment: "node" },
});
```

`external` + `output.paths` 把三个 import 保留为相对路径的裸 import，产物里写作
`from "../__hanafubuki/frame.js"`。`vue` 必须与 `ui.js` 导入的 `./vue.js` 是同一 URL，
否则页面与组件包会有两份 Vue 运行时（A 的 `test_package.py:137` 断言产物不含 `__v_isRef`）。

B（多页）：`PAGES = ["versions", "node", "configuration"]` 单一来源；`defineConfig(({ mode }) => ...)`
用 `--mode <page>` 决定 `outDir: ../ui/<page>`；`entryFileNames: "[name].js"`、
`inlineDynamicImports: true`（一个 frame 只能加载自己目录的文件）、`modulePreload: false`、
`HOST_MODULES` 路径多一层 `../../`。`scripts/build-pages.ts` 读 `index.html`，把 `%PAGE%`
替换为页名写入，`vite build --mode <page>`，最后还原源文件。

`index.html`：先链 `__hanafubuki/ui.css` 再 `ui-components.css`，`<div id="app">`，
`<script type="module" src="./src/main.ts">`。**不能有内联脚本**。

### 4.2 `main.ts`

A：`createApp(App).use(frameUi(client)).mount("#app")`，`client` 是 `{ ...frame, pickDirectory: ... }`
（给对话框加本地化标题）。`frameUi(client, options?)` 给组件应用语言与文件夹对话框。
B：`createApp(VIEWS[currentPage()]).use(frameUi(frame)).mount("#app")`，`currentPage()` 读
`document.documentElement.dataset.page`（在调用处读，因为构建脚本也导入此模块，那里没有 document）。

### 4.3 `App.vue` 与 store

A 的 `App.vue` 就是整页：`useDownloader()` 建 store；`locale` 由 host locale → state.locale →
navigator.language 决定；`watch(t, ...)` 设置 `document.title`；页面局部状态用"一旦用户改过
就不再被设置覆盖"的标志。模板：`RefreshButton` 头、`InfoBar` 错误、`FormField + PathInput`、
两个 `BaseTabs` 筛选、`EmptyState` 三态、`PackageCard` 列表、右侧队列 `JobItem` 列表。
`<style scoped>` 只写布局。

B 的 `App.vue` 是**壳**：`useVersionPage()` + `RefreshButton` + `InfoBar` + `<slot />`；
`onMounted` 里 `client.ready()`、`client.on("home-copied", ...)`、`page.load()`。三个
`screens/*.Page.vue` 各自 `<App><XxxView /></App>`。即：**screen 选 view，view 填内容，
App 提供公共框架**。

store 的两种写法：

- A：`useDownloader()`（`downloader.ts:13-111`）工厂，只在 `App.vue` 调一次。`start()`：
  **先** `onLocale`、**先** `onState`，再 `ready()`，再 `state()` 读取首帧（"a state pushed
  before the page listened is not sent again"）。`loadPackages()` 以 `{source, revision}` 去重。
  `act(method, params)` 统一错误捕获。
- B：`useVersionPage.ts` **模块级单例**（状态定义在模块作用域，`useVersionPage()` 只返回句柄），
  "Every view reads the same instance, so the page has one store rather than one per view"。
  `describeFailure(error)` 把 `FrameError` 格式化为 `"${kind}: ${message}"`。`load()` 顺序
  `readStatus → readVersions → readCheck`，`readCheck` 失败不影响其它。i18n：`strings` computed
  从 `status.strings` 取 `{...all.en, ...all[locale]}`，`t(key, values)` 做 `{name}` 替换。

### 4.4 组件拆分与 i18n

- A：`JobItem.vue`（任务行）、`PackageCard.vue`（整合包卡：`BaseDropdown` 选版本 + 下载按钮 +
  GPU `StatusBadge`）；**`t` 作为 prop 传入**，组件不自己算 locale。
- B：`FactGrid.vue`（`<dl>` 事实网格）、`SectionShell.vue`（**本地**同名组件：title + hint/actions
  插槽）、`UpdateBand.vue`（更新判定带）、`VersionRowList.vue`（`IntersectionObserver` 分批渲染
  50 条、`LoadMoreSentinel`、内置 `EmptyState`）；B 的组件**只接已翻译字符串**。
- A 的 i18n：`i18n.ts` 内置 `en`/`zh` 两张表，`translator(locale)` 返回 `(key, values) => string`，
  `{name}` 占位替换；后端 `_TEXT` 是另一份独立的双语表（前后端各维护一份）。
- B 的 i18n：后端 `status` 应答里带 `strings: {en, zh}`（来自 `locales/*.json` 的 `frame` 段），
  前端按 locale 合并；**单一来源是 `locales/*.json`**，`scripts/check_frame_keys.py` 与
  `test_manifest.py` 用正则扫描 `t("key")` 校验键完整。
- 宿主组件自身的标签：`useUiStrings().t("common.actions.browseDirectory")`。

### 4.5 样式与调用

`style.css` 几乎为空：`body{margin:0}` + 少数辅助 class；组件内 `<style scoped>` 只写布局，
颜色字体用 kit 的 CSS 变量（`--space-1..6`、`--text-secondary`、`--type-caption`、
`--type-body-strong`、`--font-mono`、`--stroke-divider`、`--stroke-card`、`--radius-control`）。
kit class：`btn*`、`surface-*`、`card-list/card-row`、`menu-item`、`tabs/tab`、`info-bar*`、
`progress-bar*`、过渡类、`text-secondary`、`mono`、`spin`、`pulse`。

A 的 `act<T>(method, params)`：清 `error` → `await frame.call<T>(method, params)` → 失败写
`error.value`；`loadPackages` 检查应答的 `source` 是否仍是当前选择（防竞态）。
B 直接 `client.call<Status>("status")`，统一用 `describeFailure`。
错误展示：A 顶层 `InfoBar severity="error"`，`useLastMessage` 保留折叠期间的文本；B 的 `bar`
ref 保存 `{text, severity}`，`watch(page.message)` 时写入。

### 4.6 测试与类型

A 有 vitest（`model.test.ts`：`filterPackages/sortPackages/jobFraction/isQueued`、`format*`、
`pickLocale/translator`），`test.environment: "node"`，`package.json` 的 `test` 脚本直接
`node node_modules/vitest/vitest.mjs run`（因 `bin-links=false`）。B 只有 `vue-tsc --noEmit`。
类型来自 `@hanafubuki/extension-sdk@<ver>`（devDependency）；`tsconfig`：`moduleResolution: "Bundler"`、
`verbatimModuleSyntax`、`strict`、`noEmit`。

## 5. `locales/*.json` 与 `schemas/settings.json`

`settings.json` 是 `SchemaField[]`：

```json
{
  "key": "source",
  "kind": "select",
  "label": { "kind": "key", "key": "ext.<id>.settings.source" },
  "help": { "kind": "key", "key": "ext.<id>.settings.sourceHelp" },
  "options": [ { "value": "modelscope", "label": { "kind": "literal", "text": { "en": "ModelScope" } } } ],
  "default": "modelscope",
  "commit": "change"
}
```

路径字段：`"kind": "path", "pathKind": "directory", "commit": "blur"`，无 `default`（空 = 用实例目录，
由后端回退）。专有名词用 `literal` 只给 `en`，可译的用 `key`。

`locales/*.json` 键是 `ext.<id>.` + 嵌套路径，宿主合并到 `ext['<id>']` 下。B 的结构：
`type/components/parameters/settings/issues/frame/operations/notices/globalType`，同一文件同时服务
后端消息、表单标签和 frame 字符串。zh/en 键集必须一致（测试逐键检查）。

## 6. 打包

A 的 `package.py`：`FILES`、`DIRECTORIES`、`SKIPPED = ("__pycache__",)`；不在列表里的一律不打包；
先检查 `ui/index.html` 存在；zip 名硬编码 id；`ZIP_DEFLATED`；文件在 zip **根**；写 `latest.json`。

B 的 `package.py`：`INCLUDED` 显式列表（manifest、README、LICENSE、requirements、types、locales、
schemas、images、backend、launcher、ui）；跳过 `__pycache__/.ruff_cache/.pytest_cache/node_modules`
与**符号链接**；zip 名从 manifest 的 id 与 version 读；`main()` 用 `tomllib` 逐个检查
`contributes.ui[*].entry` 存在。

`latest.json`：单条 `{version, download_url, sha256, platform: "any", architecture: "any"}`
（Python 后端无原生程序）；`version` 与 `update_url` 用正则从 manifest 读；`[update] url`
必须以 `/releases/latest/download/latest.json` 结尾。发布：
`python scripts/package.py` → `git tag v<version>` → `git push origin v<version>` → `gh release create`。

`.npmrc` 的 `bin-links=false`：开发链接读取仓库根，任何符号链接都会被拒绝，而 npm 的
`node_modules/.bin` 是符号链接。代价是脚本要写 `node node_modules/<tool>/bin/...`。
两仓库的测试都遍历整个仓库断言无符号链接。

## 7. 测试模式

A 的 `tests/support.py`：本地 HTTP 服务器（`ThreadingHTTPServer` 绑 `127.0.0.1:0`，
`Route` 控制慢速分块与失败码）、合成归档（zip/tar.gz/7z）、假 7-Zip 脚本、`FakeHost`
（`call/notify/emit_state/emit_frame/log`，`answers` 可放静态值、可调用对象或异常）、
`wait_for` 轮询、录制 fixtures。`conftest.py`：`http_server`、`fixture_list`、`no_py7zr`。

A 的 `test_backend.py`：用 `FakeHost` **直接调用** `Backend.activate`，等 ready 后
`frame_call(NO_HOST, "downloader", "packages", ...)`；`notification(...)` 模拟 settings 事件；
`dispatch("enqueue", ...)` 跑完整任务（真实 `download_file` + 真实子进程解压 + `instances.scan` 走 FakeHost）；
取消、离线、重复下载、目标已存在。

A 的 `test_protocol.py`：先打包并解压，**从安装后的包运行** `backend/main.py`，
`Application(GuestHost)` 用 `pykardia.hmr.ProcessGuest` 接管子进程；流程 `Export.META → APPLY →
initialize → activate → 轮询 ui.state → ui.frame.call enqueue → 从 ui.emit 找 done →
event(settings) → deactivate → shutdown → DISPOSE → 退出码 0`；断言 stderr 日志含文件名
（库输出没污染协议）。

B 的 `tests/guest_host.py`：`ExtensionGuest(GuestHost)` 是**可复用的 Kardia 宿主夹具**：
起 `ProcessGuest`、`META`、`APPLY`；`call()` 返回完整应答；`close()` 发 `DISPOSE` 并等 5 s。
`test_backend_protocol.py` 的 `FakeHost` **启动真实后端进程**并用 `ExtensionGuest` 接管，
`_answer` 按 method 应答（`download.fetch` 用录制 fixtures 填充目标文件，不联网），
`refused` 集合模拟拒绝，`fail_fetches` 模拟断网，`wait_for_emit(event)` 等 `emit_frame`。

`test_package.py` / `test_manifest.py` 检查：无符号链接；manifest 字段精确；贡献文件存在；
settings 消息键两种语言都有；preview 尺寸；构建页无内联脚本/事件、URL 前两个是 kit 与组件样式、
其余 `./` 开头且存在；产物 import 全是相对路径且宿主模块集合精确、不含 Vue 副本；产物不含
`fetch(`、`localStorage`、`sessionStorage`、`XMLHttpRequest`、`history.pushState`、`new Function`；
签名与布局一致性；zip 与 `latest.json`。

## 8. SDK 能力摘要

### 8.1 Handler 可覆盖方法

`hooks()`、`tools()`、`initialize`、`activate`、`deactivate`、`migrate`、`uninstall`、
`validate_spec`、`install_plan`、`launch_preflight`、`launch_options`、`launch_plan`、
`check_update`、`maintenance`、`manage`、`panel_query`、`panel_action`、`frame_call`、
`ui_state`、`ui_call`、`service`、`request`、`model_catalog_list`、`model_catalog_resolve`、
`diagnostics_collect_instance`、`health_check`、`diagnostics_collect`、`notification`、`shutdown`。
`_takes()` 让 `instance/recreate_components/launch_values/values/row` 这些后加的关键字参数只在
覆盖方法声明了它们时才传。

### 8.2 Host 方法

见 [01-hanafubuki-extension-mechanics.md](01-hanafubuki-extension-mechanics.md) §2.3。

### 8.3 frame client API

`ready()`、`locale()`、`onLocale(l)`、`call<T>(method, params?)`、`on<T>(event, l)`、`state<T>()`、
`getSettings()`、`patchSettings(patch)`、`onState<T>(l)`、`pickDirectory({title?, defaultPath?})`、
`pickFile({title?, defaultPath?, filters?})`、`updateInstance(values, mode?)`、
`navigateInstance(id)`、`openSettings(section)`、`openManagementSection(section, instanceId?)`、
`openExternal(url)`、`openWindow(frame)`、`openDialog<T>(frame, {title?})`、`closeDialog(result?)`、
`setInstallValues(values)`、`openTaskCenterTab(tab)`、`onTaskCenterTabShown(l)`。

### 8.4 组件与 props 约定

83 个组件清单见 [01-hanafubuki-extension-mechanics.md](01-hanafubuki-extension-mechanics.md) §4.4。
`components.json` 结构：`{uiApiVersion, module, typings, components: [{name, file, description,
props: [{name, type, required, default?, description}], emits, slots, exposed, models}]}`。

- `SchemaFieldControl`：props `field: SchemaField`、`modelValue: unknown`、`id: string`、
  `label: string`、`disabled?`、`hostOptions?`；emits `commit(reason)`、`update:modelValue`。
- `SchemaFormFields`：props `fields`、`hostOptions?`、`modelValue`；emits `update:modelValue`。
  `visibleWhen` 不成立的字段不显示；Rust 校验提交的内容。
- `SchemaField`：`key, kind, label, help?, options?, optionsSource?, min?, max?, step?, pathKind?,
  nullable?, unsetLabel?, required?, default?, requiredWhen?, disabledWhen?, visibleWhen?,
  disabledReason?, advanced?, commit?, patchGroup?`。`commit` 的分类由 Rust 决定，前端不得从控件类型推断。
- `SchemaText`：按键引用 locales，或按语言的字面文本。
- `HostOptions`：`{options: BaseDropdownOption[], loading, available}`。
- `FormField`（`label` 必、`help/hint/error/controlId?`）、`ProgressBar`（`value: number|null`、
  `label` 必、`size?`、`tone?`、`stepped?`）、`StatusBanner`（`visible, icon, title` 必）、
  `SectionShell`（`title, loading, hasContent` 必，`help/error/unsupported?`，emits `retry`）、
  `AsyncRegion`（`state: "loading"|"error"|"empty"|"ready"`，四个插槽）、`DataTable`
  （`columns: {key,label}[]`, `rows: string[][]`）、`LogViewer`（`lines`, `follow?`）、
  `DescriptionList`（`rows: {label,value}[]`）、`BaseDialog`（`title/icon/iconTone/size/height/dismissable…`）。

## 9. greeter 示例

结构：`Cargo.toml`、`README.md`、`src/{main.rs,backend.rs,server.rs}`（Rust SDK）、
`tests/greeter.rs`；包 `package/`：清单、`types/greeter.toml`、`presets/morning.toml`、
`schemas/settings.json`、`locales/{en,zh}.json`、`tools/greet.json`、`skills/greet/SKILL.md`、
`ui/{status.html,status.js,pick.html,pick.js,greetings.json,activity.json}`。

示范了：原生后端 + 后端提供的类型 + 安装参数 + 预设 + 服务器角色（`http` readiness）+
扩展设置 + frame + 跟随推送状态的 schema 面板 + 双语字符串；`[launch] preflight = true`
与 `launch.parameters`（`select` + `optionsSource`）；`ui_state/ui_call` 模式（schema 面板的
table block 用 `"source": "state"`）；frame 用 `openDialog("pick")` 打开 `dialogs` frame，
`pick.js` 用 `closeDialog({greeting})` 回传；`tools/greet.json` 声明 MCP 工具，到达后端为
`service.greet`，`caller = "mcp:hanafubuki"`；`skills/greet/SKILL.md` 静态贡献给 Agent。
frame 页面 `status.js`：`onState(showGreetings); ready(); refresh(); state().then(...)`——
**先订阅、再 ready、再拉一次**的顺序。

## 10. 推荐的项目骨架

综合 A（页面 + 后台队列 + 节流推送）与 B（实例类型 + 计划安装/启动 + 多管理页）：

```
hanafubuki-ext-minecraft-launcher/
├── hanafubuki-extension.toml
├── README.md、LICENSE、requirements.txt、.gitignore
├── pyproject.toml                    # 仅开发工具：ruff / pytest(pythonpath=["backend","."]) / ty
├── types/
│   └── minecraft.toml                # 实例类型（详见 08-implementation-plan.md）
├── images/preview.png                # 1280×720 PNG < 200 KB
├── schemas/settings.json
├── locales/{en,zh}.json              # type/components/parameters/settings/issues/frame/operations/notices
├── backend/
│   ├── main.py                       # A 式 fd 保护 → run_guest(Backend())
│   └── mc_launcher/                  # 包结构（便于 python -m 子进程）
│       ├── app.py                    # Backend(Handler)
│       ├── settings.py               # frozen dataclass + 容错解析
│       ├── layout.py                 # 实例根、versions/、libraries/、assets/、mods/、saves/
│       ├── spec.py                   # 参数形状校验（不联网）
│       ├── plans.py                  # install_steps / launch_command 模板
│       ├── manifest.py               # Mojang version manifest 解析
│       ├── queue.py、throttle.py     # A 的 JobQueue + Throttle
│       ├── downloads.py              # 多线程分段下载器（移植 ModNet）
│       ├── java.py                   # Java 探测/下载
│       └── extract_child.py          # 子进程解压 + JSON 行进度
├── launcher/                         # 启动包装层（环境隔离、进程树、输出捕获）
├── ui/                               # 构建产物，提交进 git
│   ├── index.html, index-*.js, index-*.css          # pages 槽主页面
│   └── {overview,mods,settings,...}/index.{html,js,css}   # management.sections 各一页
├── web/                              # 仅开发
│   ├── .npmrc、package.json、index.html、tsconfig.json、vite.config.ts、scripts/build-pages.ts
│   └── src/{main.ts,pages.ts,App.vue,env.d.ts,style.css,types.ts,format.ts,i18n.ts,
            composables/*,screens/*,views/*,components/*,*.test.ts}
├── scripts/{package.py,check_frame_keys.py}
└── tests/{conftest.py,support.py,guest_host.py,fixtures/,test_backend.py,test_protocol.py,
          test_plans.py,test_manifest.py,test_package.py}
```

清单建议（基于 B 的模板）：

```toml
schema = 1
id = "io.github.licyk.minecraft-launcher"
name = { en = "Minecraft Launcher", zh = "Minecraft 启动器" }
version = "0.1.0"
publisher = "licyk"
license = "…"
description = { en = "…", zh = "…" }

[engines]
hanafubuki = ">=0.4.18, <0.5"
api = 2

[update]
url = "https://github.com/licyk/hanafubuki-ext-minecraft-launcher/releases/latest/download/latest.json"

[backend]
python = "backend/main.py"
requirements = "requirements.txt"

[permissions]
instances = "own-types"
filesystem = "own-instances"
processes = true
registerInstances = true
network = ["piston-meta.mojang.com", "piston-data.mojang.com", "launchermeta.mojang.com", "resources.download.minecraft.net", "libraries.minecraft.net", "meta.fabricmc.net", "maven.fabricmc.net", "maven.minecraftforge.net", "files.minecraftforge.net", "maven.neoforged.net", "optifine.net", "api.modrinth.com", "cdn.modrinth.com", "api.curseforge.com", "*.forgecdn.net", "bmclapi2.bangbang93.com", "mod.mcimirror.top", "login.microsoftonline.com", "login.live.com", "*.xboxlive.com", "api.minecraftservices.com", "api.mojang.com", "sessionserver.mojang.com", "auth.mc-user.com", "login.mc-user.com", "authlib-injector.yushi.moe"]

[contributes]
instanceTypes = "types/*.toml"
settings = "schemas/settings.json"
locales = "locales/{locale}.json"
ui = [
  { slot = "pages", kind = "frame", entry = "ui/index.html", id = "launcher", title = {...}, icon = {...} },
  { slot = "management.sections", kind = "frame", entry = "ui/overview/index.html", id = "overview", title = {...}, icon = { lucide = "info" }, order = 10 },
  { slot = "management.sections", kind = "frame", entry = "ui/mods/index.html", id = "mods", title = {...}, icon = { lucide = "package" }, order = 20 },
  { slot = "management.sections", kind = "frame", entry = "ui/settings/index.html", id = "settings", title = {...}, icon = { lucide = "settings" }, order = 30 },
  { slot = "home.sections", kind = "schema", source = "ui/launch.json", placement = "status" },
]
```

`network` 白名单的主机名需按实际使用的下载端点（含镜像）填写；CurseForge API key 通过
环境变量或设置项提供（PCL 用 `PCL_CURSEFORGE_API_KEY`），不写进清单。
