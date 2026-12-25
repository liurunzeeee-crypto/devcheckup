#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""build_exe_zip.py - 用 PyInstaller 构建 devcheckup.exe（--onedir 免 Python 版）压缩包。

适合场景：目标 Windows x64 机器完全没有 Python、连脚本都不想带，只要双击一个 exe
自动体检并在浏览器里弹出 HTML 报告。

与 build_offline_zip.py（自带官方签名便携 Python 的 zip）的区别：
  - 本产物使用 PyInstaller 6.x 打包，内嵌打包时所用 Python 的解释器；
  - 无代码签名证书时单 exe 更容易触发 SmartScreen / 杀软提示，离线受限机房建议优先用便携离线包；
  - PyInstaller 不支持跨系统交叉编译，必须在 Windows 上构建 Windows exe。
"""

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

# Ensure Chinese log messages never crash on non-UTF-8 CI consoles (e.g. cp1252).
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")


HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parent


def tool_version() -> str:
    import re
    src = (REPO_ROOT / "env_check.py").read_text(encoding="utf-8")
    m = re.search(r'^TOOL_VERSION\s*=\s*"([^"]+)"', src, re.M)
    if not m:
        raise RuntimeError("无法从 env_check.py 读取 TOOL_VERSION")
    return m.group(1)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="用 PyInstaller 构建 devcheckup.exe 压缩包")
    parser.add_argument("--output-dir", default=str(REPO_ROOT / "dist"), help="产物输出目录")
    args = parser.parse_args(argv)

    if os.name != "nt":
        print("PyInstaller 不能交叉编译 Windows exe，请在 Windows 上运行。", file=sys.stderr)
        return 1

    ver = tool_version()
    dist_dir = Path(args.output_dir).resolve()
    dist_dir.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="devcheckup-exe-build-") as tmp:
        work = Path(tmp)
        cmd = [
            sys.executable, "-m", "PyInstaller",
            "--clean", "--noconfirm",
            "--onedir", "--console",
            "--hidden-import", "sqlite3",
            "--name", "devcheckup",
            "--distpath", str(work / "dist"),
            "--workpath", str(work / "build"),
            "--specpath", str(work / "spec"),
            str(REPO_ROOT / "env_check.py"),
        ]
        print("运行：" + " ".join(cmd), flush=True)
        proc = subprocess.run(cmd, capture_output=True)
        if proc.returncode != 0:
            raise RuntimeError(
                "PyInstaller 打包失败（请确认已 pip install pyinstaller）：\n"
                + proc.stderr.decode("utf-8", "replace")[-2000:]
            )

        built_dir = work / "dist" / "devcheckup"
        exe = built_dir / "devcheckup.exe"
        if not exe.is_file():
            raise RuntimeError("未找到生成的 devcheckup.exe")

        # 冒烟 1：版本号必须与源码 TOOL_VERSION 一致
        v = subprocess.run([str(exe), "--version"], capture_output=True, timeout=60)
        v_out = v.stdout.decode("utf-8", "replace").strip()
        if v.returncode != 0 or ver not in v_out:
            raise RuntimeError(f"exe --version 异常：rc={v.returncode}, out={v_out!r}")

        # 冒烟 2：跑完整离线体检，确认 frozen 标记与报告生成正常
        smoke_out = work / "smoke-report"
        s = subprocess.run(
            [str(exe), "--no-network", "--format", "json", "--output-dir", str(smoke_out)],
            stdin=subprocess.DEVNULL, capture_output=True, timeout=120,
        )
        if s.returncode != 0:
            raise RuntimeError(f"exe 离线冒烟失败（rc={s.returncode}）：{s.stderr.decode('utf-8', 'replace')[-800:]}")
        report = json.loads((smoke_out / "env-report.json").read_text(encoding="utf-8"))
        assert report["meta"]["tool_version"] == ver and not report["meta"].get("fallback"), report["meta"]
        assert report["python_runtime"].get("frozen") is True, "应为 PyInstaller frozen 运行态"
        print(f"exe 冒烟通过：--version={v_out}，frozen=True，离线完整版报告已生成", flush=True)

        zip_name = f"devcheckup-{ver}-win64-exe.zip"
        zip_path = dist_dir / zip_name
        tmp_zip = dist_dir / (zip_name + ".part")
        with zipfile.ZipFile(tmp_zip, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
            files = sorted((p for p in built_dir.rglob("*") if p.is_file()), key=lambda p: str(p.relative_to(built_dir)))
            for p in files:
                rel = p.relative_to(built_dir).as_posix()
                zf.write(p, f"devcheckup/{rel}")
        tmp_zip.replace(zip_path)

    digest = hashlib.sha256(zip_path.read_bytes()).hexdigest().upper()
    (dist_dir / (zip_path.name + ".sha256")).write_text(f"{digest}  {zip_path.name}\n", encoding="ascii")
    print(f"\nexe 压缩包构建完成：{zip_path}")
    print(f"大小：{zip_path.stat().st_size} 字节")
    print(f"SHA-256：{digest}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
