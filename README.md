# devcheckup · 离线可用的开发环境体检

> [!IMPORTANT]
> **本项目已归档，不再维护。**
> 仓库已设为只读（Archived）：Issue / PR 关闭，不再接受新功能、缺陷修复或版本更新。
> 已发布的 [Releases](https://github.com/liurunzeeee-crypto/devcheckup/releases) 仍可正常下载；代码按 MIT 协议保留，可自由 fork 后自行维护。
> 归档时间：2026-12-25。

[English README](README.en.md)

`devcheckup` 是一个**只读、零第三方依赖**的环境体检工具，回答三个问题：

1. **现在有什么**：系统、资源、运行时、开发工具、编辑器、浏览器、AI 工具与网络状态。
2. **还差什么**：离「能写网页 / 能写 Python 程序 / 能让 AI 辅助编程」还差哪些必需项。
3. **换台机器怎么比**：用同一份报告对比差异，并直接交给 AI 助手给安装建议。

一次运行产出三份内容一致的报告：

| 报告 | 用途 |
|---|---|
| `env-report.html` | 浏览器打开，自包含、离线可用，带筛选与搜索 |
| `env-report.md` | 适合粘贴进聊天框、笔记或 Issue |
| `env-report.json` | 适合 AI、脚本、CI 与机器间对比 |

> **命名说明**：仓库名为 `devcheckup`，核心脚本为 `env_check.py`；终端标题与报告里的 `meta.tool` 仍为 `env-check`，默认报告目录为 `env-check-report/`。三者指的是同一个工具。

---

## 目录

- [快速开始](#快速开始)
- [报告输出](#报告输出)
- [常用参数](#常用参数)
- [会检测什么](#会检测什么)
- [结论怎么读](#结论怎么读)
- [隐私与只读边界](#隐私与只读边界)
- [定制：给不同机器 / 工种加检查项](#定制给不同机器--工种加检查项)
- [边界与已知限制](#边界与已知限制)
- [把报告交给 AI](#把报告交给-ai)
- [测试与仓库结构](#测试与仓库结构)
- [AI 辅助开发说明](#ai-辅助开发说明)
- [许可](#许可)

---

## 快速开始

### 方式一：下载 Release 发行包（Windows，推荐）

| 发行包 | 适用场景 | 入口与特点 |
|---|---|---|
| `devcheckup-*-win64-offline.zip` | 离线机房、无外网、杀软严格的环境（**优先推荐**） | 完整解压后运行 `run-windows.cmd`；内置经 PSF 签名校验的便携 Python 3.12.10 |
| `devcheckup-*-win64-exe.zip` | 想直接双击出报告 | 保留整个 `devcheckup` 文件夹，双击 `devcheckup.exe`；PyInstaller 打包，自动打开 HTML 报告 |

两种压缩包都附带 `.sha256` 校验文件。仓库本身**不包含** `.runtime` 二进制，所有离线包与 exe 包由 GitHub Actions 在推送 `v*` 标签时自动构建并验证。

**三步上手：**

1. 从 Releases 下载并**完整解压**（不要只把启动脚本单独复制出来，需保留 `.runtime\python` 或 `devcheckup.exe` 所在目录）。
2. 双击 `run-windows.cmd`（或 `devcheckup.exe`）——不需要管理员权限，不用装 Python。
3. 把 `env-report.md` 或 `env-report.json` 交给 AI 助手。

离线环境可加 `--no-network` 跳过几秒的网络探测：

```bat
run-windows.cmd --no-network
```

<details>
<summary><b>Windows 启动器的完整回退链路（点开查看）</b></summary>

启动器按以下顺序寻找 Python：

1. `py -3`
2. PATH 中的 `python` / `python3`
3. 常见安装目录
4. DSH 自带运行时
5. 工具目录自带的 `.runtime\python`（Windows x64，Python 3.12.10 + pip 26.3.1，不联网）

找到任意一个 Python 3.8+ 即运行完整版。

**仅当以上都不存在时**，才会调用 [`bootstrap-windows.ps1`](bootstrap-windows.ps1) 联网补环境：

1. 从 python.org 下载官方 Python 3.12.10 embeddable ZIP（官方源不可达时改用 npmmirror / 华为云镜像）。
2. 校验 `python.exe` 的 Authenticode 签名必须为 Python Software Foundation。
3. 解压到 `env-check\.runtime\python`，并从 PyPI 镜像（清华 / 阿里云 / 官方）安装 pip。
4. 只在本次运行及子进程里把这套 Python 放到 PATH 前面，再运行完整版。

该引导不需要管理员权限，不写系统目录、注册表或系统 PATH；成功后同一目录下次可直接离线复用。若以下任一情况发生——`.runtime` 被删且处于离线环境、下载失败、设置了 `ENV_CHECK_NO_AUTO_INSTALL=1`、传入 `--no-network`——启动器会自动退回 Windows 自带的 PowerShell 快速版 [`fallback-windows.ps1`](fallback-windows.ps1)，生成精简报告。快速版只支持 `--output-dir`、`--label`、`--show-identity`、`--fail-on-unready`，其余参数被忽略。

</details>

### 方式二：从源码运行（Windows / macOS / Linux）

需要已有 Python 3.8+：

```sh
python env_check.py --no-network
```

也可以走启动器：

```sh
# Linux / macOS
chmod +x run-unix.sh && ./run-unix.sh

# Windows
run-windows.cmd --no-network
```

### 方式三：直接调用引擎

```sh
python env_check.py                          # 全部内置方向 + 全部报告格式
python env_check.py --no-network             # 不发起任何外网探测
python env_check.py --profiles web,ai        # 只看网页与 AI
python env_check.py --format json --output-dir ./reports
python env_check.py --help
```

---

## 报告输出

默认写入**当前目录**下的 `env-check-report/`，每次运行覆盖同名文件：

| 文件 | 用途 |
|---|---|
| `env-report.html` | 自包含可视化报告，无 CDN、无外部字体、无外部脚本，可直接双击离线打开 |
| `env-report.md` | 结构化 Markdown，适合粘贴给 AI 或贴进笔记 |
| `env-report.json` | 完整结构化数据，适合自动化、对比不同机器或二次处理 |

**双击行为**：直接双击 `devcheckup.exe` 或 `env_check.py`（不带任何参数）运行时，体检结束后会自动用默认浏览器打开 `env-report.html`；若处于交互式终端，结束前会显示「按回车键关闭本窗口」，避免窗口一闪而过（非交互管道 / CI 自动跳过等待）。`run-windows.cmd` 双击时会自动传 `--open-report --no-pause`，复用批处理自身的 `pause`，不重复按键。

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
--lang zh|en          终端、Markdown 与 HTML 报告语言（默认 zh；兜底快速版同样支持）
--verbose, -v         终端额外列出已发现工具与可选缺口
--version             显示脚本版本
--help                查看帮助
```

**退出码**：`0` 成功；`1` 检测或报告生成发生未预期异常；`2` 使用了 `--fail-on-unready` 且存在未就绪方向（含“需确认”），或参数语法错误；`3` 配置错误 / 启动器找不到 Python；`4` 报告写入失败；`130` 用户按 Ctrl+C 取消。

**示例：**

```sh
python env_check.py --label "机房-A" --no-network
python env_check.py --profiles web,ai --format md,json --output-dir D:\env-reports
python env_check.py --fail-on-unready --profiles web --format json
python env_check.py --config env_check_config.json --profiles mobile --label "我的 Flutter 工作站"
python env_check.py --no-network --lang en
run-windows.cmd --no-network --lang en
```

**关于打包成 exe**：推荐 `--onedir --console` 保留控制台输出，按需加 `--hidden-import sqlite3`。报告里「脚本 Python」一栏会改标为「打包运行时（内嵌 Python）」，仅说明 exe 内嵌解释器版本与内嵌库情况，不代表系统 Python 环境（系统 Python 仍以工具清单为准）。桌面演示版命令：

```sh
pyinstaller --clean --noconfirm --onedir --console --hidden-import sqlite3 --name env-check env_check.py
```

**关于双语报告（`--lang`）**：`--lang en` 同时切换终端摘要、Markdown 与 HTML 报告，`meta.lang` 记录当前语言，JSON 字段名与状态枚举保持稳定。配置文件也支持顶层 `"lang": "en"`，命令行 `--lang` 优先级更高。

---

## 会检测什么

| 类别 | 内容 |
|---|---|
| **系统** | Windows / macOS / Linux 名称与版本、构建号、架构、位数、是否管理员 / root、是否 WSL、是否容器 |
| **资源** | CPU 型号与逻辑核心数、物理内存（Windows / Linux 同时给出可用内存，macOS 仅总量）、当前目录 / 用户目录 / 系统盘空间、NVIDIA GPU（经 `nvidia-smi`，有则记录） |
| **环境** | Shell、终端宿主、语言环境、字符编码、时区、脚本自身的 Python 与 OpenSSL |
| **开发工具（90+ 候选）** | Git、GitHub CLI、curl、OpenSSH、PowerShell、包管理器；Python / pip / uv / Poetry / Conda；Node.js / npm / pnpm / yarn / bun / Deno；Java / Go / Rust / .NET / PHP / Ruby；gcc / clang / make / cmake；SQLite / PostgreSQL / MySQL 客户端；Docker / Podman / kubectl / Helm；云 CLI；编辑器 CLI；AI 编程 CLI |
| **图形程序** | Chrome / Edge / Firefox / Brave、VS Code / Cursor / Windsurf / Zed、JetBrains IDE、常见 AI 桌面程序。Windows 读卸载注册表，macOS 读 `/Applications` 的 `Info.plist`，Linux 读 `.desktop` |
| **AI 工具** | AI CLI 与相关桌面应用、常见 API Key **环境变量是否存在**、自定义 AI 端点变量、本机 `127.0.0.1:11434` 的 Ollama 服务与模型列表 |
| **网络** | 默认对 example.com、npm / PyPI 官方源、GitHub、npm 国内镜像、PyPI 清华镜像做轻量探测（HEAD，必要时极小 Range GET）；统计延迟、HTTP 状态与响应头估算的时钟偏差 |
| **代理与源** | 代理环境变量、Windows 系统代理（仅读取展示）、npm / pip / uv / Yarn / Go 镜像变量、自定义 AI 端点变量，全部脱敏 |
| **Python 运行环境** | `ssl`、`sqlite3`、`venv`、`ensurepip`、`pip`、`tkinter` 可用性，默认 CA 配置与已加载 CA 证书数量 |
| **Git** | 是否配置 `user.name` / `user.email`（只记录是与否，不记录内容）、`core.autocrlf`、`init.defaultBranch`、常见 SSH 密钥是否存在 |
| **Windows 开发设置** | 长路径支持、开发人员模式、当前 PowerShell 执行策略；WSL 组件与已安装发行版 |
| **三个适配方向** | 网页前端、Python 程序、AI 辅助；每项分必需 / 可选，缺失时给出安装建议 |

完整候选工具与默认最低版本都在 [`env_check.py`](env_check.py) 中，可通过 JSON 配置覆盖或扩展。

---

## 结论怎么读

**适配方向**有三种状态：

| 状态 | 含义 |
|---|---|
| **已就绪** | 所有必需项通过。可选建议可能仍有缺口，但不影响开工 |
| **基本就绪** | 必需项没有缺失，但存在需要人工确认的必需项（如版本低于建议、AI 客户端已装但登录状态无法自动验证） |
| **待补齐** | 至少一个必需项缺失，报告会给出安装方向 |

**单项检查**的结果：

| 结果 | 含义 |
|---|---|
| 就绪 | 找到可用工具或应用。版本未知也算已找到，但详情里会写明 |
| 未检测到 | PATH、常见安装位置与相关应用列表里都没找到 |
| 需确认 | 找到了，但版本低于建议值；或 AI 客户端已装但无法自动验证订阅登录 / API 凭据 |
| 提示 | 不阻塞开工的信息，例如开发人员模式未启用、内存低于 8 GB |

> **版本「建议最低值」是工程建议，不是硬性事实。** 默认把 Node.js 20+、Python 3.10+、Git 2.30+ 标为建议；旧版本仍可用，只是显示「需确认」。可在配置的 `minimum_versions` 里按团队规范调整。

### 默认三个方向的必需项

| 方向 | 必需项 | 可选建议 |
|---|---|---|
| 网页前端 `web` | Node.js ≥20；npm / pnpm / yarn / bun 任一；Chrome / Edge / Firefox / Brave 任一；Git ≥2.30 | 编辑器；pnpm / yarn / bun 任一 |
| Python 程序 `python` | Python ≥3.10；`python -m pip` 实测可用或 pip / uv / Poetry / Conda 任一；Git ≥2.30 | 编辑器；uv / Poetry |
| AI 辅助 `ai` | AI CLI 或相关桌面应用任一；模型访问方式（任一常见 API Key 环境变量、带模型的本地 Ollama，或已发现 AI 客户端时标为需人工确认） | Git；Node.js；Ollama |

浏览器、编辑器等图形程序既会在「工具清单」中按 PATH / 常见安装目录定位，也会参考「相关已安装应用」列表，任一来源找到即可。

---

## 隐私与只读边界

设计目标：把报告做成能直接交给 AI 分析的最小信息集。

- **默认隐藏**机器名与用户名，加 `--show-identity` 才显示；用户主目录在路径里统一显示为 `~`。
- **API Key 不落盘、不打印、不出现在任何报告里**，只判断环境变量是否存在且非空，不验证有效性、额度或所属账号。
- **代理凭据、URL 用户名密码、查询串与片段全部去除**，只保留 scheme、主机、端口；`NO_PROXY` 只报告条数。
- **不导出完整环境变量**，不读取 shell 历史、浏览器数据、项目文件或密钥文件内容；只检查常见 SSH 密钥文件是否存在。
- **只采集与开发相关的应用名称**，不采集完整软件清单。
- **只读检测**：不安装、不修改 PATH、不写系统设置、不配置代理、不执行修复；脚本只调用 `--version`、`which`、注册表读取、`git config --get`、`Get-ExecutionPolicy` 等读取类操作。
- **主动网络行为只有两块**：可关闭的连通性探测（`--no-network` 可完全跳过）与对本机 `127.0.0.1:11434` 的 Ollama 查询。没有上传报告到任何服务器，没有公共 IP 查询。

> **分享前请先预览。** 报告仍会包含操作系统版本、硬件概况、工具安装位置（用户目录已缩写）、代理主机端口与内网域名、相关应用名称以及 `--label` 内容。内部版本号、代理主机名或标签仍可能识别到具体环境——报告不保证「完全匿名」，对外分享前建议打开 Markdown / HTML 粗看一遍。

---

## 定制：给不同机器 / 工种加检查项

复制 [`env_check_config.example.json`](env_check_config.example.json) 为 `env_check_config.json` 放在脚本旁边（自动读取、已被 `.gitignore` 忽略，避免误提交内网地址），或用 `--config` 指定。

示例配置演示两件事：新增一个候选工具 `flutter`，并新建一个 `mobile` 方向要求 `flutter` 存在。启用方式：

```sh
python env_check.py --config env_check_config.json --profiles mobile
```

### 顶层字段

| 字段 | 类型 | 说明 |
|---|---|---|
| `profiles` | 字符串数组 | 默认检查哪些方向；命令行 `--profiles` 优先 |
| `lang` | 字符串 | `"zh"` 或 `"en"`；命令行 `--lang` 优先 |
| `network` | 布尔 | 是否做外网探测；命令行 `--no-network` 可强制关闭 |
| `network_timeout` | 数字 | 单次 HTTP 尝试超时秒数，0.5–30，默认 2.0；每个目标最多 HEAD + 极小 GET 两次尝试，总时限约 `2 × 该值 + 0.5` 秒 |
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
- `commands`：按 PATH 查找的命令名；`paths`：直接候选路径；两者至少一个。
- 路径占位符：`{HOME}`、`{PROGRAMFILES}`、`{PROGRAMFILES_X86}`、`{LOCALAPPDATA}`、`{SYSTEMROOT}`、`{PROGRAMDATA}`；缺失的占位符对应路径会被忽略。
- `version_args` 默认 `["--version"]`；`timeout` 为 0.5–30 秒。
- `allow_execute: false` 时只定位文件、不运行它（适合 GUI 程序）。
- `category` 建议使用内置类别：`vcs`、`network`、`shell`、`package`、`python`、`web`、`runtime`、`build`、`database`、`container`、`editor`、`browser`、`ai`、`cloud`、`other`。设为 `ai` 会参与 AI 客户端判定。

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

- 方向名不在内置里时会自动新建一个自定义方向，标题即方向名；记得把它加入 `profiles` 或通过 `--profiles` 选择。
- `any_tools` 是工具 id 的 OR 列表；`any_apps` 是应用类别（`browser`、`editor`、`ai`、`container`、`vcs`、`terminal`、`runtime`、`database`、`cloud`）的 OR 列表；`"special": "ai_access"` 可复用模型访问判定。
- `required` 默认 `true`；`purpose` 与 `hint` 可选。每条都会显示在报告与 JSON 里。

### 自定义网络探测

```json
{
  "network_targets": [
    {"label": "公司 npm 镜像", "url": "https://npm.example.com/-/ping"},
    {"label": "GitLab", "url": "https://git.example.com/users/sign_in"}
  ]
}
```

目标必须是 `http://` 或 `https://`，报告中的 URL 显示会自动去掉账号与查询串。探测遵循 Python `urllib` 默认规则：优先使用 `HTTP_PROXY` / `HTTPS_PROXY` 环境变量；Windows 未设环境变量代理时 `urllib` 也会读取系统代理注册表设置，但**不执行 PAC 脚本**。若浏览器能打开而探测失败，请显式设置代理变量或改用 `--no-network`。

---

## 边界与已知限制

- **Windows 10 已实测**：完整版、内置 `.runtime` 的离线完整版（断网、PATH 中无任何系统 Python）、联网自动下载便携 Python / pip 引导、无 Python 快速版与启动器自动回退路径都在 Windows PowerShell 5.1 上验证过。Linux / macOS 使用同一套 Python 标准库跨平台接口，但作者环境无法实机运行这两个系统，首次在目标机使用时请确认输出；[`run-unix.sh`](run-unix.sh) 需要 POSIX `sh`。
- **自动安装只补全「运行体检所需的 Python 3.12.10 + pip」**，不会安装 Node.js、Git、编辑器、浏览器、AI CLI 等开发工具；这些仍按实际情况显示为缺失并给建议。
- **内置离线运行时是 Windows x64 版本**（embeddable，无 tkinter / venv，报告会如实显示）。ARM64 或 32 位 Windows 请用系统 Python，或联网让引导脚本下载对应架构的运行时。
- **无 Python 快速版是精简报告**：不执行版本命令，不做网络、代理详情、系统代理、Git 配置、SSH 密钥、Python 模块、WSL 发行版与 Windows 开发设置检查；其 JSON 结构不同于完整版，`meta.fallback` 为 `true`，`fallback.not_checked` 列出缺口。Windows 之外没有无 Python 回退。
- **人工判断不能全自动**：API Key 是否有余额、AI 订阅是否已登录、浏览器能否完成业务、某网站能否从公司网络访问，都不在脚本能力内；脚本只负责把可观察的环境事实收集齐。
- **不是安全扫描器**：不检查漏洞、补丁、杀毒、合规基线；只包含少量与开发直接相关的 Windows 设置。
- **不是性能基准**：不跑分、不压测，只采集硬件与可用资源。
- **应用检测是启发式的**：Windows 只匹配卸载注册表名称，macOS 只扫常见 `/Applications`，Linux 只读 `.desktop`。便携版、绿色版、企业自建安装包、IDE 内 AI 插件（如 Copilot / Cline 扩展）可能漏检。以 `--verbose` 与工具清单为准，或用配置扩展。
- **版本号取输出里的第一个像版本号的数字串**：个别包装脚本格式特殊时会识别不到或识别错误，此时显示「版本未识别 / 需确认」，不会当成完全不存在。
- **Ollama 只探测 `127.0.0.1:11434`**。若设置了指向远程地址的 `OLLAMA_HOST`，报告会提示但不会探测远程主机。
- **WSL 只列出发行版名称**，不逐个进入发行版内部扫描；需要时请在里面再跑一次。
- **容器内看到的是容器视角**：CPU / 内存 / 系统盘与宿主机不同，报告会提示；不要在容器内推断宿主机环境。
- **第三方命令的副作用取决于工具本身**：脚本只调用 `--version` 等读取类命令，并设置 `CI=1`、`NO_UPDATE_NOTIFIER=1` 尽量抑制更新检查，但不能保证某个 CLI 的 `--version` 完全不写缓存或日志。
- **网络探测只是轻量连通性检查**：HTTPS 可能被透明代理或网关拦截，HEAD 也可能被个别站点拒绝（会尝试极小 GET）；结果不等同浏览器实测，也不代表包管理器安装一定成功。
- **Windows Store 的 Python 执行别名会被识别为「未安装」**：`WindowsApps\python.exe` 可能只是商店占位程序，运行失败且无版本号时不会误报。
- **`nvidia-smi` 看不到的 GPU 不会显示**：集成显卡、AMD GPU、无驱动的 NVIDIA GPU 可能为空，不代表机器没有图形能力。
- **默认最低版本会随生态变化而变旧**：建议每年按团队基线在配置里覆盖，无需改脚本。该工具只提供建议，不代表任何厂商支持承诺。

---

## 把报告交给 AI

```text
这是我机器的环境体检报告（env-report.md 或 env-report.json）。
请先只根据报告里的事实，不假设我没告诉你的信息：
1. 用三句话总结这台机器现在能做什么、还不能做什么；
2. 针对“待补齐 / 需确认”的项，按“先装什么、后装什么”的顺序给出最小安装步骤；
3. 如果有旧版本、代理、执行策略、磁盘或内存提醒，说明风险和是否需要处理；
4. 不要让我手动贴 API Key，也不要建议把密钥写入代码或报告。
```

在机房和家里各跑一次，把两份 JSON 一起发给 AI，让它按 `profiles[].requirements[]` 和 `tools[]` 做差异对比，比截屏或口头描述可靠得多。

---

## 测试与仓库结构

```sh
python test_env_check.py -v
```

当前共 **35 个测试**，只用标准库，覆盖版本解析、URL 脱敏、适配判定、配置校验、CLI 退出码、进程树超时终止、端到端报告写入，以及 Win11 识别、`python -m pip` 交叉验证、中文路径启动器、双击体验 / 打包运行时标识与双语报告的回归测试。端到端测试会注入假的 API Key 与带密码的代理，确认它们不会出现在任何报告文件里。

CI（GitHub Actions）：Windows / Ubuntu / macOS × Python 3.9 / 3.12 / 3.13 矩阵跑测试，额外检查 Python 3.8 语法兼容，并离线冒烟运行一次 JSON 报告。

| 文件 | 作用 |
|---|---|
| [`env_check.py`](env_check.py) | 唯一核心引擎，单文件、零第三方依赖 |
| [`run-windows.cmd`](run-windows.cmd) | Windows 双击启动器（自动寻找 Python；找不到时先自动下载便携 Python，失败再用 PowerShell 快速版） |
| [`bootstrap-windows.ps1`](bootstrap-windows.ps1) | 把便携 Python + pip 下载到 `.runtime\python` 并运行完整版 |
| [`fallback-windows.ps1`](fallback-windows.ps1) | Windows 自带 PowerShell 的离线快速体检（UTF-8 BOM，Windows PowerShell 5.1+） |
| `.runtime\python` | Windows x64 便携 Python 3.12.10 + pip（**不提交进 Git 仓库**，仅随 Release 离线 zip 附带） |
| [`scripts/build_offline_zip.py`](scripts/build_offline_zip.py) | 离线包构建脚本：下载 / 校验 Python embed 与 pip wheel、清理不可迁移的 `pip*.exe`、受限 PATH 离线冒烟后打包并生成 SHA-256 |
| [`scripts/build_exe_zip.py`](scripts/build_exe_zip.py) | PyInstaller `devcheckup.exe` 构建脚本：`--onedir --console`，验证版本与 frozen 离线报告后压缩并生成 SHA-256 |
| [`run-unix.sh`](run-unix.sh) | Linux / macOS 启动器 |
| [`env_check_config.example.json`](env_check_config.example.json) | 配置示例（复制为 `env_check_config.json` 后生效） |
| [`test_env_check.py`](test_env_check.py) | 单元测试、回归测试与端到端测试 |

---

## AI 辅助开发说明

本项目采用「**人类提出需求与验收标准、负责多机实测把关；AI 辅助编写代码、排查缺陷与整理文档**」的协作模式开发：

- **DeepSeek V4.1 Flash**（深度求索）：1.0.0 主体功能实现、Windows 便携 Python 引导与无 Python 回退方案、初版测试与中文文档。
- **Kimi K3.2-Flash**（月之暗面）：1.0.1 实机审计与关键缺陷修复（中文路径启动器编码、不可迁移 `pip.exe`、Windows 11 识别、`python -m pip` 交叉验证）、1.1.0 双击交互体验与 PyInstaller 打包适配、1.2.0 双语报告（`--lang`）、CI / Release 自动打包流程与开源仓库整理。

完整版本演进见 [`CHANGELOG.md`](CHANGELOG.md)。

---

## 许可

[MIT](LICENSE)。仓库已归档、不再维护，可自由 fork 与二次开发。
