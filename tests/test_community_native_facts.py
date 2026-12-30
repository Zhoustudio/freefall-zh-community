"""Six strict local reads and original-planner fallback; all facts fictitious."""
import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch
import pytest

from freefall import native_facts
from freefall.brain import RunResult
from freefall.config import Config
from freefall.server.session import Session

QUERIES = [
    ("只查一下本机电池剩余电量，一句话回答，不要分析", "battery"),
    ("现在几点了", "time"),
    ("查询一下本机存储情况", "disk"),
    ("物理内存多少", "memory"),
    ("本机操作系统版本是什么", "os"),
    ("本机处理器型号", "cpu"),
]

def fixture():
    s = Session(Config())
    s.owner = True
    s.platform = "macos"
    s.mode = "background"
    s.modes = {"background", "dry-run"}
    s.emit = AsyncMock()
    return s

@pytest.mark.parametrize("text,kind", QUERIES)
def test_exact_native_reads_do_not_build_a_model(text, kind):
    async def run():
        s = fixture()
        try:
            with patch.object(native_facts, "read", return_value=("虚构结果", "模拟系统来源")) as read,                     patch.object(s, "require_key", side_effect=AssertionError("no provider")),                     patch.object(s, "planning_brain", side_effect=AssertionError("no planner")):
                t = await s.start(text, user=True, typed=True)
                await s.job
                got = await s.call("task_status", id=t["task_id"])
                assert got["outcome"] == "completed" and got["receipt_status"] == "done"
                assert "零模型调用" in got["report"] and "模拟系统来源" in got["report"]
                assert got["origin"] == "user" and t["task_id"] in s.typed_tasks
                assert len(s.tasks.list()) == 1
                read.assert_called_once_with(kind)
        finally:
            await s.close()
    asyncio.run(run())


@pytest.mark.parametrize("kwargs", [{}, {"provider":"fake"}, {"key":True}])
def test_non_owner_or_explicit_provider_or_reactivation_stays_original(kwargs):
    async def run():
        s = fixture()
        try:
            args = dict(kwargs)
            s.owner = bool(args)
            if args.get("key"):
                args["key"] = s.tasks.add("电量").id
            with patch.object(native_facts, "read", side_effect=AssertionError("not local path")),                     patch.object(s, "require_key", side_effect=ValueError("ordinary route")):
                with pytest.raises(ValueError, match="ordinary route"):
                    await s.start("电量", **args)
        finally:
            await s.close()
    asyncio.run(run())


@pytest.mark.parametrize("text", ["查询电量并给我订票", "查询网页电价", "帮我关闭电脑", "查电量和内存", "电池充满后关机"])
def test_compound_or_mutating_nonmatch(text):
    assert native_facts.match(text) is None


@pytest.mark.parametrize("reading", [ValueError("unavailable"), TimeoutError("timeout"), ("", "source"), ("result", "")])
def test_failed_fact_falls_back_to_full_planner_same_id(reading):
    async def run():
        s = fixture()
        s.fresh = AsyncMock()
        b = SimpleNamespace(cfg=SimpleNamespace(guide=False), said=[], timings=[],
                            run=AsyncMock(return_value=RunResult("done", summary="原始规划模拟结果")))
        try:
            opts = {"side_effect": reading} if isinstance(reading, Exception) else {"return_value":reading}
            with patch.object(native_facts, "read", **opts), patch.object(s,"require_key") as check,                     patch.object(s,"planning_brain",return_value=b) as make:
                t = await s.start("电量", user=True, typed=True)
                await s.job
                row = await s.call("task_status", id=t["task_id"])
                assert row["outcome"] == "completed" and row["receipt_status"] == "done"
                assert "原始规划模拟结果" in row["report"] and "执行模式：后台" in row["report"]
                assert len(s.tasks.list()) == 1 and row["origin"] == "user"
                assert b.typed_task
                b.run.assert_awaited_once_with("电量")
                check.assert_called_once()
                make.assert_called_once()
        finally:
            await s.close()
    asyncio.run(run())


def test_missing_provider_fallback_stops_and_no_duplicate():
    async def run():
        s = fixture()
        try:
            with patch.object(native_facts,"read",side_effect=ValueError("missing")),                     patch.object(s, "require_key",side_effect=ValueError("missing provider")) as check:
                t = await s.start("电量")
                await s.job
                row = await s.call("task_status", id=t["task_id"])
                assert row["outcome"] == "stopped" and row["receipt_status"] == "error"
                assert "原始方式也无法启动" in row["report"]
                assert len(s.tasks.list()) == 1
                check.assert_called_once()
        finally:
            await s.close()
    asyncio.run(run())


def test_guard_prevents_read_and_planner():
    async def run():
        s = fixture()
        try:
            with patch.object(s,"guard_tripped",return_value=True), patch.object(native_facts,"read") as read,                     patch.object(s,"planning_brain") as planner:
                t = await s.start("电量")
                await s.job
                row = await s.call("task_status", id=t["task_id"])
                assert row["outcome"] == "stopped"
                read.assert_not_called()
                planner.assert_not_called()
        finally:
            await s.close()
    asyncio.run(run())


def test_cancellation_never_falls_back():
    async def run():
        s = fixture()
        entered = asyncio.Event()
        async def read(*args):
            entered.set()
            await asyncio.Event().wait()
        try:
            with patch("freefall.server.session.asyncio.to_thread", side_effect=read),                     patch.object(s, "planning_brain") as planner:
                t = await s.start("电量")
                await entered.wait()
                await s.stop()
                row = await s.call("task_status", id=t["task_id"])
                assert row["outcome"] == "stopped" and "查询已取消" in row["report"]
                planner.assert_not_called()
        finally:
            await s.close()
    asyncio.run(run())
