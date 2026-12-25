# devcheckup: Offline-Ready Developer Environment Checkup

> [!IMPORTANT]
> **This project is archived and no longer maintained.**
> The repository is read-only (Archived): Issues / PRs are closed and no further features, fixes or releases will be made.
> Published [Releases](https://github.com/liurunzeeee-crypto/devcheckup/releases) remain downloadable, and the code stays available under MIT for anyone to fork and maintain.
> Archived on 2026-12-25.

[中文说明](README.md) | **English**

**devcheckup** (core engine: `env_check.py`) is a **read-only, zero-third-party-dependency** Python tool that answers three questions:

1. What does this machine have? (OS, CPU/RAM/disks, GPU, runtimes, dev tools, editors, browsers, AI CLIs, network reachability)
2. What is missing for **Web development**, **Python development**, or **AI-assisted coding**?
3. How do two machines differ, and how can I hand a clean report to an AI assistant?

It produces **three matching formats** from one dataset: **HTML** (self-contained, opens offline in a browser with search/filter controls), **Markdown** (paste into chat or notes), and **JSON** (for AI agents, scripts, and CI). Both **Chinese (`zh`)** and **English (`en`)** reports are supported via `--lang`.

> **Naming note**: the repository is `devcheckup` and the core engine is `env_check.py`; the terminal banner and `meta.tool` still read `env-check`, and the default report folder is `env-check-report/`. All three refer to the same tool.

## Contents

- [Why devcheckup?](#why-devcheckup)
- [Quick Start](#quick-start)
- [CLI Options](#cli-options-full-engine-env_checkpy)
- [Readiness Rules](#readiness-rules)
- [JSON Configuration](#json-configuration)
- [Privacy & Boundaries](#privacy--boundaries)
- [Development](#development)
- [AI-assisted development](#ai-assisted-development)
- [License](#license)

## Why devcheckup?

- **Runs without system Python on Windows**: download a Release zip — no admin rights, no internet needed with `--no-network`.
- **PowerShell fallback**: if both system Python and `.runtime` are missing, a built-in Windows PowerShell script still emits a quick offline summary (also supports `--lang en`, marked with `meta.fallback: true`).
- **Privacy by default**: hostnames and usernames are hidden unless `--show-identity` is passed; API keys are only checked by **environment variable name** (values are never read or written); proxy passwords, URL credentials and query strings are stripped.
- **Strictly read-only engine**: `env_check.py` never installs packages, changes PATH, edits the registry or changes proxy settings. Only `bootstrap-windows.ps1` (when Python is missing and network is allowed) can download a portable Python into the tool's own `.runtime` folder.

## Quick Start

### Option A — Prebuilt bundles from Releases (recommended on Windows)

| Release archive | Best for | How to run |
|---|---|---|
| `devcheckup-*-win64-offline.zip` | Offline labs, restricted machines, strict antivirus (**recommended**) | Extract completely, keep `.runtime\python` next to `run-windows.cmd`, then double-click `run-windows.cmd` (bundles official PSF-signed Python 3.12.10 with pip via `python -m pip`). |
| `devcheckup-*-win64-exe.zip` | Double-click an `.exe` and auto-open the HTML report | Extract completely, keep the whole `devcheckup` folder, then double-click `devcheckup.exe` (PyInstaller `--onedir`; auto-opens HTML in your browser and waits for Enter on close). |

Each zip ships with a matching `.sha256` checksum file. Note that unsigned PyInstaller executables are more likely to trigger SmartScreen/antivirus prompts than the official signed Python executable.

```bat
rem Offline check without external network requests:
run-windows.cmd --no-network

rem English terminal + Markdown + HTML report:
run-windows.cmd --lang en --no-network
```

Reports are written to `./env-check-report/` by default (`env-report.html`, `env-report.md`, `env-report.json`).

### Option B — Run from source (Windows / macOS / Linux)

Requires **Python 3.8+** on PATH:

```bash
python env_check.py --no-network
# launchers:
# Windows: run-windows.cmd --no-network
# Linux/macOS: sh run-unix.sh --no-network
```

## CLI Options (full engine `env_check.py`)

| Flag | Description |
|---|---|
| `--profiles LIST` | Profiles to evaluate, comma-separated: `web,python,ai` or `all` (default: all) |
| `--lang zh\|en` | Language for terminal summary, Markdown and HTML reports (`zh` default, `en` for English); also configurable as `lang` in JSON config |
| `--config FILE` | JSON config file (default: auto-loads `env_check_config.json` next to the script if present) |
| `--no-network` | Skip all external connectivity probes (local Ollama check on `127.0.0.1:11434` still runs) |
| `--format LIST` | Comma-separated output formats: `json,md,html` (default: all three) |
| `--output-dir DIR` | Output directory (default: `./env-check-report`, overwritten on each run) |
| `--label TEXT` | Label/alias for this report (max 60 chars; avoid private info) |
| `--show-identity` | Include real hostname and username in the report (hidden by default) |
| `--open-report` | Open the generated HTML report in the default browser after finishing |
| `--no-pause` | Never wait for Enter at the end, even on a bare double-click run |
| `--fail-on-unready` | Exit with code `2` if any selected profile is not fully `ready` (including `attention` items) |
| `--verbose, -v` | Also print discovered tools and optional gaps in the terminal |
| `--version` | Print engine version |

**Double-click behavior**: launching `devcheckup.exe` or `env_check.py` directly with **no arguments** (e.g. double-clicking) auto-opens the HTML report in your default browser and, when attached to an interactive console, waits for Enter so the window does not flash closed. In non-interactive pipes/CI it never blocks. `run-windows.cmd` passes `--open-report --no-pause` on double-click so its own `pause` is used once.

**Exit codes**: `0` success; `1` unexpected runtime/report generation error; `2` `--fail-on-unready` failed (or `argparse` syntax error); `3` config error or launcher could not find Python; `4` report write failure; `130` cancelled with Ctrl+C.

## Readiness Rules

Profiles produce `ready` (Ready), `attention` (Mostly ready) or `not_ready` (Not ready). Individual requirements produce `ok` (ready), `warn` (need confirmation, e.g. below minimum suggested version), or `missing`.

| Profile | Required items | Optional items |
|---|---|---|
| `web` (Web frontend) | Node.js >=20; any of npm/pnpm/yarn/bun; Chrome/Edge/Firefox/Brave; Git >=2.30 | Editor/IDE; pnpm/yarn/bun |
| `python` (Python development) | Python >=3.10; verified `python -m pip` or pip/pip3/uv/Poetry/Conda; Git >=2.30 | Editor/IDE; uv or Poetry |
| `ai` (AI-assisted coding) | Any AI CLI or AI desktop app; model access (common API Key env var, local Ollama with models, or `warn` when only an AI client is detected without verifiable login) | Git; Node.js; Ollama |

Minimum versions are engineering suggestions and can be overridden in JSON config via `minimum_versions`. Tool names and `hint` suggestions are translated according to `--lang`.

## JSON Configuration

Copy `env_check_config.example.json` to `env_check_config.json` next to `env_check.py` (auto-loaded; git-ignored so local internal mirror URLs are not committed by accident), or pass `--config FILE`.

**Top-level fields** (unknown fields are rejected with exit code 3 to catch typos):

| Field | Type | Description |
|---|---|---|
| `profiles` | string[] | Default profiles to check (CLI `--profiles` wins) |
| `lang` | `"zh"` or `"en"` | Report language (CLI `--lang` wins) |
| `network` | boolean | Enable external network probing (CLI `--no-network` forces off) |
| `network_timeout` | number | Per-HTTP-attempt timeout seconds, 0.5–30, default 2.0 (total per-target budget approx. `2 * value + 0.5`s) |
| `network_targets` | object[] | `[{"label":"Corp npm","url":"https://npm.example.com/-/ping"}]`, max 20 items, http/https only |
| `formats` | string[] | Combination of `"json"`, `"md"`, `"html"` |
| `show_identity` | boolean | Show real hostname/username (CLI `--show-identity` also enables) |
| `fail_on_unready` | boolean | Exit code 2 if any selected profile is not `ready` |
| `minimum_versions` | object | `{"node":"22.0","python":"3.11"}` overrides suggested minimum versions |
| `extra_tools` | object[] | Add up to 80 custom candidate tools |
| `extra_requirements` | object | Append requirements to existing profiles or create new custom profiles (max 20 profiles, 50 items each) |

### `extra_tools` fields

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
  "hint": "Install and add to PATH."
}
```

- `id`: lowercase letters, digits, underscores, 2–32 chars, must not duplicate an existing id.
- `commands` (PATH lookup) and/or `paths` (candidate file paths) required. Path placeholders: `{HOME}`, `{PROGRAMFILES}`, `{PROGRAMFILES_X86}`, `{LOCALAPPDATA}`, `{SYSTEMROOT}`, `{PROGRAMDATA}`.
- `version_args` default `["--version"]`; `timeout` 0.5–30s; set `allow_execute: false` for GUI apps you only want located without executing.
- `category` uses built-in categories: `vcs`, `network`, `shell`, `package`, `python`, `web`, `runtime`, `build`, `database`, `container`, `editor`, `browser`, `ai`, `cloud`, `other`. Using `ai` includes the tool in AI client detection.

### `extra_requirements` example

```json
{
  "mobile": [
    {
      "label": "Flutter SDK",
      "any_tools": ["flutter"],
      "any_apps": [],
      "required": true,
      "purpose": "Cross-platform mobile development",
      "hint": "Install Flutter and add it to PATH."
    }
  ]
}
```

`any_tools` is an OR-list of tool ids; `any_apps` is an OR-list of app categories (`browser`, `editor`, `ai`, `container`, `vcs`, `terminal`, `runtime`, `database`, `cloud`); `"special": "ai_access"` reuses the model-access check. Custom profile keys must match `^[a-z][a-z0-9_-]{1,31}$` and be selected via `profiles` in config or `--profiles mobile`.

## Privacy & Boundaries

- API Key values, proxy credentials, URL query strings and full environment variable dumps are never written to reports.
- Only development-related app names (from Windows uninstall registry keys, macOS `/Applications`, or Linux `.desktop` files) are collected.
- GUI browsers, Store Python execution aliases, WSL stubs and non-ASCII Windows paths are handled explicitly.
- Network probing sends HEAD (or tiny `Range: bytes=0-0` GET fallback on 403/405/501) and estimates clock skew from the `Date` header. Python `urllib` honors `HTTP_PROXY`/`HTTPS_PROXY` env vars (and system proxy registry settings on Windows, but does not execute PAC scripts).

## Development

```bash
python test_env_check.py                       # 35 unit, i18n and regression tests (stdlib only)
python env_check.py --no-network --lang en     # run an English report locally
python scripts/build_offline_zip.py --help     # Build portable-Python offline zip (Windows)
python scripts/build_exe_zip.py --help         # Build PyInstaller exe zip (Windows, requires pip install pyinstaller)
```

GitHub Actions runs tests on Windows, Ubuntu and macOS, checks Python 3.8 syntax compatibility, and on every `v*` tag builds both Windows Release packages with signature/hash verification and offline smoke tests before publishing them.

## AI-assisted development

This project was built in a **human-in-the-loop** workflow: a human maintainer set the requirements, verified edge cases on real machines, and ran acceptance testing, with code assistance from two large language models:

- **DeepSeek V4.1 Flash** (DeepSeek): initial 1.0.0 engine features, Windows portable-Python bootstrap and PowerShell fallback design, initial tests and Chinese docs.
- **Kimi K3.2-Flash** (Moonshot AI): 1.0.1 audit and bug fixes (non-ASCII launcher encoding, non-relocatable `pip.exe`, Windows 11 detection, `python -m pip` cross-checks), 1.1.0 double-click UX and PyInstaller packaging support, 1.2.0 full Chinese/English bilingual reports (`--lang`), CI/Release automation and open-source repository preparation.

See [CHANGELOG.md](CHANGELOG.md) for the full version history.

## License

MIT — see [LICENSE](LICENSE). The repository is archived and no longer maintained; fork freely.
