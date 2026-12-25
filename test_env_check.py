#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""env_check.py 的离线单元测试与端到端报告测试。"""

import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock


HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import env_check  # noqa: E402


def make_tool(tool_id, name, category, present=True, version=None, min_version=None, version_ok=None):
    return {
        "id": tool_id,
        "name": name,
        "category": category,
        "present": present,
        "path": "~/bin/" + tool_id if present else None,
        "version": version,
        "min_version": min_version,
        "version_ok": version_ok,
        "note": "",
    }


def make_env_info(keys=()):
    return {
        "ai_keys": {
            "configured": [{"vendor": "test", "name": name} for name in keys],
            "checked_count": 19,
            "note": "",
        }
    }


def empty_ollama():
    return {
        "installed": False,
        "service_status": "unavailable",
        "models": [],
        "model_count": 0,
        "endpoint": "http://127.0.0.1:11434",
        "note": "",
    }


class HelperTests(unittest.TestCase):
    def test_extract_version(self):
        cases = {
            "v20.11.1": "20.11.1",
            "Python 3.12.14": "3.12.14",
            "openjdk version \"21.0.5\" 2024-10-15": "21.0.5",
            "git version 2.47.1.windows.1": "2.47.1",
            "go version go1.23.4 windows/amd64": "1.23.4",
            "5.1.19041.3803": "5.1.19041.3803",
        }
        for raw, expected in cases.items():
            with self.subTest(raw=raw):
                self.assertEqual(env_check.extract_version(raw), expected)

    def test_compare_versions(self):
        self.assertTrue(env_check.version_lt("18.19.0", "20.0"))
        self.assertFalse(env_check.version_lt("20.0.0", "20.0"))
        self.assertFalse(env_check.version_lt("22.1.0", "20.0"))
        self.assertFalse(env_check.version_lt("unknown", "20.0"))

    def test_sanitize_url_removes_credentials_and_query(self):
        url = "https://alice:supersecret@proxy.example:8443/some/path?token=leak#fragment"
        self.assertEqual(env_check.sanitize_url(url), "https://proxy.example:8443")
        self.assertEqual(
            env_check.sanitize_url(url, keep_path=True),
            "https://proxy.example:8443/some/path",
        )
        self.assertEqual(
            env_check.sanitize_url("alice:secret@proxy.example:8080"),
            "http://proxy.example:8080",
        )
        self.assertEqual(env_check.sanitize_url("not a url at all"), "（值已隐藏）")
        self.assertNotIn("supersecret", env_check.sanitize_url(url))
        self.assertNotIn("alice", env_check.sanitize_url(url))

    def test_sanitize_url_does_not_echo_bare_secrets(self):
        self.assertEqual(env_check.sanitize_url("sk-ant-SECRET123456"), "（值已隐藏）")
        self.assertEqual(env_check.sanitize_url("eyJhbGciOi.payload-part.signature"), "（值已隐藏）")
        self.assertEqual(env_check.sanitize_url("proxy.corp:8080"), "http://proxy.corp:8080")
        self.assertEqual(env_check.sanitize_url("[::1]:8080"), "http://[::1]:8080")

    def test_shorten_home_path(self):
        home = os.path.expanduser("~")
        self.assertEqual(env_check.shorten_path(os.path.join(home, "bin", "tool")), os.path.join("~", "bin", "tool"))
        self.assertNotIn(os.path.basename(home), env_check.shorten_path(os.path.join(home, "a", "b")) or "")
        if env_check.IS_WINDOWS:
            self.assertEqual(env_check.shorten_path(r"C:\Users\alice\bin\tool"), r"C:\Users\~\bin\tool")
        else:
            self.assertEqual(env_check.shorten_path("/home/alice/bin/tool"), "~/bin/tool")
            self.assertEqual(env_check.shorten_path("/Users/alice/bin/tool"), "~/bin/tool")

    def test_short_error_hides_newlines(self):
        self.assertEqual(env_check.short_error(ValueError("a\nb")), "ValueError: a b")


