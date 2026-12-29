"""Actual native path, full-match negatives, owner boundary, speed and Rex line editing."""
import asyncio
import fcntl
import importlib.util
import json
import os
import pty
import select
import struct
import subprocess
import sys
import termios
import time
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

ROOT = Path(__file__).resolve().parents[2]
if not os.environ.get("FREEFALL_REPORT_PACKAGED"):
    sys.path.insert(0, str(ROOT / "src"))
from freefall import native_facts
from freefall.config import Config
from freefall.server.session import Session, NoModel, RunResult

class FastFactTests(unittest.IsolatedAsyncioTestCase):
    def test_match(self):
        pairs = {
            "只 查一下本机电池剩余电量，一句话回答，不要分析":"battery",
            "本机电量还剩多少":"battery", "电量":"battery", "check battery level":"battery",
            "请查看本机硬盘剩余空间":"disk", "查询一下本机存储情况":"disk", "本机硬盘容量存储情况":"disk", "查看本机存储空间":"disk", "查询本机磁盘已用空间":"disk", "本机磁盘使用情况":"disk", "当前时间":"time", "本机内存容量":"memory", "本机系统版本":"os", "本机处理器型号":"cpu", "本机是否正在充电":"battery",
        }
        for query, kind in pairs.items():
            self.assertEqual(native_facts.match(query), kind, query)

    def test_no_hijack(self):
        for query in ("查电量然后关机","电量和天气","电池健康","朋友电脑的电量","查本机电量，并把数据发给别人",
                      "关机","清空磁盘","磁盘","硬盘","查本机存储情况并查询网页交通","查询网盘存储空间","查询外置硬盘存储情况","查一下网页上的电量","请查我手机的电量","只查本机电量不要分析，然后关闭应用","  "*2000):
            self.assertIsNone(native_facts.match(query),query[:80])

    def test_battery_parsing(self):
        with patch.object(native_facts,"_run",return_value="Now drawing from AC Power\n -InternalBattery-0 (id=123) 49%; charging; 1:13 remaining present: true\n"):
            self.assertEqual(native_facts.read("battery")[0],"本机电量 49%，正在充电。")
        for labels, expected in (
            ("AC attached; not charging present: true", "未充电"),
            ("AC attached; charging present: true", "正在充电"),
            ("AC attached; charged; 0:00 remaining present: true", "已充满"),
            ("not charging; present: true", "未充电"),
        ):
            with patch.object(native_facts, "_run", return_value=f"Now drawing from AC Power\n -InternalBattery-0 80%; {labels}\n"):
                self.assertEqual(native_facts.read("battery")[0], f"本机电量 80%，{expected}。")
        for raw in ("", "UPS 99%; charging;", " -InternalBattery-0 101%; charged;",
                    " -InternalBattery-0 80%; AC attached; unknown present: true",
                    " -InternalBattery-0 80%; charging present: false",
                    " -InternalBattery-0 80%; AC attached;"):
            with patch.object(native_facts,"_run",return_value=raw), self.assertRaises(ValueError):
                native_facts.read("battery")

    async def test_actual_native_session(self):
        s=Session(Config())
        s.owner=True;s.platform="macos";s.mode="background";s.modes={"background","dry-run"}
        s.emit=AsyncMock()
        try:
            with patch.object(s,"require_key",side_effect=AssertionError("must not call model")),patch.object(s,"brain",side_effect=AssertionError("must not build planner")):
                start=time.monotonic()
                t=await s.start("只查一下本机电池剩余电量，一句话回答，不要分析",user=True)
                await s.job
                d=await s.call("task_status", id=t["task_id"])
                self.assertLess(time.monotonic()-start,3)
                self.assertEqual(d["outcome"],"completed")
                self.assertIn("零模型调用",d["report"])
                self.assertRegex(d["report"],r"本机电量 \d+%")
                print("ACTUAL-NATIVE-SECONDS",round(time.monotonic()-start,3))
        finally: await s.close()

    async def test_actual_storage_natural_language(self):
        s=Session(Config());s.owner=True;s.platform="macos";s.mode="background";s.modes={"background"}
        try:
            with patch.object(s,"require_key",side_effect=AssertionError("must not call model")),patch.object(s,"brain",side_effect=AssertionError("must not build planner")):
                start=time.monotonic()
                t=await s.start("查询一下本机存储情况",user=True)
                await s.job
                d=await s.call("task_status",id=t["task_id"])
                self.assertEqual(d["outcome"],"completed")
                self.assertIn("零模型调用",d["report"])
                self.assertIn("本机文件系统",d["report"])
                self.assertIn("已用",d["report"])
                self.assertLess(time.monotonic()-start,3)
                print("ACTUAL-STORAGE-SECONDS",round(time.monotonic()-start,3))
        finally: await s.close()

    async def test_no_owner_no_local_fact(self):
        s=Session(Config());s.platform="macos";s.mode="background";s.modes={"background"}
        try:
            with patch.object(s,"require_key",side_effect=ValueError("ordinary planner route")):
                with self.assertRaisesRegex(ValueError,"ordinary planner route"):
                    await s.start("电量")
        finally: await s.close()

    async def test_failed_fact(self):
        s=Session(Config());s.owner=True;s.platform="macos";s.mode="background";s.modes={"background"}
        try:
            with patch.object(native_facts,"read",side_effect=ValueError("missing")), patch.object(s,"require_key",side_effect=ValueError("ordinary provider unavailable")) as route:
                t=await s.start("电量")
                await s.job
                got=await s.call("task_status",id=t["task_id"])
                self.assertEqual(got["outcome"],"stopped")
                self.assertIn("原始方式也无法启动",got["report"])
                route.assert_called_once()
        finally: await s.close()

    async def test_native_failure_real_plan_same_task(self):
        for failure in (ValueError("missing"), TimeoutError("timeout"), ("", "system"), ("result", "")):
            s=Session(Config());s.owner=True;s.platform="macos";s.mode="background";s.modes={"background"}
            try:
                b=s.brain(planning=True,model=NoModel())
                b.run=AsyncMock(return_value=RunResult("done",summary="fixture verified 49%"))
                kwargs={"side_effect":failure} if isinstance(failure,Exception) else {"return_value":failure}
                text="请查询本机电量"
                with patch.object(native_facts,"read",**kwargs), patch.object(s,"require_key") as check, patch.object(s,"brain",return_value=b) as create:
                    t=await s.start(text,user=True)
                    await s.job
                    got=await s.call("task_status",id=t["task_id"])
                    self.assertEqual(got["outcome"],"completed")
                    self.assertEqual(got["origin"],"user")
                    self.assertIn("fixture verified 49%",got["report"])
                    self.assertIn("执行模式：后台",got["report"])
                    self.assertTrue(any("原始完整规划" in n for n in got["notes"]))
                    self.assertEqual(len(s.tasks.list()),1)
                    self.assertEqual(s.mode,"background")
                    self.assertEqual(b.cfg.max_turns,s.cfg.turns_for("background"))
                    check.assert_called_once();create.assert_called_once();b.run.assert_awaited_once_with(text)
            finally: await s.close()

    async def test_native_failure_guard_and_cancel(self):
        s=Session(Config());s.owner=True;s.platform="macos";s.mode="background";s.modes={"background"}
        try:
            with patch.object(native_facts,"read",side_effect=ValueError("missing")),patch.object(s,"guard_tripped",return_value=True),patch.object(s,"brain",side_effect=AssertionError("guard must block")) as route:
                t=await s.start("电量");await s.job
                self.assertEqual((await s.call("task_status",id=t["task_id"]))["outcome"],"stopped")
                route.assert_not_called()
            with patch.object(native_facts,"read",side_effect=lambda _:time.sleep(.2)),patch.object(s,"brain",side_effect=AssertionError("cancel must block")) as route:
                t=await s.start("电量");await asyncio.sleep(.02);await s.stop()
                self.assertEqual((await s.call("task_status",id=t["task_id"]))["outcome"],"stopped")
                route.assert_not_called()
        finally: await s.close()

    async def test_native_actual_timeout_falls_back(self):
        s=Session(Config());s.owner=True;s.platform="macos";s.mode="background";s.modes={"background"}
        try:
            b=s.brain(planning=True,model=NoModel());b.run=AsyncMock(return_value=RunResult("done",summary="fallback fixture"))
            with patch.object(native_facts,"read",side_effect=lambda _:time.sleep(2.65)),patch.object(s,"require_key"),patch.object(s,"brain",return_value=b):
                t=await s.start("电量");await s.job
                self.assertEqual((await s.call("task_status",id=t["task_id"]))["outcome"],"completed")
                b.run.assert_awaited_once_with("电量")
        finally: await s.close()

    def test_invalid_native_values(self):
        import shutil
        with patch.object(native_facts,"_run",return_value=" -InternalBattery-0 50%; unknown;"):
            with self.assertRaises(ValueError): native_facts.read("battery")
        for data in (shutil._ntuple_diskusage(0,0,0),shutil._ntuple_diskusage(100,80,50),shutil._ntuple_diskusage(100,-1,50)):
            with patch.object(native_facts.shutil,"disk_usage",return_value=data),self.assertRaises(ValueError): native_facts.read("disk")
        with patch("platform.mac_ver",return_value=("unknown",(),"")),self.assertRaises(ValueError): native_facts.read("os")
        with patch.object(native_facts,"_run",return_value="one\ntwo"),self.assertRaises(ValueError): native_facts.read("cpu")

    async def test_native_preserves_opt_in_context(self):
        s=Session(Config());s.owner=True;s.platform="macos";s.mode="background";s.modes={"background","guide"}
        try:
            with patch.object(native_facts,"read",return_value=("fixture 49%","fixture source")):
                t=await s.start("本机电量",user=True);await s.job
                self.assertEqual(s.history,[])
                s.memory="fixture memory enabled"
                t=await s.start("本机电量",user=True);await s.job
                self.assertEqual(len(s.history),1)
                self.assertEqual(s.history[0][0],"本机电量")
                self.assertTrue(s.history[0][2]);self.assertIn("fixture 49%",s.history[0][1])
                s.memory="";self.assertEqual(s.history,[])
                t=await s.start("本机电量",mode="guide",user=True);await s.job
                self.assertIn("fixture 49%",s.guide_history[-1][1])
        finally: await s.close()

    async def test_speed_owner_boundary_and_mode(self):
        s=Session(Config());s.mode="background"
        try:
            s.set_task_speed(1)
            self.assertEqual(s.task_speed,.5)
            s.owner=True
            s.set_task_speed(1)
            self.assertEqual(s.settle_seconds(),s.cfg.app_response_timeout_s)
            s.set_task_speed(float("nan"))
            self.assertEqual(s.task_speed,1)
            self.assertEqual((await s.call("session_status"))["mode"],"background")
        finally: await s.close()

    def test_quick_view_is_conservative(self):
        for text in ("读取当前页面显示的价格，不要点击","看一下当前订单状态，只读取","请总结当前页面内容，不要点击","当前屏幕显示什么"):
            self.assertTrue(native_facts.current_view_query(text), text)
        for text in ("读取当前页面显示的价格，一句话回答","看一下当前订单状态","read current page price","查询一下6月8日从甲市机场10点出发去往乙市车站的交通方式","我需要6月8日从甲市飞乙市然后6月14日返回，查询机票平台给我一些对比推荐","打开网页并查看价格","查看当前页面并购买","查看当前页面然后打开新窗口","删除当前页面内容","查看其他网站价格","查今天的天气","读取当前页面后发送给别人","刷新当前网页"):
            self.assertFalse(native_facts.current_view_query(text),text)

    async def test_quick_view_reuses_guide_guard(self):
        s=Session(Config());s.owner=True;s.mode="background";s.modes={"background"}
        try:
            b=s.brain(planning=True,model=NoModel(),quick_read=True)
            self.assertTrue(b.cfg.guide)
            self.assertTrue(b.quick_read)
            self.assertEqual(b.cfg.max_turns,s.cfg.turns_for("background"))
            self.assertEqual(b.cfg.max_seconds,s.cfg.max_seconds)
            self.assertEqual(s.mode,"background")
            self.assertIn("Read-only quick answer", " ".join(b.hints))
        finally: await s.close()

    async def test_slow_frames_at_all_speeds(self):
        from freefall.capture.ring import FrameRing
        from freefall.types import Frame
        s=Session(Config());s.owner=True;s.mode="background"
        try:
            s.set_task_speed(1)
            self.assertEqual(s.settle_seconds(),1.5)
            b=s.brain(planning=True,model=NoModel())
            self.assertFalse(b.cfg.guide)
            self.assertEqual(b.cfg.max_turns,s.cfg.turns_for("background"))
            self.assertEqual(b.cfg.app_response_timeout_s,1.5)
            self.assertNotIn("Fast: answer", " ".join(b.hints))
            async def observed(timeout, delay):
                ring=FrameRing();start=time.monotonic()
                async def push():
                    await asyncio.sleep(delay)
                    ring.push(Frame(b"",1,1,time.monotonic()))
                job=asyncio.create_task(push())
                try: return await ring.wait_change_after(start,timeout) is not None
                finally: await job
            # Same original ring and same deterministic delayed fixture.
            self.assertFalse(await observed(1.125,1.30))
            self.assertTrue(await observed(s.settle_seconds(),1.30))
            self.assertFalse(await observed(0.01,0.05))
            empty=FrameRing()
            self.assertIsNone(await empty.wait_change_after(time.monotonic(),0.01))
            pending=asyncio.create_task(empty.wait_change_after(time.monotonic(),1.5))
            await asyncio.sleep(0.01)
            pending.cancel()
            with self.assertRaises(asyncio.CancelledError): await pending
            print("FRAME-AB fast-before=miss restored=pass no-change=pass cancel=pass")
        finally: await s.close()

    def test_rex_comparison_width_and_no_missing_values(self):
        import runpy
        from pathlib import Path
        m=runpy.run_path(str(Path(__file__).resolve().parents[1]/"rex-006.py"))
        original="| 方案 | 去程 | 价格 |\n| --- | --- | --- |\n| 示例巴士 | 08:40 | 1000 JPY |\n| 出租车 | 未查明 | 估算 |"
        for width in (38,80):
            rendered=m["format_report"](original,width)
            self.assertIn("08:40",rendered)
            self.assertIn("1000",rendered)
            self.assertIn("未查明",rendered)
            self.assertTrue(all(m["_cell_width"](row)<=width for row in rendered.splitlines()))
        self.assertEqual(m["format_report"](original,16),original)
        fenced="```\n"+original+"\n```"
        self.assertEqual(m["format_report"](fenced,80),fenced)

    def test_rex_wrapped_line_edit(self):
        # Exercise the same stdlib libedit/readline import in a real PTY under
        # the system interpreter used by Rex, 24 columns and multibyte Chinese.
        master,slave=pty.openpty()
        fcntl.ioctl(slave,termios.TIOCSWINSZ,struct.pack("HHHH",24,24,0,0))
        code="import runpy,json; runpy.run_path(%r,run_name='rex_import'); print('EDIT_RESULT='+json.dumps(input('006> '),ensure_ascii=True),flush=True)" % str(ROOT/"deployment/rex-006.py")
        proc=subprocess.Popen(["/usr/bin/python3","-B","-c",code],stdin=slave,stdout=slave,stderr=slave,
                              env={**os.environ,"TERM":"xterm-256color","LC_CTYPE":"UTF-8"})
        os.close(slave)
        try:
            buf=b"";deadline=time.monotonic()+5
            while b"006>" not in buf and time.monotonic()<deadline:
                if select.select([master],[],[],.1)[0]:buf+=os.read(master,4096)
            self.assertIn(b"006>",buf)
            text="这是一段用于验证中文自动换行后退格编辑的长文本"*3
            os.write(master,text.encode()+b"\x7f"*19+b"\r")
            while b"EDIT_RESULT=" not in buf and time.monotonic()<deadline:
                if select.select([master],[],[],.1)[0]:
                    try:buf+=os.read(master,4096)
                    except OSError:break
            self.assertIn(("EDIT_RESULT="+json.dumps(text[:-19],ensure_ascii=True)).encode(),buf)
        finally:
            if proc.poll() is None:proc.terminate()
            proc.wait(timeout=3);os.close(master)

if __name__=="__main__":unittest.main(verbosity=2)
