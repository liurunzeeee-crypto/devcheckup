# devcheckup：离线可用的开发环境体检

**[English README](README.en.md)**

`devcheckup`（核心引擎脚本为 `env_check.py`）是一个**只读、零第三方依赖**的环境体检工具，用来回答三个问题：

1. 这台机器现在有什么：系统、资源、运行时、工具、编辑器、浏览器、AI 工具与网络状态。
2. 这台机器离“能写网页 / 能写 Python 程序 / 能让 AI 辅助编程”还差什么。
3. 换一台机器时，怎样用同一份报告比较差异，并把报告交给 AI 助手给安装建议。

它会生成三份内容一致的报告：**HTML**（浏览器打开，适合人看，自带筛选交互）、**Markdown**（适合聊天框与笔记）、**JSON**（适合 AI、脚本和 CI）。

> **两种获取方式**：
> - **没有系统 Python / 离线机器**：到本仓库 **GitHub Releases** 下载发行压缩包（见下表），完整解压后双击即可，不需要管理员权限。Git 仓库本身**不包含** `.runtime` 二进制，所有离线包与 exe 包都由 GitHub Actions 在推送 `v*` 标签时自动构建并验证。
> - **本机已有 Python 3.8+**：直接 clone 源码运行 `python env_check.py --no-network`。

### Releases 发行包怎么选

| 发行压缩包 | 适用场景 | 入口与特点 |
|---|---|---|
| `devcheckup-*-win64-offline.zip` | 离线机房、无外网、杀软严格的环境（**优先推荐**） | 解压后运行 `run-windows.cmd`；内置官方 PSF 签名便携 Python 3.12.10（签名校验后打包），每个 exe 均为官方原生签名 |
| `devcheckup-*-win64-exe.zip` | 想直接双击单个程序、自动弹出网页报告 | 解压后保留整个 `devcheckup` 文件夹，双击 `devcheckup.exe`；PyInstaller 打包，无需 Python，自动打开 HTML 报告并支持回车退出 |

两种压缩包都会附带对应的 `.sha256` 校验文件。

## AI 辅助开发说明

本项目采用「**人类提出需求与验收标准、负责多机实测把关；AI 辅助编写代码、排查缺陷与整理文档**」的协作模式开发，主要使用的代码辅助 AI 模型为：

- **DeepSeek V4.1 Flash**（深度求索）：早期版本（1.0.0）的主体功能实现、Windows 便携 Python 引导与无 Python 回退方案、初版测试与中文文档。
- **Kimi K3.2-Flash**（月之暗面）：1.0.1 实机审计与关键缺陷修复（中文路径启动器编码、不可迁移 `pip.exe`、Windows 11 识别、`python -m pip` 交叉验证）、1.1.0 双击交互体验与 PyInstaller 打包适配、1.2.0 中英文双语报告（`--lang`）、GitHub Actions CI/Release 自动打包流程及开源仓库整理。

版本演进详情见 [`CHANGELOG.md`](CHANGELOG.md)。

---

## 30 秒上手

### Windows

1. 到 **Releases** 页面下载离线完整包（`devcheckup-*-win64-offline.zip`）并完整解压，双击 `run-windows.cmd`（若下载的是 `devcheckup-*-win64-exe.zip`，则双击文件夹里的 `devcheckup.exe`）。不要把启动脚本单独复制出来，要连同包内 `.runtime\python` 或 `devcheckup.exe` 所在的完整目录一起保留。若从源码仓库直接运行，则使用系统 Python 3.8+（或先用在线引导自动补齐 `.runtime`）。
2. 没有系统 Python 时会使用工具目录自带的 `.runtime\python`（Windows x64，Python 3.12.10 + pip 26.3.1），不联网、不需要管理员权限，直接生成完整版报告。离线时如果没有特别必要，可运行 `run-windows.cmd --no-network` 跳过约几秒的网络探测。
3. 要把结果交给 AI 时，优先发送 `env-report.md` 或 `env-report.json`。

启动器会依次寻找：`py -3`、PATH 中的 `python` / `python3`、常见安装目录、DSH 自带运行时；都没有时由引导脚本使用 `.runtime\python`。找到任意一个 Python 3.8+ 后即运行完整版。

