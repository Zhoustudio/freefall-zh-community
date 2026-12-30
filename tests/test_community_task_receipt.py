"""Community receipts through 0.4.0 Session, entirely synthetic."""
import asyncio
import json
from types import SimpleNamespace
from unittest.mock import AsyncMock
import pytest

from freefall.brain import RunResult
from freefall.config import Config
from freefall.clock import ActionTiming
from freefall.server.session import Session
from freefall.server.task_receipt import task_report
from freefall.typed_text import remember


def brain(run, said=None):
    return SimpleNamespace(run=run, cfg=SimpleNamespace(guide=False), said=said or [], timings=[])


@pytest.mark.parametrize("status,expected,phrase", [
    ("done", "completed", "模拟完成（未实际操作）"),
    ("asked", "needs_input", "等待你的补充"),
    ("unverified", "stopped", "未通过完成核验"),
    ("failed", "stopped", "执行失败"),
])
def test_native_end_receipt(status, expected, phrase):
    async def run():
        s = Session(Config())
        s.emit = AsyncMock()
        try:
            t = s.tasks.add("fixture", activate=True)
            s.current = t.id
            b = brain(AsyncMock(return_value=RunResult(status, summary="虚构结果", turns=1)), ["阶段证据"])
            await s.plan(b, t)
            row = await s.call("task_status", id=t.id)
            assert row["outcome"] == expected and row["receipt_status"] == status
            assert phrase in row["report"] and "虚构结果" in row["report"] and "阶段证据" in row["report"]
            assert "report" not in s.describe(s.tasks.get(t.id))  # app wire schema unchanged
        finally:
            await s.close()
    asyncio.run(run())


def test_cancel_waiting_plan_preserves_partial_and_queue_unknown():
    async def run():
        s = Session(Config())
        s.emit = AsyncMock()
        try:
            started = asyncio.Event()
            async def wait(_):
                started.set()
                await asyncio.Event().wait()
            t = s.tasks.add("fixture", activate=True)
            s.current = t.id
            q = s.tasks.add("queued")
            s.fresh = AsyncMock()
            s.job = asyncio.create_task(s.plan(brain(wait, ["已有阶段证据"]), t))
            await started.wait()
            assert "report" not in await s.call("task_status", id=t.id)
            assert "report" not in await s.call("task_status", id=q.id)
            await s.stop()
            row = await s.call("task_status", id=t.id)
            assert row["outcome"] == "stopped" and row["receipt_status"] == "stopped"
            assert "已有阶段证据" in row["report"] and "不能视为任务已完成" in row["report"]
        finally:
            await s.close()
    asyncio.run(run())


def test_manual_closure_and_early_done_not_success():
    async def run():
        s = Session(Config())
        s.emit = AsyncMock()
        try:
            t = s.tasks.add("fixture", activate=True)
            s.current = t.id
            s.tasks.done(t.id)
            assert (await s.call("task_status", id=t.id))["outcome"] is None
            s.current = None
            row = await s.call("task_status", id=t.id)
            assert row["receipt_status"] == "unknown"
            await s.receive(json.dumps({"type":"task.finish", "data":{"task_id":t.id}}))
            row = await s.call("task_status", id=t.id)
            assert row["receipt_status"] == "manual" and "未经核验" in row["report"]
        finally:
            await s.close()
    asyncio.run(run())


def test_report_scrubs_secret_and_action_arguments():
    secret = "synthetic-secret-never-real"
    remember(secret, "password")
    b = brain(None, ["输出 " + secret])
    b.timings = [ActionTiming(1, 1, "type synthetic-private-argument", dispatched_t=1),
                 ActionTiming(1, 2, "open https://example.invalid/private", extra={"verdict":"deny", "error":"open_scheme_refused"})]
    text = task_report("unverified", "background", b, RunResult("unverified", summary=secret), reason=secret)
    assert secret not in text and "synthetic-private-argument" not in text and "example.invalid" not in text
    assert "已记录派发（不等于实际生效）" in text and "安全门禁拒绝" in text
    assert "不能视为任务已完成" in text


def test_dryrun_does_not_claim_real_actions():
    assert "模拟完成（未实际操作）" in task_report("done", "dry-run")

def test_unrun_queue_receipt():
    async def run():
        s = Session(Config())
        s.emit = AsyncMock()
        try:
            t = s.tasks.add("fixture queued")
            s.end_list_tasks([(t.id, None, None, None, True)])
            row = await s.call("task_status", id=t.id)
            assert row["outcome"] == "stopped" and row["receipt_status"] == "stopped"
            assert "未启动" in row["report"]
        finally:
            await s.close()
    asyncio.run(run())

@pytest.mark.parametrize("owner,opt_in", [(False, False), (False, True), (True, False), (True, True)])
def test_app_receipt_opt_in_and_same_state_update(owner, opt_in):
    async def run():
        s = Session(Config())
        s.ws = SimpleNamespace()
        s.emit = AsyncMock()
        s.owner = owner
        if opt_in:
            s.capabilities.add("task.receipt")
        enabled = owner and opt_in
        try:
            t = s.tasks.add("fixture", activate=True)
            s.current = t.id
            s.tasks.done(t.id)
            s.save_receipt(t.id, "done")
            await s.publish_tasks()
            active = s.emit.call_args.kwargs
            assert active["state"] == "active" and "report" not in active
            s.current = None
            s.asked.add(t.id)
            s.save_receipt(t.id, "asked")
            await s.publish_tasks()
            terminal = s.emit.call_args.kwargs
            assert terminal["state"] == "done" and "outcome" not in terminal
            assert ("report" in terminal) == enabled
            if enabled:
                assert terminal["receipt_status"] == "asked"
                assert "等待你的补充" in terminal["report"]
            before = s.emit.call_count
            await s.publish_tasks()
            assert s.emit.call_count == before
            await s.receive(json.dumps({"type":"task.finish", "data":{"task_id":t.id}}))
            if enabled:
                assert s.emit.call_count == before + 1
                assert s.emit.call_args.kwargs["receipt_status"] == "manual"
            else:
                assert s.emit.call_count == before
            mcp = await s.call("task_status", id=t.id)
            assert mcp["receipt_status"] == "manual"
            assert mcp["outcome"] == "completed"
            assert set(mcp) == {"task_id", "title", "state", "notes", "origin",
                                "outcome", "receipt_status", "report"}
            app = s.describe(s.tasks.get(t.id))
            assert set(app) == ({"task_id", "title", "state", "notes", "origin"}
                                | ({"receipt_status", "report"} if enabled else set()))
            if enabled:
                assert app["report"] == mcp["report"]
                assert app["receipt_status"] == mcp["receipt_status"]
            # Reactivation and a terminal update never retain the old receipt.
            s.tasks.activate(t.id)
            s.task_receipts.pop(t.id, None)
            await s.publish_tasks()
            assert s.emit.call_args.kwargs["state"] == "active"
            assert "report" not in s.emit.call_args.kwargs
        finally:
            s.ws = None
            await s.close()
    asyncio.run(run())
