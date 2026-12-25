# env-check: Offline-Ready Developer Environment Checkup

[中文说明](README.md) | **English**

A **read-only, zero-third-party-dependency** Python tool that answers three questions:

1. What does this machine have? (OS, CPU/RAM/disks, runtimes, dev tools, editors, browsers, AI CLIs, network reachability)
2. What is missing for **Web development**, **Python development**, or **AI-assisted coding**?
3. How do two machines differ, and how can I hand a clean report to an AI assistant?

It produces **three matching formats** from one dataset: **HTML** (self-contained, opens offline in a browser), **Markdown** (paste into chat or notes), and **JSON** (for AI agents, scripts, and CI).

## Why env-check?

- **Runs without system Python on Windows**: download the `*-win64-offline.zip` from **Releases** — it bundles an official signed Windows x64 Python 3.12.10 embeddable runtime with pip (`python -m pip`). No admin rights and no internet needed (`--no-network`).
- **PowerShell fallback**: if the runtime is removed and Python is unavailable, a built-in Windows PowerShell script still emits a quick offline summary (`meta.fallback: true`).
- **Privacy by default**: hostnames and usernames are hidden unless `--show-identity` is passed; API keys are only checked by **environment variable name** (values are never read or written); proxy passwords, URL credentials and query strings are stripped.
- **Strictly read-only engine**: `env_check.py` never installs packages, changes PATH, edits the registry or changes proxy settings. (Only the optional `bootstrap-windows.ps1` can download a portable Python into the tool's own `.runtime` folder.)

## Quick Start

### Option A — Offline bundle for restricted Windows machines (recommended)

1. Download `env-check-<version>-win64-offline.zip` (and its `.sha256` file) from GitHub **Releases**, and extract the **entire** archive (keep `.runtime\python` next to `run-windows.cmd`).
2. Run `run-windows.cmd` (double-click) or:

```bat
run-windows.cmd --no-network
```

Reports are written to `./env-check-report/` (`env-report.html`, `env-report.md`, `env-report.json`).

### Option B — Run from source (Windows / macOS / Linux)

Requires **Python 3.8+** on PATH:

```bash
python env_check.py --no-network
# or via the launchers:
# Windows: run-windows.cmd --no-network
# Linux/macOS: sh run-unix.sh --no-network
```

Useful flags: `--profiles web,python,ai`, `--output-dir DIR`, `--label TEXT`, `--fail-on-unready` (exit code 2 if any selected profile is not fully ready), `--verbose`.

## Customization

Copy `env_check_config.example.json` to `env_check_config.json` (git-ignored) to add extra tools, custom profiles (e.g. Flutter/mobile), network targets (including internal mirrors), and minimum version overrides. Unknown config keys are rejected to catch typos early. See the configuration section in [README.md](README.md).

## Development

```bash
python test_env_check.py                 # 29 unit + regression tests, stdlib only
python scripts/build_offline_zip.py --help  # Offline bundle builder (Windows; used by CI)
```

GitHub Actions runs tests on Windows, Ubuntu and macOS, checks Python 3.8 syntax compatibility, and builds + verifies the offline Windows zip on every `v*` tag (verifying the official Python Authenticode signature and pip wheel SHA-256 before packaging).

## License

MIT — see [LICENSE](LICENSE).