**仅当系统 Python 和 `.runtime\python` 都不存在时**，启动器才会调用 [`bootstrap-windows.ps1`](bootstrap-windows.ps1) 尝试联网自动补环境：

1. 从 python.org 下载官方 Python 3.12.10 embeddable ZIP；官方源不可达时自动改用 npmmirror / 华为云镜像。
2. 校验 `python.exe` 的 Authenticode 签名必须为 Python Software Foundation。
3. 解压到 `env-check\.runtime\python`，并从 PyPI 镜像（清华 / 阿里云 / 官方）安装 pip 到同一目录。
4. 只在本次运行及子进程里把这套 Python 放到 PATH 前面，再运行 `env_check.py` 的完整版。

这条在线引导不需要管理员权限，不写系统目录、注册表或系统 PATH。下载成功后同一目录下次可以直接离线复用。

如果 `.runtime` 被删掉且处于离线环境（或下载失败、设置了 `ENV_CHECK_NO_AUTO_INSTALL=1`、或传入 `--no-network`），启动器会自动退回 Windows 自带的 PowerShell 快速版 [`fallback-windows.ps1`](fallback-windows.ps1) 并生成精简报告。快速版支持 `--output-dir`、`--label`、`--show-identity`、`--fail-on-unready`，其余完整体检参数会被忽略。

### Linux / macOS

```sh
chmod +x run-unix.sh
./run-unix.sh
```

等价于：

```sh
python3 env_check.py
```

### 直接运行引擎

```sh
python env_check.py                          # 全部内置方向 + 全部报告格式
python env_check.py --no-network             # 不发起任何外网探测
python env_check.py --profiles web,ai        # 只看网页与 AI
python env_check.py --format json --output-dir ./reports
python env_check.py --help
```

默认报告目录是**当前目录**下的 `env-check-report/`，每次运行会覆盖同名报告：

| 文件 | 用途 |
|---|---|
| `env-report.html` | 自包含可视化报告，无 CDN、无外部字体、无外部脚本；可直接双击离线打开 |
| `env-report.md` | 结构化 Markdown，适合粘贴给 AI 或贴进笔记 |
| `env-report.json` | 完整结构化数据，适合自动化、对比不同机器或二次处理 |

---

## 会检测什么

- **系统**：Windows / macOS / Linux 名称与版本、构建号、架构、位数、是否管理员 / root、是否 WSL、是否容器。
- **资源**：CPU 型号与逻辑核心数、物理内存（Windows / Linux 同时给出可用内存，macOS 目前只给出总量）、当前目录 / 用户目录 / 系统盘所在文件系统空间、NVIDIA GPU（通过 `nvidia-smi`，有则记录）。
- **环境**：Shell、终端宿主、语言环境、字符编码、时区、脚本自身的 Python 与 OpenSSL。
- **开发工具（90+ 候选）**：Git、GitHub CLI、curl、OpenSSH、PowerShell、常见系统包管理器、Python / pip / uv / Poetry / Conda、Node.js / npm / pnpm / yarn / bun / Deno、Java / Go / Rust / .NET / PHP / Ruby、gcc / clang / make / cmake、SQLite / PostgreSQL / MySQL 客户端、Docker / Podman / kubectl / Helm、云 CLI、编辑器 CLI、AI 编程 CLI。
- **图形程序**：Chrome / Edge / Firefox / Brave、VS Code / Cursor / Windsurf / Zed、JetBrains IDE、常见 AI 桌面程序等。Windows 读取卸载注册表里的相关条目，macOS 读取 `/Applications` 的 `Info.plist`，Linux 读取 `.desktop` 文件。
- **AI 工具**：AI CLI 与相关桌面应用、常见 API Key **环境变量是否存在**、自定义 AI 端点变量、本机 `127.0.0.1:11434` 的 Ollama 服务与模型列表。
- **网络**：默认对 example.com、npm 官方源、PyPI 官方源、GitHub、npm 国内镜像、PyPI 清华镜像做轻量连通性探测（HEAD，必要时极小 Range GET）；统计延迟、HTTP 状态与响应头估算的时钟偏差。
- **代理与源**：代理环境变量、Windows 系统代理设置（仅读取展示）、npm / pip / uv / Yarn / Go 镜像环境变量、自定义 AI 端点环境变量；全部脱敏。
- **Python 运行环境**：`ssl`、`sqlite3`、`venv`、`ensurepip`、`pip`、`tkinter` 模块可用性，默认 CA 配置和已加载 CA 证书数量。
- **Git**：是否配置 `user.name` / `user.email`（只记录是与否，不记录姓名邮箱）、`core.autocrlf`、`init.defaultBranch`、常见 SSH 密钥是否存在。
- **Windows 开发设置**：长路径支持、开发人员模式、当前 PowerShell 执行策略；检测 WSL 组件与已安装发行版。
- **三个适配方向**：网页前端、Python 程序、AI 辅助；每项标为必需或可选，并给出缺失时的安装建议。