class RequirementTests(unittest.TestCase):
    def setUp(self):
        self.specs = env_check.build_tool_specs()
        self.profiles = env_check.build_profiles(self.specs)
        self.specs_by_id = {spec.id: spec for spec in self.specs}

    def entry(self, tool_id):
        spec = self.specs_by_id[tool_id]
        return make_tool(tool_id, spec.name, spec.category)

    def req(self, profile_id, label_prefix):
        profile = self.profiles[profile_id]
        return next(req for req in profile["requirements"] if req["label"].startswith(label_prefix))

    def evaluate(self, req, entries, apps=None, keys=(), ollama=None):
        tools_by_id = {entry["id"]: entry for entry in entries}
        all_entries = list(entries)
        return env_check.evaluate_requirement(
            req, tools_by_id, self.specs_by_id, apps or [], make_env_info(keys),
            ollama or empty_ollama(), all_entries,
        )

    def test_missing_current_and_outdated(self):
        req = self.req("web", "Node.js")
        self.assertEqual(self.evaluate(req, [])["status"], "missing")

        current = self.entry("node")
        current.update({"version": "22.11.0", "min_version": "20.0", "version_ok": True})
        result = self.evaluate(req, [current])
        self.assertEqual(result["status"], "ok")
        self.assertIn("22.11.0", result["detail"])

        old = self.entry("node")
        old.update({"version": "18.19.0", "min_version": "20.0", "version_ok": False})
        result = self.evaluate(req, [old])
        self.assertEqual(result["status"], "warn")
        self.assertIn("低于建议最低版本 20.0", result["detail"])
        self.assertTrue(result["hint"])

    def test_alternative_tool_satisfies_requirement(self):
        req = self.req("web", "JavaScript 包管理器")
        npm = self.entry("npm")
        npm.update({"version": "10.9.0", "version_ok": True})
        pnpm = self.entry("pnpm")
        pnpm.update({"version": "9.15.0", "version_ok": True})
        result = self.evaluate(req, [npm, pnpm])
        self.assertEqual(result["status"], "ok")
        self.assertIn("npm", result["detail"])
        self.assertIn("pnpm", result["detail"])

    def test_app_fallback_when_tool_missing(self):
        req = self.req("web", "现代浏览器")
        apps = [{"name": "Microsoft Edge", "version": "130.0", "categories": ["browser"]}]
        result = self.evaluate(req, [], apps=apps)
        self.assertEqual(result["status"], "ok")
        self.assertIn("Microsoft Edge", result["detail"])

    def test_editor_app_overrides_outdated_cli(self):
        req = self.req("web", "代码编辑器")
        old_code = self.entry("code")
        old_code.update({"version": "1.60.0", "min_version": "1.80", "version_ok": False})
        apps = [{"name": "Cursor", "version": "0.42.0", "categories": ["editor", "ai"]}]
        result = self.evaluate(req, [old_code], apps=apps)
        self.assertEqual(result["status"], "ok")
        self.assertIn("Cursor", result["detail"])

    def test_ai_access_via_key_client_and_local_model(self):
        req = self.req("ai", "模型访问方式")
        claude = self.entry("claude")
        claude.update({"version": "1.0.0", "version_ok": None})
        self.assertEqual(self.evaluate(req, [] )["status"], "missing")
        self.assertEqual(self.evaluate(req, [], keys=["OPENAI_API_KEY"])["status"], "ok")
        no_key_result = self.evaluate(req, [claude])
        self.assertEqual(no_key_result["status"], "warn")
        self.assertIn("登录", no_key_result["detail"])
        local = empty_ollama()
        local.update({"service_status": "ok", "model_count": 1, "models": ["llama3.2:latest"]})
        ok_result = self.evaluate(req, [self.entry("ollama")], ollama=local)
        self.assertEqual(ok_result["status"], "ok")
        self.assertIn("1 个模型", ok_result["detail"])

    def test_empty_local_ollama_does_not_count_as_ready(self):
        req = self.req("ai", "模型访问方式")
        local = empty_ollama()
        local.update({"service_status": "ok", "model_count": 0})
        result = self.evaluate(req, [self.entry("ollama")], ollama=local)
        self.assertEqual(result["status"], "warn")

    def test_auto_ai_category_picks_up_extra_tools(self):
        req = self.req("ai", "AI 助手客户端")
        custom = make_tool("my_ai", "My AI", "ai", version="1.0.0", version_ok=True)
        result = env_check.evaluate_requirement(
            req, {"my_ai": custom}, {}, [], make_env_info(), empty_ollama(), [custom]
        )
        self.assertEqual(result["status"], "ok")
        self.assertIn("My AI", result["detail"])

    def test_profile_status_ignores_optional_gap(self):
        profiles = {
            "x": {
                "title": "X",
                "summary": "",
                "requirements": [
                    {"label": "required", "any_tools": ["node"], "required": True},
                    {"label": "optional", "any_tools": ["yarn"], "required": False},
                ],
            }
        }
        node = self.entry("node")
        yarn = self.entry("yarn")
        yarn["present"] = False
        yarn["path"] = None
        node.update({"version": "22.0.0", "min_version": "20.0", "version_ok": True})
        result = env_check.evaluate_profiles(
            ["x"], profiles, [node, yarn], self.specs_by_id, [], make_env_info(), empty_ollama()
        )[0]
        self.assertEqual(result["status"], "ready")
        self.assertEqual(result["required_passed"], 1)
        self.assertEqual(result["required_total"], 1)

        node.update({"version": "18.0.0", "version_ok": False})
        result = env_check.evaluate_profiles(
            ["x"], profiles, [node, yarn], self.specs_by_id, [], make_env_info(), empty_ollama()
        )[0]
        self.assertEqual(result["status"], "attention")
        self.assertEqual(result["required_warn"], 1)

        node.update({"present": False, "path": None, "version": None})
        result = env_check.evaluate_profiles(
            ["x"], profiles, [node, yarn], self.specs_by_id, [], make_env_info(), empty_ollama()
        )[0]
        self.assertEqual(result["status"], "not_ready")
        self.assertEqual(result["required_missing"], 1)


