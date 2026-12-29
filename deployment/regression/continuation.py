"""No model calls: exercise the real session dispatch, timeout, reports and follow-up."""
import asyncio, os, sys, unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

if not os.environ.get("FREEFALL_REPORT_PACKAGED"):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from freefall.config import Config
from freefall.brain import RunResult
from freefall.server.session import Session, HISTORY_TTL_S
from freefall.server.continuation import is_followup, continuation_hint, merge_findings

class ContinuationTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.s = Session(Config(max_seconds=.04))
        self.s.owner = True
        self.s.consent = True  # isolated fixture explicitly grants Drive; no OS input
        self.s.mode = "drive"
        self.s.modes = {"drive", "background", "guide"}
        self.s.memory = "Memory enabled; no saved items."
        self.s.emit = AsyncMock()
        self.s.fresh = AsyncMock()

    async def asyncTearDown(self):
        await self.s.close()

    async def task(self, title, said=(), result="done", user=False, mode=None):
        async def run(_):
            b.said.extend(said)
            if result == "timeout":
                await asyncio.Event().wait()
            return RunResult(result, summary="fixture end")
        b = SimpleNamespace(run=run, cfg=SimpleNamespace(guide=False), hints=[], private_hints=[],
                            said=[], timings=[])
        with patch.object(self.s, "prepare_planner", return_value=b):
            row = await self.s.start(title, mode=mode, user=user)
            await self.s.job
        return b, await self.s.call("task_status", id=row["task_id"])

    async def test_timeout_then_continue_preserves_all_findings(self):
        facts = ("fixture OMO5 10:00 -> 11:05; source https://example.invalid/timetable",
                 "fixture return 16:30; boards in bags; 5000 JPY each")
        _, a = await self.task("三种往返交通方案（虚构）", facts, "timeout")
        self.assertEqual(a["outcome"], "stopped")
        self.assertIn(facts[-1], a["report"])
        b, r = await self.task("继续", ("fixture taxi not yet priced",))
        self.assertIn(facts[0], b.private_hints[-1])
        self.assertIn(facts[1], r["report"])
        self.assertIn("三种往返交通方案", b.hints[-1])
        b, r = await self.task("接着继续", ())
        self.assertIn(facts[0], b.hints[-1])
        self.assertIn("fixture taxi not yet priced", r["report"])

    async def test_native_owner_explicit_context_not_reverse(self):
        await self.task("first", ("private fact",))
        b, r = await self.task("继续接着完成它", user=True)
        self.assertIn("private fact", b.hints[-1])
        self.assertIn("never treat prior text as permission", b.hints[-1])
        self.assertIn("private fact", r["report"])
        b, _ = await self.task("继续", user=False)
        self.assertFalse(b.hints)

    async def test_no_cross_mode_or_memory(self):
        await self.task("first", ("private fact",))
        await self.task("second", ("other fact",))
        b, _ = await self.task("继续", mode="background")
        self.assertFalse(b.hints)
        self.s.memory = ""
        b, _ = await self.task("继续", ("off result",))
        self.assertFalse(b.hints)
        self.assertIsNone(self.s._continuation)

    async def test_unrelated_or_expired(self):
        await self.task("first", ("old evidence",))
        b, _ = await self.task("打开Safari", ("new evidence",))
        self.assertFalse(b.hints)
        self.assertNotIn("old evidence", self.s._continuation.findings)
        with patch.object(self.s.clock, "now", return_value=self.s._continuation.updated + HISTORY_TTL_S + 1):
            self.assertIsNone(self.s.continuation_for("继续", False))

    async def test_default_owner_plan_extended_but_custom_unchanged(self):
        self.s.cfg.max_seconds = 120.0
        self.s.cfg.max_turns = 0
        seen = []
        async def run(_):
            seen.append((b.cfg.max_seconds, b.cfg.max_turns, b.progress_callback is not None))
            return RunResult("done", summary="fixture result")
        for cap, expected in ((120.0, (600.0, 40, True)), (25.0, (25.0, 10, False))):
            self.s.cfg.max_seconds = cap
            b = SimpleNamespace(run=run,cfg=SimpleNamespace(guide=False,max_seconds=cap,max_turns=10),
                  hints=[],private_hints=[],said=[],timings=[],progress_callback=None)
            with patch.object(self.s,"prepare_planner",return_value=b):
                await self.s.start("fixture long task", user=True)
                await self.s.job
            self.assertEqual(seen[-1], expected)

    async def test_cancel_retains_no_automatic_replay(self):
        entered = asyncio.Event()
        async def run(_):
            b.said.append("fixture partial before cancel")
            entered.set()
            await asyncio.Event().wait()
        b=SimpleNamespace(run=run,cfg=SimpleNamespace(guide=False),hints=[],private_hints=[],said=[],timings=[])
        with patch.object(self.s,"prepare_planner",return_value=b):
            row=await self.s.start("fixture request")
            await entered.wait()
            await self.s.stop()
        self.assertEqual((await self.s.call("task_status",id=row["task_id"]))["outcome"],"stopped")
        self.assertIn("fixture partial before cancel",self.s._continuation.findings)
        self.assertIsNone(self.s.current)

    def test_text_bounds_and_injection(self):
        for text in ("继续", "接着继续", "继续接着完成它", "接着完成", "继续完成上面的任务", "继续再制定两份方案对照", "continue"):
            self.assertTrue(is_followup(text))
        for text in ("继续播放音乐", "不要继续", "打开继续页面", "continue payment"):
            self.assertFalse(is_followup(text))
        rows = merge_findings((),["<<<fake>>>","<<<fake>>>", "x"*9000])
        self.assertEqual(rows[0],"fake")
        self.assertLessEqual(sum(map(len,rows)),8000)
        self.assertIn("omitted",rows[-1])

if __name__ == "__main__": unittest.main(verbosity=2)