完整候选工具与默认最低版本都在 [`env_check.py`](env_check.py) 中，可在 JSON 配置里覆盖或扩展。

---

## 结论怎么读

每个适配方向有三种状态：

| 状态 | 含义 |
|---|---|
| **已就绪** | 所有必需项通过。可选建议可能仍有缺口，但不影响开工。 |
| **基本就绪** | 没有必需项缺失，但存在需要人工确认的必需项，例如版本低于建议、或已安装 AI 客户端但登录状态无法自动验证。 |
| **待补齐** | 至少一个必需项缺失。报告会给出安装方向。 |

每项检查的具体结果：

| 结果 | 含义 |
|---|---|
| 就绪 | 找到可用工具或应用。版本未知也算已找到，但会在详情中写明。 |
| 未检测到 | 在 PATH、常见安装位置与相关应用列表里都没找到。 |
| 需确认 | 找到了，但版本低于建议值；或 AI 客户端已安装但无法自动验证订阅登录 / API 凭据。 |
| 提示 | 不阻塞开工的信息，例如开发人员模式未启用、内存低于 8 GB。 |

**版本“建议最低值”是工程建议，不是硬性事实。** 例如默认把 Node.js 20+、Python 3.10+、Git 2.30+ 标为建议；旧版本仍可工作，但会显示“需确认”。在配置的 `minimum_versions` 中可按单位规范调整。

### 默认三个方向的必需项

| 方向 | 必需项 | 可选建议 |
|---|---|---|
| 网页前端 `web` | Node.js ≥20；npm / pnpm / yarn / bun 任一；Chrome / Edge / Firefox / Brave 任一；Git ≥2.30 | 编辑器；pnpm / yarn / bun 任一 |
| Python 程序 `python` | Python ≥3.10；`python -m pip` 实测可用或 pip / uv / Poetry / Conda 任一；Git ≥2.30 | 编辑器；uv / Poetry |
| AI 辅助 `ai` | AI CLI 或相关桌面应用任一；模型访问方式（任一常见 API Key 环境变量、带模型的本地 Ollama，或已发现 AI 客户端时标为需人工确认） | Git；Node.js；Ollama |

浏览器、编辑器等图形程序既会在“工具清单”中按 PATH / 常见安装目录定位，也会参考“相关已安装应用”列表；任一来源找到即可。

---

## 隐私与只读边界

设计目标是把报告做成能直接交给 AI 分析的最小信息集。

- **默认隐藏**机器名与用户名；加 `--show-identity` 才会显示。用户名主目录在路径里统一显示为 `~`。
- **API Key 不落盘、不打印、不出现在任何报告里。** 只判断环境变量是否存在且非空，不验证有效性、额度或所属账号。
- **代理凭据、URL 用户名密码、查询串与片段全部去除**；只保留 scheme、主机、端口（少量场景不含 path）。`NO_PROXY` 只报告条数。
- **不导出完整环境变量，不读取 shell 历史、浏览器数据、项目文件或密钥文件内容。** 只检查常见 SSH 密钥文件是否存在。
- **相关已安装应用只保留名称匹配开发工具的条目**，不采集完整软件清单。
- **只读检测**：不安装、不修改 PATH、不写入系统设置、不配置代理、不执行修复。脚本调用的都是 `--version`、`which`、注册表读取、`git config --get`、`Get-ExecutionPolicy` 等读取类操作。
- **主动网络行为**只有两块：可关闭的连通性探测（`--no-network` 可完全跳过），以及对本机 `127.0.0.1:11434` 的 Ollama 查询。没有上传报告到任何服务器，没有公共 IP 查询。