class ConfigTests(unittest.TestCase):
    def setUp(self):
        self.specs = env_check.build_tool_specs()
        self.profiles = env_check.build_profiles(self.specs)
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.temp_path = Path(self.temp.name)

    def apply(self, config, extra_args=()):
        cfg_path = self.temp_path / "config.json"
        cfg_path.write_text(json.dumps(config, ensure_ascii=False), encoding="utf-8")
        args = env_check.build_parser().parse_args(["--config", str(cfg_path)] + list(extra_args))
        return env_check.apply_config(args, list(self.specs), self.profiles)

    def test_extra_tool_profile_and_version_override(self):
        config = {
            "network": False,
            "formats": ["json"],
            "profiles": ["custom"],
            "minimum_versions": {"node": "99.0"},
            "extra_tools": [{
                "id": "my_cli",
                "name": "My CLI",
                "category": "other",
                "commands": ["command_that_does_not_exist_env_check"],
                "version_args": ["--version"],
                "hint": "install my cli",
            }],
            "extra_requirements": {
                "custom": [{
                    "label": "我的工具",
                    "any_tools": ["my_cli"],
                    "required": True,
                    "hint": "install my cli",
                }]
            },
        }
        settings, specs, profiles = self.apply(config)
        self.assertEqual(settings["selected_profiles"], ["custom"])
        self.assertFalse(settings["network"])
        self.assertEqual(settings["formats"], ["json"])
        self.assertIn("custom", profiles)
        self.assertEqual(profiles["custom"]["requirements"][0]["label"], "我的工具")
        self.assertIn("my_cli", {spec.id for spec in specs})
        node_spec = next(spec for spec in specs if spec.id == "node")
        self.assertEqual(node_spec.min_version, "99.0")

    def test_cli_overrides_config(self):
        settings, _specs, _profiles = self.apply(
            {"profiles": ["web"], "formats": ["json"], "network": False},
            ["--profiles", "python,ai", "--format", "md", "--no-network"],
        )
        self.assertEqual(settings["selected_profiles"], ["python", "ai"])
        self.assertEqual(settings["formats"], ["md"])
        self.assertFalse(settings["network"])

    def test_unknown_config_field_is_rejected(self):
        with self.assertRaises(env_check.ConfigError):
            self.apply({"unknown_field": True})

    def test_unknown_profile_is_rejected(self):
        with self.assertRaises(env_check.ConfigError):
            self.apply({"profiles": ["web", "does_not_exist"]})
        with self.assertRaises(env_check.ConfigError):
            self.apply({"profiles": ["all", "does_not_exist"]})

    def test_unknown_tool_reference_is_rejected(self):
        config = {
            "extra_requirements": {
                "custom": [{"label": "x", "any_tools": ["missing_tool_id"]}]
            }
        }
        with self.assertRaises(env_check.ConfigError):
            self.apply(config)

    def test_shipped_example_config_is_valid(self):
        example = HERE / "env_check_config.example.json"
        args = env_check.build_parser().parse_args([
            "--config", str(example), "--profiles", "mobile", "--no-network",
        ])
        settings, specs, profiles = env_check.apply_config(
            args, list(self.specs), self.profiles
        )
        self.assertEqual(settings["selected_profiles"], ["mobile"])
        self.assertEqual(profiles["mobile"]["requirements"][0]["label"], "Flutter SDK")
        self.assertIn("flutter", {spec.id for spec in specs})


