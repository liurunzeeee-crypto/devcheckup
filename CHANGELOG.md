# Changelog

本项目遵循 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.1.0/) 风格的版本记录，并采用语义化版本号。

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