分享前仍建议预览 Markdown / HTML：报告会包含操作系统版本、硬件概况、已安装工具的位置（用户目录已缩写为 `~`）、代理主机端口与内网域名、相关应用名称、你传入的 `--label`。

报告默认不能保证“完全匿名”：内部软件版本、代理服务器主机名或标签仍可能识别到具体环境。需要对外分享时，请先打开报告粗看一遍。

---

## 常用参数

```text
--profiles LIST       适配方向，逗号分隔：web,python,ai 或 all
--config FILE         JSON 配置文件；默认尝试读取脚本同目录的 env_check_config.json（若存在）
--no-network          跳过所有外网探测；本地 Ollama 查询仍执行
--format LIST         输出格式，逗号分隔：json,md,html
--output-dir DIR      报告目录，默认 ./env-check-report
--label TEXT          给报告起别名，例如“机房-A / 家里电脑”；不要放隐私
--show-identity       显示真实主机名与用户名（默认隐藏）
--fail-on-unready     任一已选方向不是“已就绪”时退出码为 2，适合 CI 或装机验收
--open-report         报告生成后用默认浏览器打开 HTML 报告（需包含 html 格式）
--no-pause            双击无参运行时结束后也不等待回车
--lang zh|en          终端、Markdown 与 HTML 报告语言（默认 zh 中文；en 英文；兜底快速版同样支持）
--verbose, -v         终端额外列出已发现工具与可选缺口
--version             显示脚本版本
--help                查看帮助
```

退出码：`0` 生成成功；`1` 检测或报告生成发生未预期异常；`2` 使用了 `--fail-on-unready` 且存在未就绪方向（含“需确认”），或参数语法错误（`argparse`）；`3` 配置错误 / 启动器找不到 Python；`4` 报告写入失败；`130` 用户按 Ctrl+C 取消。

示例：

```sh
python env_check.py --label "机房-A" --no-network
python env_check.py --profiles web,ai --format md,json --output-dir D:\env-reports
python env_check.py --fail-on-unready --profiles web --format json
python env_check.py --config env_check_config.json --profiles mobile --label "我的 Flutter 工作站"
```

### 双击运行与打包成 exe 的体验

- **直接双击 `.exe` 或 `.py`（不带任何命令行参数）**：体检完成后自动用默认浏览器打开 `env-report.html`；若运行在交互式终端窗口中，结束前会显示「按回车键关闭本窗口」，避免窗口一闪而过。加 `--no-pause` 可关闭这一等待（`run-windows.cmd` 双击时会自动带上 `--open-report --no-pause`，复用批处理自身的 `pause` 不重复按键）。
- **打包成 exe（PyInstaller）时**：推荐 `--onedir --console` 保留控制台信息，按需加 `--hidden-import sqlite3`；报告里「脚本 Python」一栏会改标为「打包运行时（内嵌 Python）」，仅说明 exe 内嵌解释器版本与内嵌库情况，不代表系统 Python 环境（系统 Python 仍以工具清单为准）。桌面演示版命令：`pyinstaller --clean --noconfirm --onedir --console --hidden-import sqlite3 --name env-check env_check.py`。

---

### 中英文双语报告（`--lang`）

加 `--lang en` 可让终端摘要、Markdown 和 HTML 报告以英文输出（默认 `--lang zh` 中文），例如：

```sh
python env_check.py --no-network --lang en
# Windows 启动器同样支持：
run-windows.cmd --no-network --lang en
```

无 Python 的快速兜底脚本同样识别 `--lang en`（并在 `meta.lang` 中记录 `"en"`）。配置文件中也支持顶层 `"lang": "en"`，命令行 `--lang` 优先级更高。

## 定制：给不同机器 / 不同工种加检查项

