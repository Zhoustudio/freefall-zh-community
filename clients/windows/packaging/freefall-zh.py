#!/usr/bin/env python3
"""中文 Windows 启动入口；只连接本次启动且通过原生 HMAC 的本地 brain。

This launcher is intentionally separate from the Mac Swift app. It uses the
bundled Python and native Windows client, keeps the native consent and safety
gates, and does not touch credentials, system permissions, or other projects.
"""
from __future__ import annotations

import argparse
import ctypes
import getpass
import json
import os
from pathlib import Path
import re
import secrets
import socket
import subprocess
import sys
import tempfile
import time
import warnings

OS_ENV = frozenset({
    "SYSTEMROOT", "WINDIR", "SYSTEMDRIVE", "USERPROFILE", "HOMEDRIVE", "HOMEPATH",
    "APPDATA", "LOCALAPPDATA", "PROGRAMDATA", "PROGRAMFILES", "PROGRAMFILES(X86)",
    "COMMONPROGRAMFILES", "TEMP", "TMP", "PATH", "PATHEXT", "COMSPEC", "USERNAME",
})
OFFLINE = "fake:demo"
DEEPSEEK = "deepseek:deepseek-flash"
MODES = ("dry-run", "background", "guide")
# Native UIA targets are executable names, never process paths or shell scripts.
TARGET = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,79}$")
AMBIGUOUS = {"windowsterminal", "applicationframehost", "cmd", "powershell", "pwsh", "conhost"}


def configure_output() -> None:
    """One UTF-8 text contract for the console and its redirected output.

    Windows Python's redirected streams may default to CP1252 even when
    the Windows console itself is UTF-8. -I also ignores PYTHONUTF8.
    In-process callers (including the installed smoke) need the same contract.
    """
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure") and getattr(stream, "encoding", None) != "utf-8":
            stream.reconfigure(encoding="utf-8")


def checked_target(raw: str) -> str:
    target = raw.strip()
    if not TARGET.fullmatch(target):
        raise ValueError("请输入实际程序的进程名，例如 notepad（不要输入路径或命令）。")
    plain = target.lower().removesuffix(".exe")
    if plain in AMBIGUOUS:
        raise ValueError("禁止选择共享框架、终端或命令解释器作为中文入口的操作目标。")
    return target


def config_text(provider: str, data_dir: Path) -> str:
    if provider not in (OFFLINE, DEEPSEEK):
        raise ValueError("不支持此模型，禁止自动切换。")
    # Explicit config protects against unrelated user and CWD configuration.
    # Native Windows client does not provide voice/Live/Drive consent.
    return "\n".join([
        f"provider = {json.dumps(provider)}",
        'decider = "local"',
        'stt = "off"',
        'live_provider = "fake:demo"',
        'grounder = ""',
        'pointer = ""',
        'risk_check = "mutating"',
        'confirmations = true',
        'drive_allowed = false',
        'log_sessions = false',
        f"data_dir = {json.dumps(str(data_dir), ensure_ascii=False)}",
        "",
    ])


def launch_env(env: dict[str, str], provider: str, token: str, url: str, key: str = "") -> dict[str, str]:
    if provider not in (OFFLINE, DEEPSEEK):
        raise ValueError("不支持此模型。")
    if provider == DEEPSEEK and not key:
        raise ValueError("必须明确提供 API 密钥；不会回退到其他模型。")
    out = {name: value for name, value in env.items() if name.upper() in OS_ENV}
    out.update({
        "FREEFALL_OWNER_TOKEN": token,
        "FREEFALL_OWNER_BRAIN": url,
        "FREEFALL_ZH_STRICT_OWNER": "1",
        "FREEFALL_EXIT_WITH_APP": "1",
        "FREEFALL_PROVIDER": provider,
        "FREEFALL_DECIDER": "local",
        "FREEFALL_STT": "off",
        "PYTHONUTF8": "1",
    })
    if provider == DEEPSEEK:
        out["DEEPSEEK_API_KEY"] = key
    return out


def client_args(client: Path, url: str, *, task: str | None = None,
                mode: str = "dry-run", target: str | None = None, fake: bool = False, seconds: int = 900) -> list[str]:
    if mode not in MODES:
        raise ValueError("禁止操控模式；此客户端尚无 Windows 原生操控授权界面。")
    args = [str(client), "--brain", url]
    if fake:
        args.append("--fake")
    if task is None:
        return args
    if not task.strip():
        raise ValueError("任务不能为空。")
    if not isinstance(seconds, int) or not 1 <= seconds <= 7200:
        raise ValueError("任务时限须为 1 至 7200 秒。")
    args += ["--mode", mode, "--seconds", str(seconds), "--text", task]
    if not fake:
        args += ["--private", checked_target(target or "")]
    return args


