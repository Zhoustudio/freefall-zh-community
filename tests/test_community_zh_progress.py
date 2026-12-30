"""Conservative Chinese narration: genuine requests stay asks; no extra acts."""
import asyncio
from types import SimpleNamespace
import pytest
from freefall.brain import say_turn
from freefall.clock import ActionTiming
from freefall.server.task_receipt import task_report
from test_brain import make

@pytest.mark.parametrize("line", ["我会继续查询合适的车次。","我再核对价格","接下来我会搜索其他资料","我正在查看模拟网页"])
def test_clear_zh_progress(line):
    assert say_turn.zh_progress_only([line])
    assert say_turn.narration([line],"虚构查价",False,zh_strict=True)

@pytest.mark.parametrize("line", ["请您选择日期","请确认是否付款","需要您提供验证码","我会继续查询但需要您确认",
                                 "用哪一种方式","我能否继续","我会再查因为无法访问",
                                 "已经查到价格为100元","没有查到合适的车次","我会继续查询，请确认订单"])
def test_zh_questions_blockers_and_actual_answers_are_not_progress(line):
    assert not say_turn.zh_progress_only([line])
    assert not say_turn.narration([line],"虚构需求",False,zh_strict=True)

def test_noncommunity_and_other_language_keep_upstream_behavior():
    assert say_turn.narration(["Draft saved."],"save draft",False,zh_strict=True)
    assert not say_turn.narration(["Please confirm"],"save draft",False,zh_strict=True)
    assert say_turn.narration(["次に確認します"],"find",False,zh_strict=True)

def test_progress_once_retry_then_answer():
    b,provider,*_=make(['say "我会继续查询合适的车次。"\n','answer "已取得虚构车次"\ndone "完成模拟查询"\n'],max_turns=5)
    b.community_quality=True
    result=asyncio.run(b.run("虚构车次查询任务"))
    assert result.status=="done" and len(provider.calls)==2

def test_repeated_progress_reports_incomplete_not_waiting():
    b,provider,*_=make(['say "我会继续查询合适的车次。"\n','say "我再核对价格"\n'],max_turns=5)
    b.community_quality=True
    result=asyncio.run(b.run("虚构车次查询任务"))
    assert result.status=="unverified" and len(provider.calls)==2
    assert "未取得最终结果" in result.summary

def test_real_ask_without_question_mark_does_not_get_retried():
    b,provider,*_=make(['say "请您选择日期"\n','done "unexpected"\n'],max_turns=5)
    b.community_quality=True
    result=asyncio.run(b.run("虚构车次查询任务"))
    assert result.status=="asked" and len(provider.calls)==1

def test_denial_reason_is_only_fixed_category():
    b=SimpleNamespace(said=[], timings=[
      ActionTiming(1,1,"type synthetic-private-text",extra={"verdict":"deny","deny_reason":"focused element is unknown (not confirmed): synthetic-private-target"}),
      ActionTiming(1,2,"click 1 2",extra={"verdict":"deny","deny_reason":"risk high (not confirmed)"}),
    ])
    report=task_report("stopped","background",b)
    assert "键盘目标未确认" in report and "风险评分要求确认" in report
    assert "synthetic-private" not in report
