"""Default owner task budget: simulated time, acknowledged output only."""
import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock
import pytest

from freefall.brain.progress_budget import ProgressBudget
from freefall.clock import ActionTiming
from freefall.config import Config
from freefall.server.session import Session


def fake_brain():
    return SimpleNamespace(cfg=SimpleNamespace(max_seconds=120., max_turns=6),
        progress_callback=None, quick_read=False, killswitch=SimpleNamespace(stopped=False),
        interrupted=asyncio.Event(), timings=[], feedback=[])

def owner():
    s=Session(Config())
    s.owner=True
    s.local=False  # native-client fixture; no websocket or actual input
    s.mode="background"
    s.emit=AsyncMock()
    return s

def written(i, ack=True):
    return ActionTiming(1,i,f'answer "new synthetic observation number {i} confirmed by fixture"',dispatched_t=1,
                        extra={"answer_ack":ack})

@pytest.mark.parametrize("condition", ["remote", "local", "logged", "routine", "guide", "dry-run", "quick",
                                      "custom_seconds", "custom_turns"])
def test_nondefault_paths_keep_upstream_limits(condition):
    async def run():
        s=owner()
        try:
            b=fake_brain()
            logged=condition=="logged"
            routine=object() if condition=="routine" else None
            if condition=="remote": s.owner=False
            if condition=="local": s.local=True
            if condition in ("guide","dry-run"): s.mode=condition
            if condition=="quick": b.quick_read=True
            if condition=="custom_seconds": s.cfg.max_seconds=90
            if condition=="custom_turns": s.cfg.max_turns=11
            assert s.owner_budget(b,routine,logged) is None
            assert (b.cfg.max_seconds,b.cfg.max_turns)==(120,6)
        finally:
            await s.close()
    asyncio.run(run())


def test_ack_and_active_deadline_extend_both_clocks_without_erasing_approval_wait():
    async def run():
        s=owner()
        try:
            b=fake_brain()
            budget=s.owner_budget(b,None,False)
            assert (budget.seconds,budget.turns)==(600,40)
            assert (b.cfg.max_seconds,b.cfg.max_turns)==(600,40)
            assert s.cfg.max_seconds==120 and s.cfg.max_turns==0
            task=s.tasks.add("synthetic", activate=True)
            s.current=task.id
            s.planning=b
            loop=asyncio.get_running_loop()
            class Deadline:
                at=loop.time()+10
                def when(self): return self.at
                def expired(self): return False
                def reschedule(self,t): self.at=t
            deadline=Deadline()
            # 83s user approval already added by the upstream Drive ask.
            b.cfg.max_seconds += 83
            s.install_budget_progress(b,task,budget,deadline)
            before=deadline.at
            b.timings=[written(1,False)]
            b.progress_callback(b,39)
            assert budget.seconds==600 and deadline.at==before
            b.timings.append(written(2))
            b.progress_callback(b,39)
            assert budget.seconds==780 and budget.turns==52
            assert b.cfg.max_seconds==863 and b.cfg.max_turns==52
            assert deadline.at==before+180
            # Same ack repeated cannot extend; no expiration resurrection.
            deadline.at=loop.time()+1
            b.progress_callback(b,51)
            assert budget.seconds==780
            deadline.at=None
            b.timings.append(written(3))
            b.progress_callback(b,51)
            assert budget.seconds==780
            deadline.at=loop.time()-1
            b.progress_callback(b,51)
            assert budget.seconds==780
            deadline.at=loop.time()+1
            b.killswitch.stopped=True
            b.progress_callback(b,51)
            assert budget.seconds==780
        finally:
            s.planning=None
            await s.close()
    asyncio.run(run())


def test_ack_limit_rejects_denied_unconfirmed_and_chatter():
    b=ProgressBudget(600,40,hard_seconds=1800,hard_turns=120,step_seconds=180,step_turns=12)
    assert not b.observe([written(1,False),ActionTiming(1,2,'say "I am still working, please wait"',dispatched_t=1,extra={"answer_ack":True})],599,39)
    for i in range(20):
        b.observe([written(i+5)],b.seconds-1,b.turns-1)
    assert (b.seconds,b.turns)==(1800,120)


def test_explicit_partial_does_not_become_success():
    from test_brain import make
    brain,*_=make(['answer "第一阶段仅有虚构车次"\ndone "PARTIAL: 缺失票价"\n'])
    brain.community_quality=True
    result=asyncio.run(brain.run("虚构行程需求"))
    assert result.status=="unverified" and "缺失票价" in result.summary

@pytest.mark.parametrize("ok",[True,False])
def test_answer_ack_flag_comes_from_native_client_reply(monkeypatch,ok):
    from brain_host import as_brain_host
    from freefall.server.session import NoModel
    from test_server import ack,client,until
    as_brain_host(monkeypatch,"macos")
    async def run():
        async with client("background",target_app="FixtureApp",platform="macos",capabilities=["draw"]) as (ws,s):
            b=s.brain(model=NoModel())
            task=asyncio.create_task(b.raw(['answer "synthetic observed facts from the local mock screen"']))
            c=(await until(ws,"computer.commands"))["cmds"][0]
            await ack(ws,c,ok=ok)
            await task
            answers=[t for t in b.timings if t.command.startswith("answer")]
            assert answers
            assert (answers[0].extra.get("answer_ack") is True)==ok
    asyncio.run(run())