def installed(root: Path) -> tuple[Path, Path]:
    root = root.resolve(strict=True)
    client = root / "bin" / "freefall-windows.exe"
    python = root / "brain" / "python" / "python.exe"
    if not client.is_file() or not python.is_file():
        raise ValueError("未找到官方 Windows 安装组件，请先从可信安装包安装。")
    # The stock installer resides in Program Files. Refuse to run arbitrary
    # executables from a caller-supplied workspace or current directory.
    if Path(sys.executable).resolve(strict=True) != python.resolve(strict=True):
        raise ValueError("请使用 Freefall 安装包自带的 Python 启动此脚本。")
    return client, python


def free_port() -> int:
    with socket.socket() as guard:
        guard.bind(("127.0.0.1", 0))
        return int(guard.getsockname()[1])


def ready(process: subprocess.Popen, port: int, seconds: int = 60) -> None:
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise RuntimeError("本次启动的本地引擎提前退出，未发送任何任务。")
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=0.2):
                return
        except OSError:
            time.sleep(0.25)
    raise RuntimeError("本地引擎在规定时间内未就绪，已取消。")


def run_task(root: Path, provider: str, *, task: str | None = None, mode: str = "dry-run",
             target: str | None = None, fake: bool = False, key: str = "", official_demo: bool = False, seconds: int = 900) -> int:
    configure_output()
    # Stock MSI cannot ensure owner-only reconnects for a real run. It is
    # supported as an offline preview, never a real task in this wrapper.
    if official_demo and (provider != OFFLINE or not fake):
        raise ValueError("官方原版预览仅允许离线测试；真实任务需要中文源码构建版。")
    if provider == OFFLINE and not fake:
        raise ValueError("离线演练使用模拟屏幕，绝不触碰实际电脑。")
    if provider == DEEPSEEK and (fake or task is None or target is None):
        raise ValueError("已明确选择的 API 只能用于指定应用的真实任务。")
    client, python = installed(root)
    port = free_port()
    url = f"ws://127.0.0.1:{port}/v1/session"
    token = secrets.token_hex(32)
    env = launch_env(dict(os.environ), provider, token, url, key)
    args = client_args(client, url, task=task, mode=mode, target=target, fake=fake, seconds=seconds)
    with tempfile.TemporaryDirectory(prefix="freefall-zh-") as scratch:
        local = Path(scratch)
        config = local / "private.toml"
        config.write_text(config_text(provider, local / "state"), encoding="utf-8")
        brain_args = [
            str(python), "-I", "-B", "-X", "utf8", "-m", "freefall.cli", "serve",
            "--host", "127.0.0.1", "--port", str(port),
            "--only-named-hosted", "--config", str(config),
        ]
        # No shell and no password on the command line. Owner token passed
        # only to these two local processes, never printed or saved.
        with subprocess.Popen(brain_args, stdin=subprocess.PIPE, env=env, cwd=local) as brain:
            try:
                ready(brain, port)
                # Check native owner HMAC before any task. A wrong process
                # winning the port race cannot get a screen or user text.
                client_env = {k: v for k, v in env.items() if k != "DEEPSEEK_API_KEY"}
                check = subprocess.run(
                    client_args(client, url, fake=True), env=client_env, cwd=local,
                    capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=15,
                )
                if (check.returncode != 0 or "brain verified: it is the brain this launch started" not in check.stdout
                        or "connected, no screen sent" not in check.stdout or brain.poll() is not None):
                    raise RuntimeError("本地引擎身份校验失败；未发送任务或屏幕。")
                print("本地引擎身份核验完成，尚未发送屏幕。", flush=True)
                if task is None:
                    return 0
                # The native client itself enforces privacy scope and user
                # consent, and refuses every high-risk confirmation. Never
                # pass --yes, --mode drive, remote URL or a shell command.
                # Do not pass live API key to the Rust client.
                return subprocess.run(args, env=client_env, cwd=local).returncode
            finally:
                if brain.stdin:
                    brain.stdin.close()
                try:
                    brain.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    brain.kill()
                    brain.wait()


def admin() -> bool:
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except (AttributeError, OSError):
        return True  # fail closed when checking Windows privilege is unavailable


def ask(prompt: str) -> str:
    try:
        return input(prompt).strip()
    except (EOFError, KeyboardInterrupt):
        return "0"


