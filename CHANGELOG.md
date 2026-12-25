# Changelog

> **维护状态**：本项目已于 2026-12-25 归档为只读（Archived），不再维护，也不再发布新版本。已发布的 Release 仍可下载；需要继续演进请 fork 后自行维护。

本项目遵循 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.1.0/) 风格的版本记录，并采用语义化版本号。

## [1.2.0] - 2026-12-25

### Added
- 全报告中英文双语支持：`--lang zh|en`（默认 `zh`）或配置文件 `"lang": "en"`，同时切换终端摘要、Markdown、HTML 报告与报告内 `meta.lang`；JSON 字段名与状态枚举（`ready`/`ok` 等）保持稳定不变，英文 HTML 报告根标签改为 `<html lang="en">`。
- 中英文文案按语言构建并在渲染层做幂等翻译，`main` 结束自动恢复全局语言状态，避免同一进程多次调用或测试之间串语言。
- 无 Python 的快速兜底脚本同样支持 `--lang en` 与 `--lang=en`，并在 `meta.lang` 中记录当前语言。
- 新增 3 个双语回归测试（含英文模式未翻译文案扫描与快速兜底英文测试），测试总数 32 → 35；英文 README 补全为完全独立、无需参照中文版的完整说明。

## [1.1.0] - 2026-12-25

### Added
- 开源仓库正式定名为 **`devcheckup`**（GitHub 无重名，核心引擎脚本保留 `env_check.py` 以兼容现有命令）；Release 同时自动产出便携 Python 离线包（`devcheckup-*-win64-offline.zip`）与 PyInstaller 桌面体验包（`devcheckup-*-win64-exe.zip`，含 `devcheckup.exe`）。
- 在中英文 README 中注明 AI 辅助开发参与模型（DeepSeek V4.1 Flash、Kimi K3.2-Flash）与人工验收分工。
- 双击直接运行 `.exe` / `.py`（无命令行参数）时，体检结束自动用默认浏览器打开 HTML 报告；在交互式控制台中结束前等待回车，避免窗口一闪而过（非 TTY 管道/CI 环境自动跳过等待）。
- 新增 `--open-report`（带参运行也自动在浏览器打开 HTML）与 `--no-pause`（禁用结束回车等待）参数；`run-windows.cmd` 无参运行时自动传 `--open-report --no-pause` 以复用批处理自身的 `pause`。
- 打包为 PyInstaller exe（`sys.frozen`）时，`python_runtime.frozen` 标为 `true`，报告「脚本 Python」栏改标为「打包运行时（内嵌 Python）」并明确说明不代表系统 Python 环境，不再因内嵌模块裁剪产生误导性描述。
- 新增双击体验与 frozen 运行时回归测试（测试总数 29 → 32）。

## [1.0.1] - 2026-12-25

### Fixed
- 修复 `run-windows.cmd` 通过 `for /f` 捕获 UTF-8 路径并按 ANSI/GBK 解码，导致中文用户名 / 非 ASCII 路径下解释器路径乱码、报「系统找不到指定的路径」（退出码 3）的问题；启动器改为直接 `call` 调用命令，统一 CRLF 换行与纯 ASCII 批处理内容，并兼容 `.cmd` 包装器。
- 移除离线包 `.runtime` 内硬编码构建机绝对路径、不可随解压目录迁移的 `Scripts\pip*.exe`；引导脚本与引擎统一支持 `python -m pip`，`pip`/`pip3` 探测在 PATH 无脚本时回退到 `python -m pip`。
- 修复 Windows 11 因注册表 `ProductName` 遗留为 `Windows 10` 而误报系统版本的问题（build ≥ 22000 修正为 Windows 11）。

### Added
- Python 方向对 `python` / `python3` 实测 `python -m pip --version` 并写入 `tools[].pip_module`；独立 `pip` 记录绑定的 Python 版本，主版本不一致时在适配详情中提醒。
- 新增上述修复的回归测试（测试总数 25 → 29）。
- 新增 GitHub Actions CI（Windows / Ubuntu / macOS 矩阵 + Python 3.8 语法兼容检查）与 Tag 触发的离线包自动构建 / 签名与哈希校验 / 冒烟测试 / Release 发布流程。

## [1.0.0] - 2026-12-24

- 首个完整版本：单文件零依赖引擎（Python 3.8+），生成 HTML / Markdown / JSON 三份脱敏报告；支持网页、Python、AI 三个适配方向，附带 Windows 便携运行时离线包与 PowerShell 无 Python 快速回退报告。
