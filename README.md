# Minecraft Launcher for Hanafubuki

Requires Hanafubuki 0.5.3 or newer (native extension v2). Domain implementation derives from Plain Craft Launcher 2, subject to the attribution and licensing terms in NOTICE. The launcher now uses the shared native Vue runtime and a private standalone Python SDK backend. Add a Minecraft root explicitly, import a version from the launcher or install via the host's Minecraft instance provider. Launch the desktop game from the native launcher (not a WebUI). Shared .minecraft game roots (including parents of versions) and separate existing game folders are submitted as explicit external components, never owned, deleted or moved by the instance lifecycle. The released Hanafubuki 0.5.3 host rejects the externalComponents import field; shared imports therefore remain blocked until the host fixes this contract. The extension does not retry without ownership metadata. A game root equal to the core remains unsupported; select the isolated version/game child instead. The extension does not move user files during import. Host-created instances appear even without a custom folder. Microsoft device login opens through the host browser/auth bridge; credentials stay in the host keychain. Download and game tasks are reported to Task Center, with a private authenticated loopback stream for live state. Short instance settings and mod enable/disable/delete mutations run through the host exclusive provider operation with identity, revision and type checks, a local cross-instance guard, and cooperative cancellation before mutation. Host owns instance rename/delete; long downloads, archive installation and the private JVM remain extension-managed and are not represented as a host lease over the worker lifetime. Stop Minecraft and finish conflicting downloads before changing files. Explicit confirmation is required for mod deletion or modpack overwrite.

## 现在能做什么

- **版本**：扫描 `.minecraft/versions`，按 PCL 的规则命名、识别加载器、分组排序，
  缓存卡片；把版本注册为 Hanafubuki 实例。
- **启动**：Java 探测与需求推断、参数拼接（含 GC、编码、去重）、natives 解压、
  `subprocess.Popen` 启动、输出监视与崩溃原因判定。
- **下载**：移植的分段下载器（Range、续传、源切换、校验、取消），Mojang 版本清单、
  加载器列表、补全客户端/库/资源/natives。
- **资源**：CurseForge 与 Modrinth 同时搜索、详情、下载到实例；本地 Mod 的指纹匹配
  与更新入队。
- **整合包**：读取 6 种格式（Modrinth、CurseForge、HMCL、MMC、MCBBS、客户端压缩包），
  安装 overrides，导出 Modrinth `.mrpack`。
- **账号**：离线、微软设备码登录、统一通行证与 Authlib 的设置项、皮肤模型。
- **设置**：全局与版本独立设置，键名与 PCL 一致。

## 开发

```sh
python -m pip install -r requirements.txt pytest jsonschema
python -m pytest
cd web
npm ci
bun run check
bun run test
bun run build
bun run test:bundle
cd ..
python scripts/package.py
python -m pytest tests/test_package.py
```

`npm ci` 必须用 npm：开发链接读取仓库根，任何符号链接都会被拒绝
（`web/.npmrc` 设了 `bin-links=false`）。

## 文档

所有文档在 [`docs/`](docs/)：

| 文档 | 内容 |
| --- | --- |
| [01-hanafubuki-extension-mechanics.md](docs/01-hanafubuki-extension-mechanics.md) | Hanafubuki 的扩展机制、协议、宿主 API、实例类型、frame 与组件包 |
| [02-reference-extensions.md](docs/02-reference-extensions.md) | 两个参考扩展（portable-downloader、deepseek-harness）的实现模式与 SDK 能力 |
| [03-pcl-overview.md](docs/03-pcl-overview.md) | PCL 的整体架构、代码分布、页面栈与移植边界 |
| [04-pcl-launch-subsystem.md](docs/04-pcl-launch-subsystem.md) | PCL 启动子系统：版本扫描、Java、账号、参数、进程、崩溃分析 |
| [05-pcl-download-subsystem.md](docs/05-pcl-download-subsystem.md) | PCL 下载与资源子系统：ModNet、下载队列、CurseForge/Modrinth、整合包 |
| [06-pcl-instance-and-settings.md](docs/06-pcl-instance-and-settings.md) | PCL 实例管理、设置系统、Mod 管理、导出、联机 |
| [07-pcl-shell-and-ui-kit.md](docs/07-pcl-shell-and-ui-kit.md) | PCL 应用骨架、主窗口、UI 组件库与全局模块 |
| [08-implementation-plan.md](docs/08-implementation-plan.md) | 实现计划：范围、架构决策、模块划分、里程碑 |

## 许可

本项目自己的代码按 GNU GPL v3.0 only 发布，见 [`LICENSE`](LICENSE)。

功能与界面移植自 [Plain Craft Launcher 2](https://github.com/Meloong-Git/PCL)，
而 PCL **不是**以 GPL 发布的——它用《PCL 分发有限许可》与《PCL 存储库合理使用指南》。
因此 GPL 只覆盖本项目自己编写的代码，PCL 的条款独立适用；按该指南本项目属于"重度使用"，
尚有几项义务未落实。**发布前请先读 [`NOTICE`](NOTICE)。**