def menu(root: Path, official_demo: bool) -> int:
    if sys.platform != "win32":
        print("此入口仅用于 Windows；macOS 请使用中文 Mac 应用。")
        return 2
    if admin():
        print("请从普通用户桌面启动，不要以管理员身份运行。")
        return 2
    installed(root)
    print("Freefall 中文社区 Windows（独立预览候选，非上游官方发行）")
    print("默认离线，不会调用 ChatGPT 或收费 API。双 Esc 停止真实任务；请勿操作管理员窗口。")
    while True:
        print("\n1. 本地连接自检（不发送屏幕）\n2. 离线模拟演练（无真实电脑操作）")
        if not official_demo:
            print("3. 指定应用的真实任务（明确选择 DeepSeek API，可能收费）")
        print("4. ChatGPT 订阅、语音与权限说明\n0. 退出")
        choice = ask("请选择：")
        try:
            if choice == "0":
                return 0
            if choice == "1":
                code = run_task(root, OFFLINE, fake=True, official_demo=official_demo)
            elif choice == "2":
                code = run_task(root, OFFLINE, task="离线模拟演练；禁止接触真实电脑。",
                                fake=True, official_demo=official_demo)
            elif choice == "4":
                print("Windows 原生 Codex 所有权检查及操控授权尚未实现；ChatGPT 订阅、语音、Live 和操控模式不启用。")
                print("后台仅限指定应用，并保留原生安全门禁。遇到无法验证的控件请手动操作。")
                continue
            elif choice == "3" and not official_demo:
                print("此模式会把指定应用内容和任务发送给 DeepSeek，产生 API 费用。不会自动回退或重试。")
                if ask("如明确同意本次使用收费 API，请输入 DEEPSEEK：") != "DEEPSEEK":
                    print("已取消。")
                    continue
                target = checked_target(ask("输入已打开的目标应用进程名，例如 notepad："))
                mode = {"1": "dry-run", "2": "background", "3": "guide"}.get(
                    ask("模式：1 演练（默认不点击）/ 2 后台 / 3 指引：").strip() or "1")
                if mode is None:
                    print("已取消。")
                    continue
                raw_seconds = ask("任务时限（秒，默认 900；最多 7200）：")
                seconds = int(raw_seconds or "900")
                if not 1 <= seconds <= 7200:
                    raise ValueError("任务时限须为 1 至 7200 秒。")
                task = ask("请输入任务（勿提供密码、验证码、信用卡或其他秘密）：")
                if not task or task == "0":
                    continue
                # getpass may otherwise echo a secret when launched without
                # a usable console. Refuse rather than use its fallback.
                with warnings.catch_warnings():
                    warnings.simplefilter("error", getpass.GetPassWarning)
                    try:
                        key = getpass.getpass("输入本次 DeepSeek API 密钥（不保存），留空取消：").strip()
                    except getpass.GetPassWarning:
                        print("此窗口无法安全输入密钥，已取消。")
                        continue
                if not key:
                    continue
                print("原生英文授权提示：Enter 或 y 表示同意；n 表示拒绝。未同意不会发送屏幕。")
                try:
                    code = run_task(root, DEEPSEEK, task="请用简体中文回复。\n" + task,
                                    mode=mode, target=target, key=key, seconds=seconds)
                finally:
                    del key
            else:
                print("无此选项。")
                continue
            print("本次运行结束，退出码：" + str(code) + "；请以任务文字回馈及实际核验为准，退出码 0 也不等于真实任务完成。")
        except (ValueError, OSError, RuntimeError, subprocess.TimeoutExpired) as exc:
            print(f"安全停止：{exc}")
        except KeyboardInterrupt:
            print("已退出当前操作。")


def main() -> int:
    configure_output()
    parser = argparse.ArgumentParser(description="Freefall 中文 Windows 预览")
    parser.add_argument("--official-demo", action="store_true", help="官方原版安装包，仅离线测试")
    parser.add_argument("--self-test", action="store_true", help="仅运行身份验证连接检查，不截图")
    args = parser.parse_args()
    root = Path(sys.executable).parent.parent.parent
    if args.self_test:
        if sys.platform != "win32" or admin():
            print("仅允许 Windows 普通用户运行。")
            return 2
        return run_task(root, OFFLINE, fake=True, official_demo=args.official_demo)
    return menu(root, args.official_demo)


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, RuntimeError, ValueError, subprocess.TimeoutExpired) as exc:
        print(f"安全停止：{exc}")
        raise SystemExit(1)
