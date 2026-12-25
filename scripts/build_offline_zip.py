#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""build_offline_zip.py - 构建带便携 Python 的 Windows x64 离线发行包（仅构建/CI 使用）。

两种模式：
  1. 在线模式（默认，适合 GitHub Actions）：
     下载官方 Python 3.12.10 embeddable ZIP，校验官方页面公布的 MD5 及 python.exe 的
     Authenticode 签名（必须为 Python Software Foundation）；再从 PyPI JSON 元数据获取
     pip wheel 的 URL 与 SHA-256 并校验后解压到 Lib/site-packages。
  2. 离线模式（--from-runtime <目录>）：
     直接复用已有的便携 Python 目录（例如本地已验证过的 .runtime/python），不访问网络。

安全与可迁移性约束：
  - 发行包中不保留 Scripts\\pip*.exe（其内嵌的绝对 shebang 在解压换目录后会失效）；
    pip 统一通过 python -m pip 调用。
  - 所有 wheel 解压均做 Zip Slip 目录穿越检查；运行期检查不使用空字节路径。
  - 打包前在暂存目录内完成两项冒烟测试：受限 PATH 下的 run-windows.cmd --no-network
    离线完整版，以及内置解释器 python -m pip --version。
"""

import argparse
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.request
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parent

# Ensure Chinese log messages never crash on non-UTF-8 CI consoles (e.g. cp1252).
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")


PYTHON_VERSION = "3.12.10"
PIP_VERSION = "26.3.1"

# 来自 https://www.python.org/downloads/release/python-31210/ 的 MD5 checksum 列。
EMBED_MD5 = {
    "amd64": "fe8ef205f2e9c3ba44d0cf9954e1abd3",
    "win32": "93beb9042be23d7b5cd528fa15e8fea7",
    "arm64": "60ce2b5cb5a4dfcd2873a323ffe541bc",
}

SOURCE_FILES = [
    "env_check.py",
    "run-windows.cmd",
    "run-unix.sh",
    "bootstrap-windows.ps1",
    "fallback-windows.ps1",
    "test_env_check.py",
    "env_check_config.example.json",
    "README.md",
    "LICENSE",
    ".gitattributes",
]


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest().upper()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest().upper()


def http_get(url: str, timeout: float = 25.0, retries: int = 2) -> bytes:
    last_exc = None
    for attempt in range(retries + 1):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "env-check-build-script"})
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return resp.read()
        except Exception as exc:  # noqa: BLE001 - retry then report original cause
            last_exc = exc
            print(f"  请求失败（第 {attempt + 1} 次）：{url} -> {exc}", flush=True)
    raise RuntimeError(f"下载失败：{url} ({last_exc})")


def download_verified(urls, dest: Path, expected_md5: str = None) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    last_err = None
    for url in urls:
        try:
            print(f"下载：{url}", flush=True)
            data = http_get(url, timeout=60.0, retries=1)
            if expected_md5 and hashlib.md5(data).hexdigest().lower() != expected_md5.lower():
                raise RuntimeError(f"MD5 校验不符：{hashlib.md5(data).hexdigest()}")
            tmp = dest.with_suffix(dest.suffix + ".part")
            tmp.write_bytes(data)
            tmp.replace(dest)
            return
        except Exception as exc:  # noqa: BLE001
            last_err = exc
            print(f"  该源失败：{exc}", flush=True)
    raise RuntimeError(f"所有下载源均失败：{last_err}")


def safe_extract_zip(zf: zipfile.ZipFile, target_dir: Path) -> None:
    root = target_dir.resolve()
    root_prefix = str(root) + os.sep
    for info in zf.infolist():
        name = info.filename.replace("\\", "/")
        if not name or name.startswith("/") or re.match(r"^[A-Za-z]:", name):
            raise RuntimeError(f"非法压缩包路径：{info.filename}")
        dest = (root / name).resolve()
        if dest != root and not str(dest).startswith(root_prefix):
            raise RuntimeError(f"检测到目录穿越（Zip Slip）：{info.filename}")
        zf.extract(info, root)


def verify_psf_signature(python_exe: Path) -> None:
    if os.name != "nt":
        raise RuntimeError("Authenticode 签名校验需要在 Windows 上运行")
    win_dir = os.environ.get("SystemRoot", r"C:\Windows")
    sys32_ps = Path(win_dir) / r"System32\WindowsPowerShell\v1.0\powershell.exe"
    ps = str(sys32_ps) if sys32_ps.is_file() else (shutil.which("powershell.exe") or shutil.which("powershell"))
    if not ps:
        raise RuntimeError("找不到 Windows PowerShell powershell.exe")
    safe_literal = str(python_exe.resolve()).replace("'", "''")
    script = (
        f"$s = Get-AuthenticodeSignature -LiteralPath '{safe_literal}'; "
        "if ($s.Status -eq 'Valid' -and $s.SignerCertificate.Subject -match 'Python Software Foundation') "
        "{ exit 0 } else { Write-Error (\"sig status: \" + $s.Status); exit 1 }"
    )
    # Avoid inheriting PowerShell 7 module paths from a parent pwsh (GitHub Actions default shell),
    # which breaks Microsoft.PowerShell.Security autoloading in Windows PowerShell 5.1.
    sub_env = dict(os.environ)
    ps5_modules = str(Path(win_dir) / r"System32\WindowsPowerShell\v1.0\Modules")
    pf_modules = os.environ.get("ProgramFiles", r"C:\Program Files")
    sub_env["PSModulePath"] = ps5_modules + ";" + os.path.join(pf_modules, "WindowsPowerShell", "Modules")
    proc = subprocess.run(
        [ps, "-NoProfile", "-NonInteractive", "-Command", script],
        capture_output=True, timeout=60, env=sub_env,
    )
    if proc.returncode != 0:
        import locale
        err = proc.stderr.decode(locale.getpreferredencoding(False) or "utf-8", "replace")
        raise RuntimeError(f"python.exe Authenticode 签名验证失败：{err}")


def clean_runtime_dir(py_dir: Path) -> None:
    for cache in list(py_dir.rglob("__pycache__")):
        shutil.rmtree(cache, ignore_errors=True)
    for pyc in list(py_dir.rglob("*.pyc")):
        pyc.unlink()
    scripts = py_dir / "Scripts"
    if scripts.is_dir():
        for p in scripts.glob("pip*.exe"):
            p.unlink()


def ensure_site_imported(py_dir: Path) -> None:
    pth_files = list(py_dir.glob("python*._pth"))
    if not pth_files:
        raise RuntimeError("便携 Python 目录中找不到 python*._pth")
    pth = pth_files[0]
    lines = [line.strip() for line in pth.read_text(encoding="utf-8").splitlines() if line.strip()]
    cleaned = []
    has_site = False
    for line in lines:
        if line.lower() in ("# import site", "#import site"):
            line = "import site"
        if line == "import site":
            if has_site:
                continue
            has_site = True
        cleaned.append(line)
    if not has_site:
        cleaned.append("import site")
    pth.write_bytes(("\r\n".join(cleaned) + "\r\n").encode("ascii"))


def build_runtime_online(arch: str, work_dir: Path, cache_dir: Path) -> Path:
    zip_name = f"python-{PYTHON_VERSION}-embed-{arch}.zip"
    cached_zip = cache_dir / zip_name
    expected_md5 = EMBED_MD5.get(arch)
    if not expected_md5:
        raise RuntimeError(f"未配置 {arch} 架构的官方校验和")
    urls = [
        f"https://www.python.org/ftp/python/{PYTHON_VERSION}/{zip_name}",
        f"https://registry.npmmirror.com/-/binary/python/{PYTHON_VERSION}/{zip_name}",
        f"https://mirrors.huaweicloud.com/python/{PYTHON_VERSION}/{zip_name}",
    ]
    if cached_zip.is_file() and hashlib.md5(cached_zip.read_bytes()).hexdigest().lower() == expected_md5.lower():
        print(f"复用本地缓存的 Python embed 包：{cached_zip}", flush=True)
    else:
        download_verified(urls, cached_zip, expected_md5=expected_md5)

    py_dir = work_dir / "python"
    py_dir.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(cached_zip) as zf:
        safe_extract_zip(zf, py_dir)
    ensure_site_imported(py_dir)
    verify_psf_signature(py_dir / "python.exe")

    # pip wheel：从 PyPI JSON 读取官方 sha256，校验后仅解压到 site-packages。
    meta_url = f"https://pypi.org/pypi/pip/{PIP_VERSION}/json"
    meta = json.loads(http_get(meta_url, timeout=20.0).decode("utf-8"))
    wheel_info = next(
        (u for u in meta.get("urls", []) if u.get("filename", "").endswith("-py3-none-any.whl")),
        None,
    )
    if not wheel_info:
        raise RuntimeError("PyPI 元数据中未找到 pip 的 py3-none-any wheel")
    wheel_bytes = http_get(wheel_info["url"], timeout=60.0)
    actual_sha = sha256_bytes(wheel_bytes)
    expected_sha = str(wheel_info["digests"]["sha256"]).upper()
    if actual_sha != expected_sha:
        raise RuntimeError(f"pip wheel SHA-256 校验失败：期望 {expected_sha}，实际 {actual_sha}")
    site_packages = py_dir / "Lib" / "site-packages"
    site_packages.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(io.BytesIO(wheel_bytes)) as zf:
        safe_extract_zip(zf, site_packages)
    clean_runtime_dir(py_dir)
    return py_dir


def build_runtime_offline(from_runtime: Path, work_dir: Path) -> Path:
    py_dir = work_dir / "python"
    shutil.copytree(from_runtime, py_dir, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    clean_runtime_dir(py_dir)
    ensure_site_imported(py_dir)
    verify_psf_signature(py_dir / "python.exe")
    return py_dir


def tool_version() -> str:
    src = (REPO_ROOT / "env_check.py").read_text(encoding="utf-8")
    m = re.search(r'^TOOL_VERSION\s*=\s*"([^"]+)"', src, re.M)
    if not m:
        raise RuntimeError("无法从 env_check.py 读取 TOOL_VERSION")
    return m.group(1)


def smoke_test_staging(stage_dir: Path, out_root: Path) -> None:
    py_exe = stage_dir / ".runtime" / "python" / "python.exe"
    mp = subprocess.run([str(py_exe), "-m", "pip", "--version"], capture_output=True, timeout=60)
    if mp.returncode != 0:
        raise RuntimeError(f"冒烟失败：内置 python -m pip 不可用：{mp.stderr.decode('utf-8', 'replace')}")
    print(f"内置 pip 检查通过：{mp.stdout.decode('utf-8', 'replace').strip()}", flush=True)

    win = os.environ.get("SystemRoot", r"C:\Windows")
    restricted_env = {
        "SystemRoot": win,
        "ComSpec": f"{win}\\System32\\cmd.exe",
        "PATH": f"{win}\\System32;{win};{win}\\System32\\WindowsPowerShell\\v1.0",
        "USERPROFILE": str(out_root / "fakehome"),
        "LOCALAPPDATA": str(out_root / "fakehome" / "AppData" / "Local"),
        "PROGRAMFILES": r"C:\Program Files",
        "ENV_CHECK_NO_PAUSE": "1",
    }
    (out_root / "fakehome" / "AppData" / "Local").mkdir(parents=True, exist_ok=True)
    smoke_out = out_root / "smoke-report"
    proc = subprocess.run(
        [str(stage_dir / "run-windows.cmd"), "--no-network", "--output-dir", str(smoke_out)],
        cwd=str(out_root), env=restricted_env, capture_output=True, timeout=120,
    )
    if proc.returncode != 0:
        raise RuntimeError(
            f"受限 PATH 离线冒烟失败（rc={proc.returncode}）：\n"
            + (proc.stdout + proc.stderr).decode("utf-8", "replace")[-1000:]
        )
    report = json.loads((smoke_out / "env-report.json").read_text(encoding="utf-8"))
    tools = {t["id"]: t for t in report["tools"]}
    assert report["meta"]["tool_version"] == tool_version(), report["meta"]
    assert not report["meta"].get("fallback"), "受限 PATH 离线运行不应退回 fallback"
    assert tools["python"]["present"] and tools["python"]["pip_module"]["available"], tools["python"]
    assert tools["pip"]["present"] and tools["pip"]["version"] == PIP_VERSION, tools["pip"]
    print("受限 PATH 离线冒烟通过（完整版报告，pip 26.3.1 已识别）", flush=True)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="构建 env-check Windows x64 离线发行包")
    parser.add_argument("--arch", default="amd64", choices=sorted(EMBED_MD5.keys()), help="便携 Python 架构")
    parser.add_argument("--from-runtime", metavar="DIR", help="离线模式：从已有便携 Python 目录构建，不下载")
    parser.add_argument("--output-dir", default=str(REPO_ROOT / "dist"), help="发行产物输出目录")
    args = parser.parse_args(argv)

    if os.name != "nt":
        print("离线 Windows 发行包请在 Windows（或 windows-latest CI）上构建。", file=sys.stderr)
        return 1

    ver = tool_version()
    dist_dir = Path(args.output_dir).resolve()
    dist_dir.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="envcheck-build-") as tmp:
        work = Path(tmp)
        if args.from_runtime:
            py_dir = build_runtime_offline(Path(args.from_runtime).resolve(), work / "rt")
        else:
            cache_dir = REPO_ROOT / ".build-cache"
            py_dir = build_runtime_online(args.arch, work / "rt", cache_dir)
        clean_runtime_dir(py_dir)

        stage_root = work / "stage"
        stage_pkg = stage_root / "devcheckup"
        stage_pkg.mkdir(parents=True)
        for name in SOURCE_FILES:
            src = REPO_ROOT / name
            if not src.is_file():
                raise RuntimeError(f"仓库缺少打包所需文件：{name}")
            shutil.copy2(src, stage_pkg / name)
        shutil.copytree(py_dir, stage_pkg / ".runtime" / "python")

        smoke_test_staging(stage_pkg, work / "smoke")
        clean_runtime_dir(stage_pkg / ".runtime" / "python")

        label_arch = "win64" if args.arch == "amd64" else f"win-{args.arch}"
        zip_name = f"devcheckup-{ver}-{label_arch}-offline.zip"
        zip_path = dist_dir / zip_name
        tmp_zip = dist_dir / (zip_name + ".part")
        with zipfile.ZipFile(tmp_zip, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
            for p in sorted((p for p in stage_pkg.rglob("*") if p.is_file()), key=lambda p: str(p.relative_to(stage_pkg))):
                rel = p.relative_to(stage_pkg).as_posix()
                if "__pycache__" in rel or rel.endswith(".pyc"):
                    continue
                zf.write(p, f"devcheckup/{rel}")
        tmp_zip.replace(zip_path)

    digest = sha256_file(zip_path)
    sha_file = dist_dir / (zip_path.name + ".sha256")
    sha_file.write_text(f"{digest}  {zip_path.name}\n", encoding="ascii")
    print(f"\n构建完成：{zip_path}")
    print(f"大小：{zip_path.stat().st_size} 字节")
    print(f"SHA-256：{digest}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
