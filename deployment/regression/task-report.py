"""Offline integration checks: native session -> task.updated -> MCP status -> Rex receipt."""
import asyncio
import contextlib
import importlib.util
import io
import os
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

ROOT = Path(__file__).resolve().parents[2]
if not os.environ.get("FREEFALL_REPORT_PACKAGED"):
    sys.path.insert(0, str(ROOT / "src"))
from freefall.brain import RunResult
from freefall.clock import ActionTiming
from freefall.config import Config
from freefall.server.session import Session, task_report

spec = importlib.util.spec_from_file_location("rex006", ROOT / "deployment/rex-006.py")
rex = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rex)

class ReportTest(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.session = Session(Config())
        self.session.mode = "background"
        self.session.ws = object()
        self.session.emit = AsyncMock()
        self.session.fresh = AsyncMock()
        self.task = self.session.tasks.add("天气如何", activate=True)
        self.session.current = self.task.id

    async def asyncTearDown(self):
        self.session.ws = None
        await self.session.close()

    def brain(self, run):
        return SimpleNamespace(run=run, cfg=SimpleNamespace(guide=False), said=["测试天气：晴，20°C；离线虚构数据。"],
           timings=[ActionTiming(1,1,"click 2 3",dispatched_t=1.0), ActionTiming(1,2,"type private-password",extra={"verdict":"deny"})])

    async def check_receipt(self, outcome, phrase):
        status = await self.session.call("task_status", id=self.task.id)
        self.assertEqual(status["outcome"], outcome)
        report = status["report"]
        self.assertIn(phrase, report)
        self.assertIn("点击 1 次", report)
        self.assertIn("输入文字 1 次", report)
        self.assertNotIn("private-password", report)
        updates = [c.kwargs for c in self.session.emit.await_args_list if c.args == ("task.updated",)]
        self.assertEqual(updates[-1]["report"], report)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rex.show_status(status)
        self.assertIn(report, out.getvalue())
        return report

    async def test_completed(self):
        b = self.brain(AsyncMock(return_value=RunResult("done", summary="查询完成", verified_p=.9)))
        await self.session.plan(b, self.task)
        r = await self.check_receipt("completed","查询完成")
        self.assertIn("晴，20°C",r)
        self.assertIn("不代表答复事实全部独立核验",r)

    async def test_failure_keeps_partial(self):
        b = self.brain(AsyncMock(return_value=RunResult("unverified",summary="未证实的结论",error="screen changed")))
        await self.session.plan(b,self.task)
        r = await self.check_receipt("stopped","未通过完成核验")
        self.assertIn("未确认完成",r)
        self.assertIn("screen changed",r)

    async def test_question(self):
        b = self.brain(AsyncMock(return_value=RunResult("asked",summary="请问城市？")))
        await self.session.plan(b,self.task)
        await self.check_receipt("needs_input","请问城市？")

    async def test_timeout(self):
        async def run(_): raise TimeoutError
        await self.session.plan(self.brain(run),self.task)
        await self.check_receipt("stopped","超时停止")

    async def test_exception(self):
        async def run(_): raise ValueError("fixture connection closed")
        await self.session.plan(self.brain(run),self.task)
        await self.check_receipt("stopped","fixture connection closed")

    async def test_cancel(self):
        started=asyncio.Event()
        async def run(_):
            started.set()
            await asyncio.Event().wait()
        self.session.job=asyncio.create_task(self.session.plan(self.brain(run),self.task))
        await started.wait()
        await self.session.stop()
        await self.check_receipt("stopped","安全停止")

    async def test_instant_dry_run_marker(self):
        self.assertIn("模拟完成（未实际操作）",task_report("done","dry-run"))
        self.assertNotIn("实际操作成功",task_report("done","dry-run"))

    async def test_report_not_stale_on_active(self):
        self.assertNotIn("report", await self.session.call("task_status", id=self.task.id))

    async def test_report_scrubs_known_typed_value(self):
        from freefall.typed_text import remember
        synthetic = "fixture-secret-not-a-real-password"
        remember(synthetic, "password")
        text = task_report("done", "background", result=RunResult("done", summary="已输入 " + synthetic))
        self.assertNotIn(synthetic, text)
        self.assertIn("typed", text)
        self.assertIn("已输入", text)

    async def test_report_redacts_and_bounds(self):
        key = "-".join(["sk", "test", "0123456789abcdef"])
        with unittest.mock.patch.dict(os.environ, {"OPENAI_API_KEY": key}):
            txt = task_report("error", "background", result=RunResult("error", summary=key+"\x1b"+"x"*13000), reason=key)
        self.assertNotIn(key,txt)
        self.assertNotIn("\x1b",txt)
        self.assertIn("已明确截断",txt)

    async def test_refusal_details_are_localized_without_raw_url(self):
        from freefall.server.dispatch import recoverable, safe_refusal_category
        b = SimpleNamespace(said=[], timings=[
            ActionTiming(1, 1, "open https://example.invalid/private", extra={"error":"open_invalid_url: raw private payload"}),
            ActionTiming(1, 2, "open file:///private", extra={"verdict":"deny","error":"open_scheme_refused"}),
        ])
        text = task_report("stopped", "background", brain=b)
        self.assertIn("网址格式无效", text)
        self.assertIn("安全门禁拒绝", text)
        self.assertNotIn("private", text)
        self.assertTrue(recoverable("open_invalid_url", "background"))
        self.assertIsNone(recoverable("open_invalid_url", "drive"))
        self.assertIsNone(recoverable("open_scheme_refused", "background"))
        self.assertEqual(safe_refusal_category("open_invalid_url", None), "open_invalid_url")

    async def test_local_risk_keeps_original_confirmation(self):
        from freefall.safety.gate import SafetyGate
        from freefall.decide.local import LocalDecider
        from freefall.commands import Command
        cmd=Command("click",{"x":50,"y":50},"click 50 50")
        for target,context in (("查询车次样本","只查车次；不要购买"),("继续","在付款确认页面购买礼品卡"),("Continue","buy the item and pay"),("Next","delete files"),("立即购买","只查车次"),("删除文件","只查车次"),("发送消息","只查车次"),("","buy the item and pay")):
            under="button "+target if target else ""
            targets=[{"role":"AXButton","title":target}] if target else []
            gate=SafetyGate(LocalDecider(),live=True,platform="macos")
            v=await gate.assess(cmd,context=context,under=under,targets=targets)
            self.assertEqual(v.action,"confirm",(target,v.reason))
        key=Command("press",{"keys":["return"]},"press return")
        gate=SafetyGate(LocalDecider(),live=True,platform="macos")
        self.assertEqual((await gate.assess(key,context="只查车次；不要购买")).action,"confirm")
        b=SimpleNamespace(decider=LocalDecider(),said=[],timings=[])
        r=task_report("done","background",brain=b,result=RunResult("done",summary="测试结果",verified_p=.5))
        self.assertIn("无法独立核验截图中的事实",r)

    async def test_legacy_status(self):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            rex.show_status({"outcome":"stopped","notes":["legacy failure"]})
        self.assertIn("legacy failure",out.getvalue())

if __name__ == "__main__":
    unittest.main(verbosity=2)
