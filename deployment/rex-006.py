#!/usr/bin/env python3
"""Rex text terminal for the running Freefall GUI. Uses the local native control protocol only."""
import argparse, json, os, re, socket, stat, subprocess, time, shutil, unicodedata

# CPython uses libedit (macOS) or GNU readline: real interactive editing,
# including wrapped Unicode lines. No dependency and no history file.
try:
    import readline
except ImportError:
    readline = None
from pathlib import Path

SOCK = Path.home() / ".freefall" / "control-8765.sock"
MAX_REPLY = 2 * 1024 * 1024
TERMINAL = {"completed", "needs_input", "stopped"}
STATUS_ZH = {"active": "执行中", "queued": "排队中", "completed": "已完成", "done": "已结束", "needs_input": "等待补充", "stopped": "已停止"}
MODE_ZH = {"background": "后台", "drive": "操控", "guide": "指导", "dry-run": "模拟"}

class ControlError(Exception): pass
class OfflineError(ControlError): pass

def safe(value):
    # Keep terminal escape sequences out of Rex; preserve normal Unicode and line breaks.
    return "".join(c for c in str(value) if c in "\n\t" or (ord(c) >= 32 and not 127 <= ord(c) <= 159))

def read_local_token(sock):
    # v0.4.0 creates one fresh token per brain, in the owner-only socket directory.
    # Do not follow symlinks, send unauthenticated requests, expose tokens, or retry.
    path = sock.with_suffix(".token")
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC | os.O_NONBLOCK)
        with os.fdopen(fd, "rb") as stream:
            st = os.fstat(stream.fileno())
            if not stat.S_ISREG(st.st_mode) or st.st_uid != os.getuid() or st.st_mode & 0o077:
                raise ControlError("Freefall 本机认证文件权限异常，已拒绝连接。")
            value = stream.read(129).strip()
    except OSError as exc:
        raise ControlError("Freefall 0.4.0 本机认证尚未就绪，已拒绝连接。") from exc
    if not re.fullmatch(rb"[0-9a-f]{64}", value):
        raise ControlError("Freefall 本机认证格式异常，已拒绝连接。")
    return value.decode("ascii")

def call(op, **args):
    folder = SOCK.parent
    try:
        d = folder.lstat()
        s = SOCK.lstat()
        if not stat.S_ISDIR(d.st_mode) or d.st_uid != os.getuid() or d.st_mode & 0o077:
            raise ControlError("Freefall 本机接口目录权限异常，已拒绝连接。")
        if not stat.S_ISSOCK(s.st_mode) or s.st_uid != os.getuid() or s.st_mode & 0o077:
            raise ControlError("Freefall 本机接口身份异常，已拒绝连接。")
        token = read_local_token(SOCK)
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as conn:
            conn.settimeout(8)
            conn.connect(str(SOCK))
            conn.sendall(json.dumps({"op":op, **args, "token":token}, ensure_ascii=False).encode("utf-8") + b"\n")
            with conn.makefile("rb") as f:
                raw = f.readline(MAX_REPLY + 1)
        if not raw or len(raw) > MAX_REPLY or not raw.endswith(b"\n"):
            raise ControlError("接口响应不完整；不会自动重发任务。")
        out = json.loads(raw)
    except (FileNotFoundError, ConnectionRefusedError) as e:
        raise OfflineError("006 未运行或未连接。") from e
    except (OSError, ValueError) as e:
        raise ControlError("无法连接 Freefall 或响应未知；如曾提交任务，请先核实状态。") from e
    if isinstance(out,dict) and out.get("offline") is True: raise OfflineError("006 桌面尚未连接。")
    if not isinstance(out, dict) or "value" not in out:
        raise ControlError(safe(out.get("error", "Freefall 尚未连接桌面助手。")) if isinstance(out,dict) else "异常响应")
    return out["value"]

def tasks():
    out = call("tasks")
    if not isinstance(out,list) or any(not isinstance(t,dict) for t in out):
        raise ControlError("任务状态无法验证。")
    return out

def _cell_width(text):
    return sum(0 if unicodedata.combining(c) else 2 if unicodedata.east_asian_width(c) in "WF" else 1 for c in text)

