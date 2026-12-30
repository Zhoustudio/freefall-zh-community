"""Local Chinese receipts; status comes from the native lifecycle, not model claims."""
from collections import Counter
from ..redact import redact
from ..typed_text import scrub as scrub_typed

_REPORT_STATUS = {
    "done": "已完成", "asked": "等待你的补充",
    "timeout": "超时停止", "stuck": "重复操作，已停止",
    "max_turns": "达到执行轮次上限", "unverified": "未通过完成核验",
    "error": "执行失败", "failed": "执行失败", "stopped": "停止执行",
    "no_change": "未观察到操作效果", "no_effect": "未观察到操作效果", "unchecked": "未取得核验结果", "not_in_front": "未在前台确认目标",
    "unknown": "未记录可靠完成证明",
    "dismissed": "手动关闭", "manual": "手动标记完成（未经核验）",
}
_REPORT_ACTIONS = {
    "open": "打开", "click": "点击", "double": "双击", "drag": "拖动",
    "scroll": "滚动", "type": "输入文字", "press": "按键",
    "move": "移动", "hold": "按住", "release": "释放",
    "inspect": "查看区域", "point": "定位", "el_click": "控件点击",
    "el_type": "控件输入", "el_press": "控件按键", "el_focus": "聚焦控件", "copy": "复制", "ax_set": "设置控件",
    "ax_date": "设置日期", "wait": "等待",
}


def _report_text(value, limit=12000):
    # Only user-facing model text and trusted end reasons; never raw action args.
    text = scrub_typed(redact(str(value or ""))).strip()
    text = "".join(c for c in text if c in "\n\t" or (ord(c) >= 32 and not 127 <= ord(c) <= 159))
    return text if len(text) <= limit else text[:limit] + "\n（内容过长，已明确截断）"


def task_report(status, mode, brain=None, result=None, reason=""):
    """One copyable, local-only receipt. Native verdict wins over model claims."""
    lines = [f"任务状态：{_REPORT_STATUS.get(status, '未确认结束')}",
             f"执行模式：{ {'dry-run': '模拟（未实际操作）', 'guide': '指导（不操作）', 'background': '后台', 'drive': '操控', 'local-read': '本机快速只读（零模型调用）', 'quick-read': '当前页面轻量读取（不操作）'}.get(mode, '未知')}"]
    if status == "done" and mode in {"dry-run", "guide"}:
        lines[0] = "任务状态：" + ("模拟完成（未实际操作）" if mode == "dry-run" else "指导完成（未实际操作）")
    spoken = []
    prior = getattr(brain, "continuation", None)
    if prior is not None and prior.findings:
        lines += ["", "此前阶段记录（模型报告，非独立核实）：", _report_text("\n".join(prior.findings))]
    for value in [*getattr(brain, "said", []), getattr(result, "summary", "")]:
        text = _report_text(value)
        if text and text not in ("done", "asked", "stopped", "answered") and text not in spoken:
            spoken.append(text)
    if spoken:
        heading = "答复与结果" if status == "done" else "需要补充" if status == "asked" else "已有答复／阶段结果（未确认完成）"
        lines += ["", heading + "：", _report_text("\n".join(spoken))]
    else:
        lines += ["", "答复与结果：未记录具体文字结论。"]
    actions, failed, causes = Counter(), Counter(), Counter()
    cause_labels = {
        "open_invalid_url": "网址格式无效（浏览器未打开该网址）",
        "open_scheme_refused": "网址协议不受支持",
        "open_not_found": "未找到指定应用或文件夹",
        "off_target_app": "操作超出当前共享应用",
        "stale_target": "操作目标已改变",
        "background_focus": "后台模式无法接管前台焦点",
        "element_disabled": "目标控件暂不可用",
    }
    for timing in getattr(brain, "timings", []):
        verb = timing.command.split(maxsplit=1)[0] if timing.command.split() else ""
        action = _REPORT_ACTIONS.get(verb)
        if not action:
            continue
        extra = timing.extra
        if extra.get("error") or extra.get("verdict") == "deny" or extra.get("skipped"):
            failed[action] += 1
            code = str(extra.get("error") or "").split(":", 1)[0]
            gate_labels = {
                "unknown_focus": "键盘目标未确认",
                "risk_confirm": "风险评分要求确认，未获得确认",
                "target_confirm": "控件或对话框风险要求确认，未获得确认",
                "not_confirmed": "操作需要确认，未获得确认",
                "hard_deny": "安全门禁拒绝",
            }
            # 0.4 exposes deny_reason. Convert only fixed categories, never
            # copy the raw target, argument, credential or page text to receipt.
            category = extra.get("gate_category")
            if category is None and extra.get("verdict") == "deny":
                why = str(extra.get("deny_reason") or "")
                if "focused element is unknown" in why:
                    category = "unknown_focus"
                elif "not confirmed" in why:
                    category = "risk_confirm" if why.startswith("risk ") else "target_confirm" if why.startswith("target is ") else "not_confirmed"
                else:
                    category = "hard_deny"
            label = gate_labels.get(category, "安全门禁拒绝") if extra.get("verdict") == "deny" else cause_labels.get(code)
            if label:
                causes[label] += 1
        elif timing.dispatched_t is not None:
            actions[action] += 1
    lines += ["", "已记录派发（不等于实际生效）：" + ("、".join(f"{name} {count} 次" for name, count in actions.items()) or "无已记录的派发动作。")]
    if failed:
        lines.append("拒绝／失败操作：" + "、".join(f"{name} {count} 次" for name, count in failed.items()))
    if causes:
        lines.append("已确认的原因：" + "；".join(f"{label}（{count}次）" for label, count in causes.items()))
    if reason:
        if reason == "Task exceeded its time limit":
            reason = "已达到任务执行时间上限。"
        lines += ["", "停止或反馈原因：" + _report_text(reason, 1200)]
    if status == "done":
        p = getattr(result, "verified_p", None)
        local_done = getattr(getattr(brain, "decider", None), "name", None) == "local"
        lines.append("核验：" + ("已从本机原生接口成功读取，不操作界面。" if mode == "local-read" else "仅依据可见内容给出答复，未执行外部操作。" if mode == "quick-read" else "本地启发式仅给出流程结束判定，无法独立核验截图中的事实；以实际来源与缺项为准。" if local_done and p is not None else "原生流程已有结束判定；不代表答复事实全部独立核验，请以来源及已披露缺项为准。" if p is not None else "原生流程已结束，未记录独立完成判定。"))
    elif status != "asked":
        lines.append("核验：不能视为任务已完成；请核对阶段结果，不自动重复执行。")
    return "\n".join(lines)
