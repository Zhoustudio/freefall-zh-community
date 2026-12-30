"""OS-neutral regression tests. These do NOT establish Windows runtime support."""
from __future__ import annotations

import importlib.util
import io
import sys
from pathlib import Path
import subprocess
import tomllib
import unittest
from unittest.mock import patch, MagicMock

SPEC = importlib.util.spec_from_file_location("freefall_zh", Path(__file__).with_name("freefall-zh.py"))
assert SPEC and SPEC.loader
ZH = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(ZH)

EXE = Path("/test/Freefall/freefall-windows.exe")
PYTHON = Path("/test/Freefall/python.exe")
URL = "ws://127.0.0.1:8765/v1/session"


class LauncherTests(unittest.TestCase):
    def test_packaging_integrates_chinese_entry_and_pins_upgrade_msi(self):
        here = Path(__file__).resolve().parent
        root = here.parents[2]
        build = (here / "build-msi.ps1").read_text(encoding="utf-8")
        check = (here / "check-msi.ps1").read_text(encoding="utf-8")
        launch = (here / "freefall-zh.cmd").read_text(encoding="ascii")
        preview = (root / ".github" / "workflows" / "windows-community-candidate.yml").read_text(encoding="utf-8")
        self.assertIn('ReadAllText((Join-Path $Here "freefall-zh.cmd"))', build)
        self.assertIn('WriteAllText((Join-Path $Stage "freefall.cmd"), ($ZhLauncher', build)
        self.assertIn('Copy-Item -LiteralPath (Join-Path $Here "freefall-zh.py")', build)
        self.assertIn('community menu wrapper not installed', check)
        self.assertIn(' -I -B -X utf8 "%~dp0freefall-zh.py"', launch)
        self.assertNotIn("ExecutionPolicy", launch)
        self.assertNotIn("--yes", launch)
        self.assertIn("6eaf92d6432d4ef9217e76d041446845763c82f457970027dc6785330ab08f73", preview)
        self.assertIn("Get-FileHash -Algorithm SHA256", preview)
        self.assertIn("workflow_dispatch:", preview)
        self.assertIn("push:\n    branches: [windows-community-040-candidate]", preview)
        self.assertEqual(sorted(p.name for p in (root / ".github" / "workflows").glob("*.y*ml")),
                         ["windows-community-candidate.yml"])
        self.assertIn("-PreviousVersion 0.3.2", preview)
        self.assertIn("-Community", preview)
        self.assertIn("Assert-CommunityPath", check)

    def test_offline_config_is_closed(self):
        cfg = tomllib.loads(ZH.config_text(ZH.OFFLINE, Path("test/中文")))
        self.assertEqual(cfg["provider"], "fake:demo")
        self.assertEqual(cfg["decider"], "local")
        self.assertEqual(cfg["stt"], "off")
        self.assertEqual(cfg["live_provider"], "fake:demo")
        self.assertFalse(cfg["drive_allowed"])
        self.assertTrue(cfg["confirmations"])
        self.assertFalse(cfg["log_sessions"])
        self.assertEqual(cfg["pointer"], "")

    def test_offline_scrubs_every_api_key_and_rerouting(self):
        ambient = {
            "SystemRoot": "test", "PATH": "test", "OPENAI_API_KEY": "untrusted",
            "DEEPSEEK_API_KEY": "untrusted", "ANTHROPIC_API_KEY": "untrusted",
            "FREEFALL_PROVIDER": "deepseek:any", "FREEFALL_RISK_CHECK": "off",
            "FREEFALL_DRIVE_ALLOWED": "true", "FREEFALL_DEEPSEEK_BASE_URL": "untrusted",
            "FREEFALL_OWNER_TOKEN": "stale", "FREEFALL_OWNER_BRAIN": "stale",
            "PYTHONPATH": "untrusted", "HTTPS_PROXY": "untrusted",
        }
        env = ZH.launch_env(ambient, ZH.OFFLINE, "a"*64, URL)
        self.assertEqual(env["FREEFALL_PROVIDER"], ZH.OFFLINE)
        self.assertEqual(env["FREEFALL_OWNER_BRAIN"], URL)
        self.assertEqual(env["FREEFALL_OWNER_TOKEN"], "a"*64)
        self.assertEqual(env["FREEFALL_ZH_STRICT_OWNER"], "1")
        for key in ambient:
            if key not in {"SystemRoot", "PATH", "FREEFALL_PROVIDER", "FREEFALL_OWNER_TOKEN", "FREEFALL_OWNER_BRAIN"}:
                self.assertNotIn(key, env)

    def test_paid_model_only_uses_explicit_key_and_no_fallback(self):
        with self.assertRaises(ValueError):
            ZH.launch_env({"DEEPSEEK_API_KEY": "ambient"}, ZH.DEEPSEEK, "a"*64, URL)
        env = ZH.launch_env({"OPENAI_API_KEY": "ambient", "DEEPSEEK_API_KEY": "ambient"},
                            ZH.DEEPSEEK, "a"*64, URL, "explicit")
        self.assertEqual(env["DEEPSEEK_API_KEY"], "explicit")
        self.assertNotIn("OPENAI_API_KEY", env)
        self.assertEqual(env["FREEFALL_STT"], "off")
        for provider in ("chatgpt:default", "openai:default", "openrouter:other"):
            with self.assertRaises(ValueError):
                ZH.launch_env({}, provider, "a"*64, URL, "explicit")

    def test_task_arguments_preserve_quotes_metacharacters_unicode(self):
        task = '中文 "测试" & echo | %PATH% ^ > 文件'
        args = ZH.client_args(EXE, URL, task=task, mode="background", target="notepad")
        self.assertEqual(args[args.index("--text")+1], task)
        self.assertEqual(args[args.index("--private")+1], "notepad")
        self.assertNotIn("--yes", args)
        self.assertNotIn("--fake", args)
        self.assertNotIn("--mode drive", args)

    def test_task_timeout_is_bounded_and_explicit(self):
        args = ZH.client_args(EXE, URL, task="a", fake=True)
        self.assertEqual(args[args.index("--seconds")+1], "900")
        args = ZH.client_args(EXE, URL, task="a", fake=True, seconds=3600)
        self.assertEqual(args[args.index("--seconds")+1], "3600")
        for seconds in (0, -1, 7201):
            with self.subTest(seconds=seconds), self.assertRaises(ValueError):
                ZH.client_args(EXE, URL, task="a", fake=True, seconds=seconds)

    def test_no_drive_and_no_shell_or_ambiguous_target(self):
        with self.assertRaises(ValueError):
            ZH.client_args(EXE, URL, task="a", mode="drive", target="notepad")
        for app in ("", "cmd.exe", "powershell", "pwsh", "WindowsTerminal", "ApplicationFrameHost.exe",
                    "conhost", r"C:\\secret.exe", "app & calc", "app/other"):
            with self.subTest(app=app), self.assertRaises(ValueError):
                ZH.client_args(EXE, URL, task="a", mode="background", target=app)

    def test_official_preview_refuses_all_real_tasks(self):
        for provider, fake in ((ZH.DEEPSEEK, True), (ZH.OFFLINE, False), (ZH.DEEPSEEK, False)):
            with self.subTest(provider=provider,fake=fake), self.assertRaises(ValueError):
                ZH.run_task(Path("/never"), provider, task="真实任务", target="notepad",
                            fake=fake, official_demo=True)
        with self.assertRaises(ValueError):
            ZH.run_task(Path("/never"), ZH.DEEPSEEK, task="", fake=False)

    def test_simulation_requires_fake_backend(self):
        with self.assertRaises(ValueError):
            ZH.run_task(Path("/never"), ZH.OFFLINE, fake=False)
        args = ZH.client_args(EXE, URL, task="模拟", fake=True)
        self.assertIn("--fake", args)
        self.assertNotIn("--private", args)

    def mock_run(self, proof: str, code: int, provider: str = ZH.OFFLINE, dying: bool = False):
        brain = MagicMock()
        brain.poll.return_value = 1 if dying else None
        brain_context = MagicMock()
        brain_context.__enter__.return_value = brain
        process = subprocess.CompletedProcess([], code, stdout=proof, stderr="")
        with patch.object(ZH, "installed", return_value=(EXE, PYTHON)), \
             patch.object(ZH, "free_port", return_value=8765), \
             patch.object(ZH, "ready"), \
             patch.object(ZH.subprocess, "Popen", return_value=brain_context) as popen, \
             patch.object(ZH.subprocess, "run", side_effect=[process, subprocess.CompletedProcess([], 0)]) as run:
            try:
                result = ZH.run_task(Path("/test"), provider, task="内容只在证明后发送",
                                     target="notepad" if provider == ZH.DEEPSEEK else None,
                                     fake=provider == ZH.OFFLINE, key="LOCAL-TEST" if provider==ZH.DEEPSEEK else "")
                error = None
            except RuntimeError as exc:
                result, error = None, str(exc)
            brain.stdin.close.assert_called_once()
            brain.wait.assert_called_once()
            if provider == ZH.DEEPSEEK:
                self.assertEqual(popen.call_args.kwargs["env"]["DEEPSEEK_API_KEY"], "LOCAL-TEST")
                self.assertNotIn("DEEPSEEK_API_KEY", run.call_args_list[0].kwargs["env"])
            return result, error, run.call_args_list

    def test_bad_identity_no_task_execution(self):
        for text, code, dying in (("connected, no screen sent", 0, False),
                                  ("brain verified: it is the brain this launch started", 0, False),
                                  (PROOF, 1, False), (PROOF, 0, True)):
            with self.subTest(text=text, code=code, dying=dying):
                result, error, calls = self.mock_run(text, code, dying=dying)
                self.assertIsNone(result)
                self.assertIn("身份校验失败", error)
                self.assertEqual(len(calls), 1)
                self.assertNotIn("--text", calls[0].args[0])

    def test_successful_proof_runs_task_after_check(self):
        result,error,calls = self.mock_run(PROOF,0)
        self.assertEqual(result,0)
        self.assertIsNone(error)
        self.assertEqual(len(calls),2)
        self.assertNotIn("--text",calls[0].args[0])
        self.assertIn("--text",calls[1].args[0])

    def test_windows_legacy_stdout_preserves_mandarin_after_owner_proof(self):
        raw = io.BytesIO()
        out = io.TextIOWrapper(raw, encoding="cp1252")
        with patch.object(sys, "stdout", out):
            result, error, calls = self.mock_run(PROOF, 0)
        self.assertEqual(result, 0)
        self.assertIsNone(error)
        self.assertEqual(len(calls), 2)
        out.flush()
        self.assertEqual(out.encoding, "utf-8")
        self.assertIn("本地引擎身份核验完成，尚未发送屏幕。", raw.getvalue().decode("utf-8", errors="strict"))

    def test_api_key_only_reaches_brain_not_native_clients(self):
        result,error,calls = self.mock_run(PROOF,0,provider=ZH.DEEPSEEK)
        self.assertEqual(result,0)
        for call in calls:
            self.assertNotIn("DEEPSEEK_API_KEY",call.kwargs["env"])
            self.assertNotIn("LOCAL-TEST",call.args[0])


PROOF = "brain verified: it is the brain this launch started\nconnected, no screen sent (no --text: connection check only)"

if __name__ == "__main__":
    unittest.main(verbosity=2)