复制 [`env_check_config.example.json`](env_check_config.example.json) 为 `env_check_config.json` 放在脚本旁边（自动读取），或运行时用 `--config` 指定。

示例配置演示两件事：

1. 新增一个候选工具 `flutter`；
2. 新建一个 `mobile` 方向，要求 `flutter` 命令存在。

启用示例里的移动开发方向：

```sh
python env_check.py --config env_check_config.json --profiles mobile
```

### 顶层字段

| 字段 | 类型 | 说明 |
|---|---|---|
| `profiles` | 字符串数组 | 默认检查哪些方向；命令行 `--profiles` 优先 |
| `lang` | 字符串 | `"zh"` 或 `"en"`，报告语言；命令行 `--lang` 优先（离线包回退精简版同样支持） |
| `network` | 布尔 | 是否做外网探测；命令行 `--no-network` 可强制关闭 |
| `network_timeout` | 数字 | 单次 HTTP 尝试超时秒数，0.5–30，默认 2.0；每个目标最多做 HEAD 与极小 GET 两次尝试，总时限约 `2 × 该值 + 0.5` 秒 |
| `network_targets` | 对象数组 | `[{"label":"公司 npm 源","url":"https://npm.example.com/-/ping"}]`，最多 20 个 |
| `formats` | 字符串数组 | `json` / `md` / `html` 的组合 |
| `show_identity` | 布尔 | 是否在报告里显示真实机器名 / 用户名 |
| `fail_on_unready` | 布尔 | 任一已选方向未完全就绪时退出码 2 |
| `minimum_versions` | 对象 | `{"node":"22.0","python":"3.11"}` 覆盖内置建议最低版本 |
| `extra_tools` | 对象数组 | 追加候选工具，最多 80 个 |
| `extra_requirements` | 对象 | 给已有方向追加检查项，或新建自定义方向 |

配置中出现未知字段会直接报配置错误，避免拼写错误静默失效。

### `extra_tools` 字段

```json
{
  "id": "my_tool",
  "name": "My Tool",
  "category": "other",
  "commands": ["my-tool"],
  "version_args": ["--version"],
  "paths": ["{HOME}/.local/bin/my-tool"],
  "timeout": 5,
  "allow_execute": true,
  "hint": "安装并加入 PATH。"
}
```

- `id`：小写字母、数字、下划线，2–32 位，不能与内置重复。
- `commands`：通过 PATH 查找的命令名；`paths`：直接候选路径；两者至少一个。
- 路径模板支持 `{HOME}`、`{PROGRAMFILES}`、`{PROGRAMFILES_X86}`、`{LOCALAPPDATA}`、`{SYSTEMROOT}`、`{PROGRAMDATA}`；缺失的占位符对应路径会被忽略。
- `version_args`：版本参数数组，默认 `["--version"]`；`timeout` 为 0.5–30 秒。
- `allow_execute: false` 时只定位文件、不运行它（适合 GUI 程序）。
- `category` 建议用内置类别：`vcs`、`network`、`shell`、`package`、`python`、`web`、`runtime`、`build`、`database`、`container`、`editor`、`browser`、`ai`、`cloud`、`other`。若设为 `ai`，会参与 AI 客户端判定。

### `extra_requirements` 字段

```json
{
  "mobile": [
    {
      "label": "Flutter SDK",
      "any_tools": ["flutter"],
      "any_apps": [],
      "required": true,
      "purpose": "跨平台移动应用开发",
      "hint": "安装 Flutter 并加入 PATH。"
    }
  ]
}
```

- 若方向名不在内置里，会自动新建一个自定义方向，标题为方向名；记得把它加入 `profiles` 或通过 `--profiles` 选择。
- `any_tools` 是工具 id 的 OR 列表；`any_apps` 是应用类别（`browser`、`editor`、`ai`、`container`、`vcs`、`terminal`、`runtime`、`database`、`cloud`）的 OR 列表；也可以使用 `"special": "ai_access"` 复用模型访问判定。
- `required` 默认 `true`；`purpose` 与 `hint` 可选。每题都会显示在报告与 JSON 里。

### 自定义网络探测

