# Minecraft 启动器 for Hanafubuki

把 [Plain Craft Launcher 2（PCL）](https://github.com/Meloong-Git/PCL) 的功能与界面
移植到 [Hanafubuki](https://github.com/licyk/Hanafubuki) 的扩展中：后端是 Python
（Hanafubuki 托管 Python 上的 Kardia 进程 guest），界面是运行在沙箱 frame 里的 Vue
页面，复用 Hanafubuki 提供给扩展的公开组件与界面套件。

## 现在能做什么

- **版本**：扫描 `.minecraft/versions`，按 PCL 的规则命名、识别加载器、分组排序，
  缓存卡片；把版本注册为 Hanafubuki 实例。
- **启动**：Java 探测与需求推断、参数拼接（含 GC、编码、去重）、natives 解压、
  `process.run` 启动、输出监视与崩溃原因判定。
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
# 后端
D:\Softwares\CPython\cpython-3.11.15-windows-x86_64-none\python.exe -m pip install -r requirements.txt pytest
python -m pytest                       # 99 例

# 前端（在 web/ 中）
npm install && npm run build           # 类型检查后逐页构建到 ui/

# 打包
python scripts/package.py              # dist/<id>-<version>.zip 与 latest.json
```

`npm install` 必须用 npm：开发链接读取仓库根，任何符号链接都会被拒绝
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
