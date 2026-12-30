import os, sys, unittest
from pathlib import Path
if not os.environ.get("FREEFALL_REPORT_PACKAGED"):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]/"src"))
from freefall.brain.progress_budget import ProgressBudget
from freefall.clock import ActionTiming

def event(text, **extra):
    return ActionTiming(1,1,text,dispatched_t=1,extra={"answer_ack": True, **extra})

class BudgetTests(unittest.TestCase):
    def test_clicks_and_chatter_do_not_extend(self):
        b=ProgressBudget(120,10)
        self.assertFalse(b.observe([event("click 1 2"),event('say "still searching, please wait"')],119,9))
        self.assertEqual((b.seconds,b.turns),(120,10))
    def test_progress_earns_bounded_extension_once(self):
        b=ProgressBudget(120,10)
        first=event('answer "fixture useful observation from source one, 10:00 and 11:05"')
        self.assertFalse(b.observe([first],10,2))
        self.assertTrue(b.observe([first],85,8))
        self.assertEqual((b.seconds,b.turns),(180,13))
        self.assertFalse(b.observe([first],179,12))
        for i in range(10):
            b.observe([event('answer "a distinct fixture observation number %d from the source"' % i)],b.seconds-1,b.turns-1)
        self.assertEqual((b.seconds,b.turns),(300,20))
    def test_long_owner_budget_still_bounded(self):
        b=ProgressBudget(600,40,hard_seconds=1800,hard_turns=120,step_seconds=180,step_turns=12)
        for i in range(20):
            b.observe([event('answer "distinct fixture evidence from actual page %d"' % i)], b.seconds-1,b.turns-1)
        self.assertEqual((b.seconds,b.turns),(1800,120))
        self.assertFalse(b.observe([event('answer "another fixture observation, no infinite extension"')],1799,119))
    def test_rejected_undispatched_stopped(self):
        b=ProgressBudget(120,10)
        text='answer "fixture evidence that was not actually delivered"'
        self.assertFalse(b.observe([event(text,error="closed"),event(text,verdict="deny"),event(text,answer_ack=False),ActionTiming(1,1,text)],115,9))
        self.assertFalse(b.observe([event(text)],119,9,stopped=True))
        self.assertEqual((b.seconds,b.turns),(120,10))
if __name__ == "__main__":unittest.main(verbosity=2)