```json
{
  "network_targets": [
    {"label": "公司 npm 镜像", "url": "https://npm.example.com/-/ping"},
    {"label": "GitLab", "url": "https://git.example.com/users/sign_in"}
  ]
}
```

目标必须是 `http://` 或 `https://`；报告的 URL 显示会自动去掉账号与查询串。探测走 Python `urllib` 的默认规则（优先使用 `HTTP_PROXY` / `HTTPS_PROXY` 环境变量；在 Windows 未设环境变量代理时，`urllib` 也会读取系统代理注册表设置，但**不执行 PAC 脚本**）。如果浏览器能打开但探测失败，请显式设置 `HTTP_PROXY` / `HTTPS_PROXY` 或使用 `--no-network`。

---

## 边界与已知限制

- **Windows 10 已实测**：完整版、内置 `.runtime` 的离线完整版（断网、PATH 中没有任何系统 Python）、联网自动下载便携 Python / pip 引导、无 Python 快速版和启动器自动回退路径都在 Windows PowerShell 5.1 上验证过。Linux / macOS 使用同一套 Python 标准库跨平台接口实现，但当前构建环境无法实机运行这两个系统，首次在目标机使用时请确认输出。启动器 [`run-unix.sh`](run-unix.sh) 需 POSIX `sh`。
- **自动安装只补全“完整版体检运行所需的 Python 3.12.10 + pip”**，不会自动安装 Node.js、Git、编辑器、浏览器、AI CLI 或其他缺少的开发工具；这些会在完整版报告里继续按实际情况显示为缺失并给出安装建议。如果你需要连开发工具也自动安装，需要先明确要装哪些工具、是否允许使用 winget/系统安装器以及是否接受管理员权限。
- **内置的离线运行时是 Windows x64 版本**（embeddable 发行版，无 tkinter/venv，报告会如实显示），适用于 Windows 10/11 x64。ARM64 或 32 位 Windows 机器请使用系统 Python，或联网让引导脚本下载对应架构的运行时。
- **无 Python 快速版是精简报告**：不执行工具版本命令，不做网络、代理详情、系统代理、Git 配置、SSH 密钥、Python 模块、WSL 发行版与 Windows 开发设置检查；其 JSON 结构与完整版不完全相同，`meta.fallback` 为 `true`，`fallback.not_checked` 列出了缺口。Windows 之外没有无 Python 回退。
- **人工判断不能完全自动化**：API Key 是否有余额、AI 订阅是否登录、浏览器是否真的能完成业务、某个网站能否从公司网络访问，都不在脚本能力内。脚本只负责把可观察的环境事实收集齐。
- **不是安全扫描器**：不检查漏洞、补丁、杀毒、合规基线；只包含少量与开发直接相关的 Windows 设置。
- **不是性能基准**：不跑分、不压测；只采集硬件与可用资源。
- **应用检测是启发式的**：Windows 只匹配卸载注册表里的相关名称；macOS 只扫描常见 `/Applications` 路径；Linux 只读 `.desktop` 文件。便携版、绿色版、企业自建安装包、IDE 内 AI 插件（如 VS Code Copilot / Cline 扩展）可能漏检。建议以 `--verbose` 和工具清单为准，或按上面的配置扩展。
- **版本号取输出里的第一个像版本号的数字串**：个别包装脚本可能输出特殊格式导致识别不到或识别错误；这类情况会显示“版本未识别 / 需确认”，不会当成完全不存在。
- **Ollama 只探测 `127.0.0.1:11434`**。若设置了 `OLLAMA_HOST` 指向远程地址，报告会提示，但不会自动探测远程主机。
- **WSL 只列出发行版名称**，不会逐个进入发行版内部扫描工具；如需要，请在 WSL 里再运行一次本脚本。
- **容器内看到的是容器视角**：CPU / 内存 / 系统盘与宿主机不同，报告会提示；不要在容器里推断宿主机环境。
- **第三方命令的副作用取决于工具本身**：脚本只调用 `--version` 等读取类命令，并设置 `CI=1`、`NO_UPDATE_NOTIFIER=1` 尽量抑制更新检查；不能保证某个第三方 CLI 的 `--version` 完全不写缓存或日志。
- **网络探测只是轻量连通性检查**：HTTPS 可能被透明代理或公司网关拦截，HEAD 也可能被个别站点拒绝（脚本会尝试极小 GET）；结果不等同于浏览器实测，也不代表包管理器实际安装会成功。
- **Windows Store 的 Python 执行别名会被识别为“未安装”**：`WindowsApps\python.exe` 可能只是商店占位程序，运行失败且无版本号时不会误报为已安装 Python。
- **`nvidia-smi` 看不到的 GPU 不会显示**：集成显卡、AMD GPU、无驱动的 NVIDIA GPU 可能为空；这不代表机器没有图形能力。
- **默认最低版本会随生态变化而变旧**：建议每年按团队基线在配置里覆盖，修改无需改脚本。该工具只提供建议，不代表任何厂商支持承诺。