class EndToEndTests(unittest.TestCase):
    def test_run_process_timeout_kills_process_tree(self):
        import time
        if env_check.IS_WINDOWS:
            # cmd.exe 等 ping 子进程继承 stdout 管道；只杀 cmd 不会结束管道。
            argv = ["cmd.exe", "/d", "/c", "ping", "-n", "9", "127.0.0.1"]
        else:
            argv = ["sh", "-c", "sleep 8"]
        started = time.monotonic()
        code, _out, err = env_check.run_process(argv, timeout=0.4)
        elapsed = time.monotonic() - started
        self.assertIsNone(code)
        self.assertEqual(err.strip(), "TIMEOUT")
        self.assertLess(elapsed, 4.0)

    def test_probe_falls_back_from_head_405_to_small_get(self):
        calls = []

        def fake_status(url, method, timeout, extra_headers=None):
            calls.append(method)
            if method == "HEAD":
                return 405, {}, None
            return 200, {}, None

        with mock.patch.object(env_check, "_http_status", side_effect=fake_status):
            entry, _skew = env_check._probe_network_target(
                {"label": "test", "url": "https://example.invalid/"}, 0.5
            )
        self.assertEqual(calls, ["HEAD", "GET"])
        self.assertEqual(entry["status"], "ok")
        self.assertEqual(entry["http_status"], 200)

    def test_main_writes_reports_without_leaking_secrets(self):
        secret_key = "sk-env-check-test-SECRET-0123456789"
        proxy = "http://alice:proxy-PASSWORD-987654@proxy.invalid:8080"
        label = 'unit-test <b>&"x"'
        with tempfile.TemporaryDirectory() as directory:
            stdout = io.StringIO()
            stderr = io.StringIO()
            with mock.patch.dict(os.environ, {"OPENAI_API_KEY": secret_key, "HTTPS_PROXY": proxy}, clear=False):
                with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
                    code = env_check.main([
                        "--no-network", "--output-dir", directory, "--label", label,
                        "--format", "json,md,html",
                    ])
            self.assertEqual(code, 0, stderr.getvalue())
            output = Path(directory)
            json_path = output / "env-report.json"
            md_path = output / "env-report.md"
            html_path = output / "env-report.html"
            self.assertTrue(json_path.is_file())
            self.assertTrue(md_path.is_file())
            self.assertTrue(html_path.is_file())
            data = json.loads(json_path.read_text(encoding="utf-8"))
            self.assertEqual(data["schema_version"], env_check.SCHEMA_VERSION)
            self.assertEqual(data["meta"]["label"], label)
            self.assertTrue(data["meta"]["identity_redacted"])
            self.assertTrue(data["meta"]["read_only"])
            self.assertIsNone(data["system"]["identity"]["hostname"])
            self.assertIsNone(data["system"]["identity"]["username"])
            self.assertFalse(data["network"]["enabled"])
            self.assertIn(
                "OPENAI_API_KEY",
                [item["name"] for item in data["env"]["ai_keys"]["configured"]],
            )
            proxy_entry = next(item for item in data["env"]["proxies"] if item["name"].upper() == "HTTPS_PROXY")
            self.assertEqual(proxy_entry["value"], "http://proxy.invalid:8080")
            self.assertEqual(len(data["profiles"]), 3)

            html_text = html_path.read_text(encoding="utf-8")
            md_text = md_path.read_text(encoding="utf-8")
            self.assertIn("&lt;b&gt;&amp;&quot;x&quot;", html_text)
            self.assertNotIn("<title>unit-test <b>", html_text)
            self.assertTrue(md_text.startswith("# 开发环境体检报告"))
            self.assertIn("unit-test <b>&\"x\"", md_text)
            for text in (json_path.read_text(encoding="utf-8"), html_text, md_text):
                self.assertNotIn(secret_key, text)
                self.assertNotIn("proxy-PASSWORD-987654", text)
                self.assertNotIn("alice:proxy-PASSWORD", text)
            self.assertIn("报告文件", stdout.getvalue())

    def test_single_json_format_and_strict_exit_code(self):
        with tempfile.TemporaryDirectory() as directory:
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                code = env_check.main([
                    "--no-network", "--output-dir", directory, "--format", "json",
                    "--fail-on-unready",
                ])
            files = sorted(p.name for p in Path(directory).iterdir())
            self.assertEqual(files, ["env-report.json"])
            # 在已就绪机器上退出码为 0；在未就绪机器上为 2，两者都属预期。
            self.assertIn(code, (0, 2))
            if code == 2:
                self.assertTrue(json.loads((Path(directory) / "env-report.json").read_text(encoding="utf-8"))["profiles"])

    def test_bad_config_returns_3(self):
        with tempfile.TemporaryDirectory() as directory:
            cfg = Path(directory) / "bad.json"
            cfg.write_text("{ not json", encoding="utf-8")
            with contextlib.redirect_stderr(io.StringIO()):
                code = env_check.main(["--config", str(cfg)])
            self.assertEqual(code, 3)