def _wrap_cell(text, width):
    chunks, buf, n = [], "", 0
    for c in text:
        w = _cell_width(c)
        if buf and n+w > width:
            chunks.append(buf); buf, n = "", 0
        buf += c; n += w
    return chunks+[buf]

def format_report(text, width=None):
    """Display-only pipe tables; retain source report and every cell value."""
    width = width or shutil.get_terminal_size((80, 24)).columns
    lines = safe(text).split("\n")
    out, i, fenced = [], 0, False
    def cells(line):
        line = line.strip()
        if not line.startswith("|") or not line.endswith("|"):
            return None
        # Escaped pipes are not separators; preserve all other backslashes.
        v = [p.strip().replace("\\|","|") for p in re.split(r"(?<!\\)\|", line[1:-1])]
        return v if 2 <= len(v) <= 12 else None
    while i < len(lines):
        if lines[i].lstrip().startswith("```"): fenced = not fenced
        h = cells(lines[i]) if not fenced else None
        sep = cells(lines[i+1]) if h and i+1 < len(lines) else None
        if not (h and all(h) and sep and len(sep)==len(h) and all(re.fullmatch(r":?-{3,}:?",v) for v in sep)):
            out.append(lines[i]); i+=1; continue
        rows=[];j=i+2
        while j<len(lines) and (row:=cells(lines[j])) is not None and len(row)==len(h):
            rows.append(row);j+=1
        room=width-(3*len(h)+1)
        if not rows or room < 6*len(h):
            out.append(lines[i]);i+=1;continue
        widths=[max(6,min(24,max(_cell_width(r[k]) for r in [h]+rows))) for k in range(len(h))]
        while sum(widths)>room:
            k=max(range(len(widths)),key=widths.__getitem__);widths[k]-=1
        def render(row):
            wrapped=[_wrap_cell(v,w) for v,w in zip(row,widths)]
            for k in range(max(map(len,wrapped))):
                chunk=[parts[k] if k<len(parts) else "" for parts in wrapped]
                out.append("| "+" | ".join(v+" "*(w-_cell_width(v)) for v,w in zip(chunk,widths))+" |")
        render(h);out.append("|-"+"-|-".join("-"*w for w in widths)+"-|")
        for row in rows: render(row)
        i=j
    return "\n".join(out)

def show_status(t, seen=None):
    status=t.get("outcome") or t.get("state") or "未知"
    # Native outcome is kept for polling compatibility, but a manual closure
    # or missing receipt must not be presented as actual completed work.
    receipt=t.get("receipt_status")
    label = ("手动标记完成（未经核验）" if receipt == "manual" else
             "未取得完成证明" if status == "completed" and receipt != "done" else
             STATUS_ZH.get(status,status))
    print("状态：",safe(label),flush=True)
    report=t.get("report")
    if isinstance(report,str) and report.strip():
        if seen is None or report not in seen:
            print("\n"+format_report(report)+"\n",flush=True)
            if seen is not None: seen.add(report)
        return
    for note in t.get("notes", []) if isinstance(t.get("notes"), list) else []:
        if not isinstance(note,str): continue
        if seen is None or note not in seen:
            print(safe(note),flush=True)
            if seen is not None: seen.add(note)

def wait_task(task_id):
    seen = set()
    prior = None
    began = time.monotonic()
    while True:
        task = call("task_status", id=task_id)
        if not isinstance(task,dict) or task.get("task_id") != task_id:
            raise ControlError("任务身份不一致，已停止查询。")
        state = task.get("outcome") or task.get("state")
        if state != prior or any(isinstance(n,str) and n not in seen for n in task.get("notes",[]) if isinstance(task.get("notes"),list)):
            show_status(task, seen)
            prior = state
        if task.get("outcome") in TERMINAL:
            if not task.get("report"):
                print("此任务未返回完整书面回馈；请以以上原生状态为准。",flush=True)
            if task.get("outcome") == "needs_input":
                print("如需补充信息，直接回复；本机模式可在 Freefall 中切换。")
            return task
        time.sleep(0.2 if time.monotonic() - began < 2 else 1)