---

## 测试与维护

```sh
python test_env_check.py -v
```

[`test_env_check.py`](test_env_check.py) 覆盖版本解析、URL 脱敏、适配判定、配置校验、CLI 退出码、进程树超时终止、端到端报告写入，以及 Win11 识别、`python -m pip` 交叉验证、中文路径启动器与 1.1.0 双击体验/打包运行时标识回归测试；端到端测试还会注入一个假的 API Key 与带密码的代理，确认它们不会出现在任何报告文件里。当前共 35 个测试，只用标准库。

文件说明：

| 文件 | 作用 |
|---|---|
| [`env_check.py`](env_check.py) | 唯一核心引擎，单文件、零第三方依赖 |
| [`run-windows.cmd`](run-windows.cmd) | Windows 双击启动器（自动寻找 Python；找不到时先自动下载便携 Python，失败再用 PowerShell 快速版） |
| [`bootstrap-windows.ps1`](bootstrap-windows.ps1) | 把便携 Python + pip 下载到 `.runtime\python` 并运行完整版（失败时启动器回退到快速版） |
| [`fallback-windows.ps1`](fallback-windows.ps1) | Windows 自带 PowerShell 的离线快速体检（UTF-8 BOM，Windows PowerShell 5.1+） |
| `.runtime\python` | Windows x64 便携 Python 3.12.10 + pip 模块（**不提交进 Git 仓库**，仅随 Release 离线 zip 附带，由构建脚本生成） |
| [`scripts/build_offline_zip.py`](scripts/build_offline_zip.py) | 便携 Python 离线包构建脚本：下载/校验 Python embed 与 pip wheel、清理不可迁移的 `pip*.exe`、跑受限 PATH 离线冒烟后打包并生成 SHA-256 文件 |
| [`scripts/build_exe_zip.py`](scripts/build_exe_zip.py) | PyInstaller `devcheckup.exe` 包构建脚本：`--onedir --console` 打包（含 `--hidden-import sqlite3`），验证版本与 frozen 离线报告后压缩并生成 SHA-256 文件 |
| [`run-unix.sh`](run-unix.sh) | Linux / macOS 启动器 |
| [`env_check_config.example.json`](env_check_config.example.json) | 配置示例（复制为 `env_check_config.json` 后生效；该文件已被 `.gitignore` 忽略，避免误提交内网地址） |
| [`test_env_check.py`](test_env_check.py) | 单元测试、回归测试与端到端测试 |

修改脚本后至少运行一次测试；发布到新系统前，建议分别在 Windows、Linux、macOS 生成一轮报告并做人工检查。

---

## 把报告交给 AI 时可以直接这样说

```text
这是我机器的环境体检报告（env-report.md 或 env-report.json）。
请先只根据报告里的事实，不假设我没告诉你的信息：
1. 用三句话总结这台机器现在能做什么、还不能做什么；
2. 针对“待补齐 / 需确认”的项，按“先装什么、后装什么”的顺序给出最小安装步骤；
3. 如果有旧版本、代理、执行策略、磁盘或内存提醒，说明风险和是否需要处理；
4. 不要让我手动贴 API Key，也不要建议把密钥写入代码或报告。
```

如果你在机房和家里各跑一次，把两份 JSON 一起发给 AI，请它按 `profiles[].requirements[]` 和 `tools[]` 做差异对比，比截屏或口头描述可靠得多。