class RegressionV101Tests(unittest.TestCase):
    """针对 1.0.1 四项修复的回归测试。"""

    def test_windows_11_name_from_build_number(self):
        self.assertEqual(env_check._windows_os_name("Windows 10 Pro", "26300"), "Microsoft Windows 11 Pro")
        self.assertEqual(env_check._windows_os_name("Windows 10 Home China", 22000), "Microsoft Windows 11 Home China")
        self.assertEqual(env_check._windows_os_name("Windows 10 Pro", "19045"), "Microsoft Windows 10 Pro")
        self.assertEqual(env_check._windows_os_name(None, "26100", "10"), "Microsoft Windows 11")

    def test_python_packaging_cross_checks_python_module_pip(self):
        specs = env_check.build_tool_specs()
        profiles = env_check.build_profiles(specs)
        specs_by_id = {s.id: s for s in specs}
        req = next(
            r for r in profiles["python"]["requirements"]
            if r["label"] == "Python 包管理工具"
        )
        py_only = make_tool("python", "Python（python）", "python", version="3.14.6", min_version="3.10", version_ok=True)

        # 1) 没有 pip.exe，但 python -m pip 实测可用 -> 通过
        py_only["pip_module"] = {"available": True, "version": "26.3.1"}
        result = env_check.evaluate_requirement(req, {"python": py_only}, specs_by_id, [], make_env_info(), empty_ollama(), [py_only])
        self.assertEqual(result["status"], "ok")
        self.assertIn("python -m pip", result["detail"])

        # 2) python 在但 python -m pip 不可用，且没有任何包管理器 -> 缺失
        py_only["pip_module"] = {"available": False, "version": None}
        result = env_check.evaluate_requirement(req, {"python": py_only}, specs_by_id, [], make_env_info(), empty_ollama(), [py_only])
        self.assertEqual(result["status"], "missing")

        # 3) python -m pip 可用，独立 pip 绑定了不同的 Python -> 通过并给出归属提醒
        py_only["pip_module"] = {"available": True, "version": "26.1.2"}
        pip_cli = make_tool("pip", "pip", "python", version="26.1.2", min_version="23.0", version_ok=True)
        pip_cli["note"] = "绑定 Python 3.13"
        pip_cli["bound_python"] = "3.13"
        entries = [py_only, pip_cli]
        result = env_check.evaluate_requirement(req, {e["id"]: e for e in entries}, specs_by_id, [], make_env_info(), empty_ollama(), entries)
        self.assertEqual(result["status"], "ok")
        self.assertIn("独立 pip 绑定 Python 3.13", result["detail"])

        # 4) python -m pip 版本低于建议最低值且无替代 -> 需确认
        py_only["pip_module"] = {"available": True, "version": "20.0"}
        result = env_check.evaluate_requirement(req, {"python": py_only}, specs_by_id, [], make_env_info(), empty_ollama(), [py_only])
        self.assertEqual(result["status"], "warn")

    def test_pip_probe_falls_back_to_python_module_and_records_binding(self):
        pip_spec = next(s for s in env_check.build_tool_specs() if s.id == "pip")
        with mock.patch.object(env_check, "_resolve_tool_path", return_value=None), \
             mock.patch.object(env_check, "_which_all", return_value=[os.path.join("X:\\fake", "python.exe")]), \
             mock.patch.object(env_check, "_python_module_pip", return_value=(True, "26.3.1", "pip 26.3.1")):
            result = env_check.probe_tool(pip_spec)
        self.assertTrue(result["present"])
        self.assertEqual(result["version"], "26.3.1")
        self.assertIn("python -m pip", result["note"])

        py_spec = next(s for s in env_check.build_tool_specs() if s.id == "python")
        with mock.patch.object(env_check, "_resolve_tool_path", return_value="X:\\fake\\python.exe"), \
             mock.patch.object(env_check, "run_process", return_value=(0, "pip 26.1.2 from C:\\x (python 3.14)\n", "")), \
             mock.patch.object(env_check, "_python_module_pip", return_value=(True, "26.1.2", "pip 26.1.2")):
            result = env_check.probe_tool(py_spec)
        self.assertTrue(result["pip_module"]["available"])

    @unittest.skipUnless(env_check.IS_WINDOWS, "Windows 批处理启动器测试")
    def test_windows_launcher_with_non_ascii_path_and_path_dir(self):
        import shutil
        base_tmp = Path(tempfile.mkdtemp(prefix="envcheck-launcher-"))
        self.addCleanup(shutil.rmtree, base_tmp, True)
        # 工作目录和 PATH 目录都带中文，覆盖原 for /f UTF-8/GBK 乱码场景。
        work_dir = base_tmp / "中文用户目录" / "env-check"
        bin_dir = base_tmp / "中文命令目录"
        work_dir.mkdir(parents=True)
        bin_dir.mkdir(parents=True)
        here = Path(env_check.__file__).resolve().parent
        for name in ("run-windows.cmd", "bootstrap-windows.ps1", "fallback-windows.ps1"):
            shutil.copy2(here / name, work_dir / name)

        # 用 python.cmd 包装真实解释器放到中文目录，使 PATH 中的 python 带中文目录前缀。
        wrapper = f'@echo off\r\n"{sys.executable}" %*\r\n'.encode("gbk")
        (bin_dir / "python.cmd").write_bytes(wrapper)
        # 走 PATH 中位于中文目录的 python，直接运行中文目录下的 env_check.py。
        shutil.copy2(here / "env_check.py", work_dir / "env_check.py")

        win = os.environ.get("SystemRoot", r"C:\Windows")
        env = {
            "SystemRoot": win,
            "ComSpec": win + r"\System32\cmd.exe",
            "PATH": str(bin_dir) + ";" + win + r"\System32;" + win + r";" + win + r"\System32\WindowsPowerShell\v1.0",
            "USERPROFILE": str(base_tmp),
            "LOCALAPPDATA": str(base_tmp / "LocalAppData"),
            "PROGRAMFILES": r"C:\Program Files",
            "ENV_CHECK_NO_PAUSE": "1",
        }
        out_dir = work_dir / "out"
        proc = subprocess.run(
            [str(work_dir / "run-windows.cmd"), "--no-network", "--format", "json", "--output-dir", str(out_dir)],
            cwd=str(work_dir), env=env, capture_output=True, timeout=60,
        )
        self.assertEqual(proc.returncode, 0, (proc.stdout + proc.stderr).decode("gbk", "replace"))
        report = json.loads((out_dir / "env-report.json").read_text(encoding="utf-8"))
        self.assertEqual(report["meta"]["tool_version"], env_check.TOOL_VERSION)
        self.assertNotIn("fallback", report["meta"])


