#!/usr/bin/env sh
# 跨平台启动器：优先使用 PATH 中的 Python 3.8+，否则尝试常见位置。
# 用法：sh run-unix.sh [env_check.py 的参数...]

set -u
PYTHONUTF8=1
export PYTHONUTF8

SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
CHECK='import sys; raise SystemExit(0 if sys.version_info >= (3, 8) else 1)'
PY=""

for candidate in python3 python; do
  if command -v "$candidate" >/dev/null 2>&1; then
    if "$candidate" -c "$CHECK" >/dev/null 2>&1; then
      PY=$(command -v "$candidate")
      break
    fi
  fi
done

if [ -z "$PY" ]; then
  for candidate in \
    /usr/local/bin/python3 \
    /opt/homebrew/bin/python3 \
    /opt/local/bin/python3 \
    "${HOME:-/nonexistent}/.local/bin/python3" \
    "${HOME:-/nonexistent}/.pyenv/shims/python3" \
    "${HOME:-/nonexistent}/miniconda3/bin/python" \
    "${HOME:-/nonexistent}/anaconda3/bin/python" \
    "${HOME:-/nonexistent}/miniforge3/bin/python"
  do
    if [ -x "$candidate" ] && "$candidate" -c "$CHECK" >/dev/null 2>&1; then
      PY=$candidate
      break
    fi
  done
fi

if [ -z "$PY" ]; then
  echo
  echo "[未找到可用的 Python 3.8 或更高版本]"
  echo "完整报告需要 Python 3.8+。先做一次不依赖 Python 的快速检查："
  echo
  for tool in git node npm pnpm yarn bun uv pip code cursor docker podman ollama claude codex gemini dsh; do
    if command -v "$tool" >/dev/null 2>&1; then
      echo "  [已找到] $tool"
    fi
  done
  echo
  echo "安装 Python 3.10+ 后重新运行本脚本："
  echo "  Debian / Ubuntu: sudo apt update && sudo apt install -y python3 python3-venv"
  echo "  Fedora:          sudo dnf install -y python3"
  echo "  macOS (Homebrew): brew install python"
  echo "  通用下载：       https://www.python.org/downloads/"
  exit 3
fi

exec "$PY" "$SCRIPT_DIR/env_check.py" "$@"
