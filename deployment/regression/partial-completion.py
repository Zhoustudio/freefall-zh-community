import asyncio, importlib.util, os, sys, unittest
from pathlib import Path
root=Path(__file__).resolve().parents[2]
if not os.environ.get("FREEFALL_REPORT_PACKAGED"):
    sys.path.insert(0,str(root/"src"))
spec=importlib.util.spec_from_file_location("brain_test_fixture",root/"tests/test_brain.py")
fixture=importlib.util.module_from_spec(spec);spec.loader.exec_module(fixture)

class PartialTests(unittest.TestCase):
    def test_explicit_partial_is_not_done(self):
        b, _, _, _=fixture.make(['done "PARTIAL: fixture return price missing"\n'])
        b.quality_feedback=True
        result=asyncio.run(b.run("compare three fictional routes"))
        self.assertEqual(result.status,"unverified")
        self.assertIn("return price missing",result.summary)
    def test_original_done_unchanged(self):
        b, _, _, _=fixture.make(['done "fixture complete"\n'])
        b.quality_feedback=True
        result=asyncio.run(b.run("ordinary test"))
        self.assertEqual(result.status,"done")
    def test_progress_is_not_question(self):
        b, _, _, _=fixture.make(['say "已确认朝里滑雪专线。我再查不用预约的普通公交。"\n', 'answer "fixture 08:40, 1000 JPY"\ndone "fixture complete"\n'])
        b.quality_feedback=True
        result=asyncio.run(b.run("compare two fictional routes"))
        self.assertEqual(result.status,"done")
        self.assertEqual(result.turns,2)
    def test_real_question_still_hands_over(self):
        b, _, _, _=fixture.make(['say "我再查车票，请告诉我乘车人数。"\n'])
        b.quality_feedback=True
        self.assertEqual(asyncio.run(b.run("prepare fictional order")).status,"asked")
    def test_progress_streak_is_bounded(self):
        b, _, _, _=fixture.make(['say "PROGRESS: 我再查。"\n']*3)
        b.quality_feedback=True
        self.assertEqual(asyncio.run(b.run("fixture stalled")).status,"unverified")
    def test_non_owner_original_behavior(self):
        b, _, _, _=fixture.make(['done "PARTIAL: literal text"\n'])
        result=asyncio.run(b.run("old protocol"))
        self.assertEqual(result.status,"done")
class FocusTests(unittest.TestCase):
    def test_only_one_plain_return_can_defer(self):
        from freefall.server.dispatch import may_defer_browser_return
        from freefall.safety.gate import Verdict
        from freefall.commands import parse_line
        from types import SimpleNamespace
        s=SimpleNamespace(owner=True, mode="drive", stopping=False,
                          guard_tripped=lambda:False,state={"frontmost_bundle":"com.apple.Safari"})
        cmd=parse_line("press return")
        v=Verdict("confirm", "the focused element is unknown")
        self.assertTrue(may_defer_browser_return(cmd,v,s,quality_feedback=True,used=False))
        for vv in (Verdict("deny",v.reason),Verdict("confirm","risk 0.9"),Verdict("allow",v.reason)):
            self.assertFalse(may_defer_browser_return(cmd,vv,s,quality_feedback=True,used=False))
        self.assertFalse(may_defer_browser_return(cmd,v,s,quality_feedback=True,used=True))
        self.assertFalse(may_defer_browser_return(cmd,v,s,quality_feedback=False,used=False))
        self.assertFalse(may_defer_browser_return(parse_line("press cmd+return"),v,s,quality_feedback=True,used=False))
        s.state["frontmost_bundle"]="com.apple.mail"
        self.assertFalse(may_defer_browser_return(cmd,v,s,quality_feedback=True,used=False))
    def test_real_session_finalization_defer_never_sends_or_approves(self):
        from freefall.server.session import Session
        from freefall.config import Config
        from freefall.commands import parse_line
        from freefall.safety.gate import Verdict
        from freefall.providers.fake import FakeProvider
        from unittest.mock import AsyncMock
        async def exercise():
            s=Session(Config());s.owner=True;s.mode="drive";s.platform="macos"
            s.state["frontmost_bundle"]="com.apple.Safari";s.emit=AsyncMock();s.cmd_id="c_000000000001"
            try:
                b=s.brain(planning=True,model=FakeProvider(script="done"))
                # Use the actual gate finalization and record whether the
                # confirmation handler is called. No OS events or network.
                b.gate.confirmations=True
                b.gate.confirm=AsyncMock(return_value=False)
                v=Verdict("confirm","the focused element is unknown")
                cmd=parse_line("press return")
                got=await b._finalize(cmd,v)
                self.assertEqual(got.action,"deny")
                self.assertTrue(b._focus_reobserved)
                self.assertTrue(b._focus_reobserve_pending)
                b.gate.confirm.assert_not_called()
                b._focus_reobserve_pending=False
                # A second attempt goes through original decision.
                got=await b._finalize(cmd,Verdict("confirm","the focused element is unknown"))
                self.assertEqual(got.action,"deny")
                self.assertFalse(b._focus_reobserve_pending)
            finally: await s.close()
        asyncio.run(exercise())
if __name__ == "__main__":unittest.main(verbosity=2)