class DesktopUxV110Tests(unittest.TestCase):
    """针对 1.1.0 双击自动开报告、回车暂停与打包运行时说明的测试。"""

    def test_frozen_python_runtime_is_clearly_labeled(self):
        with mock.patch.object(sys, "frozen", True, create=True), \
             mock.patch.object(sys, "executable", r"C:\\tools\\env-check.exe"):
            r = env_check.collect_python_runtime()
        self.assertTrue(r["frozen"])
        self.assertIn("内嵌 Python 运行时", r["note"])
        self.assertIn("env-check.exe", r["executable"])
        # frozen 模式下不根据内嵌打包差异弹系统级 ssl 缺失告警
        notes = env_check.build_notes(
            {"disks": [], "memory": {}}, {"enabled": False, "targets": []},
            None, [], {"frozen": True, "modules": {"ssl": False}},
        )
        self.assertFalse(any("缺少 ssl" in n["text"] for n in notes))

        r_norm = env_check.collect_python_runtime()
        self.assertFalse(r_norm.get("frozen"))

    def _run_main_with_mocks(self, cli_args, stdin_tty=True, stdout_tty=True):
        with tempfile.TemporaryDirectory() as tmp:
            fake_html = str(Path(tmp) / "env-report.html")
            opened = []
            inputs = []
            stdout = io.StringIO()
            with contextlib.redirect_stdout(stdout), \
                 mock.patch.object(env_check, "run_audit", return_value={}), \
                 mock.patch.object(env_check, "write_reports", return_value={"html": fake_html}), \
                 mock.patch.object(env_check, "print_summary"), \
                 mock.patch.object(env_check.webbrowser, "open", side_effect=lambda u: opened.append(u) or True), \
                 mock.patch.object(env_check.sys.stdin, "isatty", return_value=stdin_tty), \
                 mock.patch.object(env_check.sys.stdout, "isatty", return_value=stdout_tty), \
                 mock.patch("builtins.input", side_effect=lambda prompt="": inputs.append(prompt) or ""):
                code = env_check.main(cli_args)
            return code, opened, inputs, stdout.getvalue()

    def test_double_click_opens_browser_and_pauses_only_in_tty(self):
        # 1) 无参双击 + 交互终端：打开浏览器 + 等待回车
        code, opened, inputs, out = self._run_main_with_mocks([])
        self.assertEqual(code, 0)
        self.assertEqual(len(opened), 1)
        self.assertTrue(opened[0].startswith("file:///") and opened[0].endswith("env-report.html"))
        self.assertEqual(len(inputs), 1)

        # 2) 无参但在非交互管道中（自动化/重定向）：打开报告但不阻塞等回车
        code, opened, inputs, _ = self._run_main_with_mocks([], stdin_tty=False, stdout_tty=False)
        self.assertEqual(code, 0)
        self.assertEqual(len(opened), 1)
        self.assertEqual(inputs, [])

        # 3) 带普通命令行参数：不自动开浏览器、不暂停
        code, opened, inputs, _ = self._run_main_with_mocks(["--no-network"])
        self.assertEqual(code, 0)
        self.assertEqual(opened, [])
        self.assertEqual(inputs, [])

        # 4) 显式 --open-report：带参也打开报告，且不暂停
        code, opened, inputs, _ = self._run_main_with_mocks(["--no-network", "--open-report"])
        self.assertEqual(len(opened), 1)
        self.assertEqual(inputs, [])

        # 5) 显式 --no-pause（如 run-windows.cmd 自带 pause）：不重复暂停也不自动开
        code, opened, inputs, _ = self._run_main_with_mocks(["--no-pause"])
        self.assertEqual(opened, [])
        self.assertEqual(inputs, [])

    def test_fail_on_unready_still_returns_2_after_desktop_ux(self):
        with tempfile.TemporaryDirectory() as tmp:
            fake_html = str(Path(tmp) / "env-report.html")
            fake_report = {"profiles": [{"status": "attention"}]}
            with mock.patch.object(env_check, "run_audit", return_value=fake_report), \
                 mock.patch.object(env_check, "write_reports", return_value={"html": fake_html}), \
                 mock.patch.object(env_check, "print_summary"), \
                 mock.patch.object(env_check.webbrowser, "open", return_value=True), \
                 contextlib.redirect_stdout(io.StringIO()):
                code = env_check.main(["--fail-on-unready", "--open-report"])
        self.assertEqual(code, 2)