def submit(text, mode=None):
    current = tasks()
    if any(t.get("outcome") is None and t.get("state") not in {"done","stopped","completed"} for t in current):
        raise ControlError("Freefall 已有任务，避免冲突，本次未提交。")
    if not text.strip(): raise ControlError("任务不能为空。")
    if len(text.encode("utf-8")) > 16384: raise ControlError("任务过长，请精简至16KB以内。")
    result = call("run_task", text=text, **({"mode": mode} if mode else {}))
    if not isinstance(result,dict) or type(result.get("task_id")) is not int:
        raise ControlError("提交结果未知，请勿反复重发。")
    return result["task_id"]

def connect_app():
    subprocess.run(["/usr/bin/open", "-a", "/Applications/Freefall.app"],check=True)
    for _ in range(20):
        try: tasks(); return
        except ControlError: time.sleep(1)
    raise ControlError("已打开应用，但本机接口未就绪。请检查006是否完成启动和连接。")

def help_text():
    print("006 Freefall · Rex 中文入口\n直接输入中文需求并回车（自动启动离线006；继承桌面实际模式，简单本机查询不调用模型）。\n/status 最近提交的任务状态  /wait 继续等待  /stop 停止本会话的活动任务\n/open 启动已安装的006  /multi 多行需求，以单独一行 /send 提交\n/help 帮助  /exit 退出本入口（不关闭006）\nCtrl+C 只中断等待，不自动取消任务；重要动作仍由006原有门禁处理。",flush=True)

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--probe",action="store_true")
    p.add_argument("--dry-test",action="store_true")
    opt=p.parse_args()
    if opt.probe:
        print("REX006-CONNECTED", len(tasks()),flush=True); return
    if opt.dry_test:
        prior_mode = call("session_status")["mode"]
        task = submit("scroll down", mode="dry-run")
        print("REX006-TEST-TASK",task)
        result=wait_task(task)
        if result.get("outcome") in TERMINAL: call("set_mode",mode=prior_mode)
        if result.get("outcome") != "completed" or result.get("receipt_status") != "done": raise ControlError("干跑未取得完成证明")
        print("REX006-DRY-RUN-OK"); return
    if readline is not None:
        # Do not retain requests (which may contain private information).
        if hasattr(readline, "set_auto_history"): readline.set_auto_history(False)
    help_text()
    last = None
    while True:
        try:
            line=input("\n006> ").strip()
            if not line: continue
            if line in ("/exit","/quit"): return
            if line=="/help": help_text();continue
            if line=="/open":
                connect_app()
                mode=call("session_status").get("mode")
                print("006 本机接口已连接，当前模式："+MODE_ZH.get(mode,"未知")+"。",flush=True);continue
            if line in ("/status","/wait","/stop"):
                if last is None:
                    print("本会话尚未提交任务；不会操作其他会话。");continue
                task=call("task_status",id=last)
                if not isinstance(task,dict) or task.get("task_id")!=last: raise ControlError("任务身份无法验证。")
                if line=="/status":show_status(task);continue
                if line=="/wait":wait_task(last);continue
                if task.get("outcome") in TERMINAL:print("本任务已经结束，不停止其他任务。");continue
                active=[t for t in tasks() if t.get("state")=="active" and t.get("outcome") is None]
                if len(active)!=1 or active[0].get("task_id")!=last:
                    raise ControlError("无法确认正在执行的是本会话任务，拒绝停止。")
                call("stop");print("停止请求已送达。");continue
            if line=="/multi":
                parts=[]
                print("输入多行，以 /send 结束；/cancel 放弃。")
                while True:
                    x=input("… ")
                    if x=="/cancel":parts=[];break
                    if x=="/send":break
                    parts.append(x)
                line="\n".join(parts).strip()
                if not line:continue
            elif line.startswith("/"):
                print("未知命令。输入 /help。");continue
            try: tasks()
            except OfflineError:
                print("正在唤醒006；就绪后只提交一次。");connect_app()
            last=submit(line)
            print("已提交任务：",last,flush=True)
            wait_task(last)
        except KeyboardInterrupt: print("\n已中断等待。用 /wait 查询或 /stop 停止本任务。")
        except EOFError: print(); return
        except (ControlError, subprocess.SubprocessError) as e: print("提示：",safe(e),flush=True)

if __name__=="__main__":
    try: main()
    except ControlError as e: print("提示：",safe(e),flush=True);raise SystemExit(1)
