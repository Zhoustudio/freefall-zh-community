"""Explicit current-view queries never operate, even with real mode still acting."""
import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock
import pytest

from freefall import native_facts
from freefall.brain import RunResult
from freefall.commands import Command, QUICK_READ_VERBS, GUIDE_VERBS
from freefall.config import Config
from freefall.server.session import Session, NoModel
from freefall.server.dispatch import WireSink
from brain_host import as_brain_host


@pytest.mark.parametrize("text", ["只读取当前页面价格，不要点击", "当前屏幕显示什么", "读取当前订单状态，不要操作"])
def test_explicit_visible_queries_match(text):
    assert native_facts.current_view_query(text)


@pytest.mark.parametrize("text", ["查机票价格", "查明天车次和时间", "查当前网页价格并推荐", "点击当前网页查询价格"])
def test_real_research_not_downgraded(text):
    assert not native_facts.current_view_query(text)


def test_brain_and_sink_independently_refuse_action_and_task_creation(monkeypatch):
    as_brain_host(monkeypatch, "macos")
    async def run():
        s = Session(Config())
        s.mode = "background"
        s.platform = "macos"
        s.owner = True
        s.modes = {"background"}
        s.emit = AsyncMock()
        try:
            b = s.brain(planning=True, model=NoModel(), quick_read=True)
            assert b.cfg.guide and b.quick_read and b.pointer is None
            assert s.mode == "background"
            assert QUICK_READ_VERBS <= GUIDE_VERBS
            for verb in ("click", "press", "type", "open", "task", "note", "copy", "el_type"):
                cmd = Command(verb, {}, verb)
                assert b.refuses(cmd)
                result = await b.executor.execute(cmd, None)
                assert str(result.error).startswith("guide_mode")
            s.emit.assert_not_awaited()
            assert not s.tasks.list()
        finally:
            await s.close()
    asyncio.run(run())


@pytest.mark.parametrize("text,expected", [("只读取当前页面价格，不要点击",True),("查机票价格",False)])
def test_session_preserves_mode_and_marks_only_explicit_read(text,expected):
    async def run():
        s = Session(Config())
        s.owner = True
        s.platform = "macos"
        s.mode = "background"
        s.modes = {"background"}
        s.emit = AsyncMock()
        s.require_key = lambda _ : None
        s.fresh = AsyncMock()
        calls = []
        def planning(*args, **kwargs):
            q = kwargs.get("quick_read",False)
            calls.append(q)
            return SimpleNamespace(cfg=SimpleNamespace(guide=q), quick_read=q,
                  said=[], timings=[], run=AsyncMock(return_value=RunResult("done",summary="可见模拟结果")))
        s.planning_brain = planning
        try:
            t=await s.start(text,user=True)
            await s.job
            row=await s.call("task_status",id=t["task_id"])
            assert calls==[expected] and s.mode=="background"
            assert row["outcome"]=="completed"
            assert ("当前页面轻量读取" in row["report"])==expected
            if expected:
                assert not s.guide_history and not s._history
        finally:
            await s.close()
    asyncio.run(run())