class I18nV120Tests(unittest.TestCase):
    """针对 1.2.0 中英文双语报告（--lang zh|en）的测试。"""

    def test_cli_lang_en_outputs_and_restores_global_lang(self):
        prev_lang = env_check._ACTIVE_LANG
        env_check._MISSING_TR.clear()
        with tempfile.TemporaryDirectory() as tmp:
            stdout = io.StringIO()
            with contextlib.redirect_stdout(stdout):
                code = env_check.main([
                    "--no-network", "--lang", "en", "--output-dir", tmp, "--format", "json,md,html",
                ])
            self.assertEqual(code, 0)
            texts = {
                fn: (Path(tmp) / fn).read_text(encoding="utf-8")
                for fn in ("env-report.json", "env-report.md", "env-report.html")
            }
            texts["stdout"] = stdout.getvalue()

        data = json.loads(texts["env-report.json"])
        self.assertEqual(data["meta"]["lang"], "en")
        self.assertEqual(data["meta"]["tool_version"], env_check.TOOL_VERSION)
        self.assertEqual(env_check._MISSING_TR, set())
        self.assertEqual(env_check._ACTIVE_LANG, prev_lang, "语言状态在 main 返回后必须恢复，不能污染后续测试")
        for name, content in texts.items():
            for phrase in ("开发环境体检报告", "已就绪", "未检测到", "必需项", "工具清单"):
                self.assertNotIn(phrase, content, f"{name} 中残留了未翻译文案：{phrase}")
        self.assertIn("Developer Environment Checkup Report", texts["env-report.html"])
        self.assertIn("## Readiness Checks", texts["env-report.md"])

    def test_lang_config_validation_and_cli_priority(self):
        specs = env_check.build_tool_specs()
        profiles = env_check.build_profiles(specs)
        with tempfile.TemporaryDirectory() as tmp:
            cfg_file = Path(tmp) / "cfg.json"
            cfg_file.write_text(json.dumps({"lang": "en"}), encoding="utf-8")
            args = env_check.build_parser().parse_args(["--config", str(cfg_file)])
            settings, _, _ = env_check.apply_config(args, list(specs), profiles)
            self.assertEqual(settings["lang"], "en")

            args2 = env_check.build_parser().parse_args(["--config", str(cfg_file), "--lang", "zh"])
            settings2, _, _ = env_check.apply_config(args2, list(specs), profiles)
            self.assertEqual(settings2["lang"], "zh")

            cfg_file.write_text(json.dumps({"lang": "fr"}), encoding="utf-8")
            args3 = env_check.build_parser().parse_args(["--config", str(cfg_file)])
            with self.assertRaises(env_check.ConfigError):
                env_check.apply_config(args3, list(specs), profiles)

    @unittest.skipUnless(env_check.IS_WINDOWS and __import__("shutil").which("powershell"), "需要 Windows PowerShell")
    def test_fallback_ps1_lang_en(self):
        import shutil
        here = Path(env_check.__file__).resolve().parent
        script = here / "fallback-windows.ps1"
        if not script.is_file():
            self.skipTest("当前目录没有 fallback-windows.ps1")
        with tempfile.TemporaryDirectory() as tmp:
            ps_exe = shutil.which("powershell")
            proc = subprocess.run(
                [ps_exe, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(script),
                 "--lang", "en", "--no-network", "--output-dir", tmp],
                capture_output=True, timeout=90,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr.decode("gbk", "replace")[:300])
            data = json.loads((Path(tmp) / "env-report.json").read_text(encoding="utf-8-sig"))
            self.assertEqual(data["meta"].get("lang"), "en")
            self.assertTrue(data["meta"].get("fallback"))
            for fn in ("env-report.json", "env-report.md", "env-report.html"):
                content = (Path(tmp) / fn).read_text(encoding="utf-8-sig")
                self.assertNotIn("开发环境体检报告", content)


if __name__ == "__main__":
    unittest.main(verbosity=2)
