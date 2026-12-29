"""Bounded, local-only information queries. No model, screen, shell or write."""
import datetime
import re
import shutil
import subprocess
import unicodedata
from pathlib import Path

# Full match only: arbitrary, compound, external or mutating requests fall
# through to the ordinary agent. Never interpret request text as commands.
_PATTERNS = {
    "battery": r"(?:本机(?:是否|有没有)?正在充电|(?:本机|当前|电脑)?是否正在充电|(?:本机|电脑|当前)?(?:有没有|是否在)充电)|(?:本机|电脑|这台电脑|mac|macbook|我的电脑|当前)?(?:电池(?:剩余)?电量|剩余电量|电量|电池百分比)(?:是多少|还有多少|还剩多少|剩多少|多少|如何|怎么样|详情|状态)?|(?:what(?:'s| is) |check |show )?(?:my |this |the |mac )?battery(?: level| percent(?:age)?| status)?",
    "time": r"(?:本机|当地|本地|当前|现在)?(?:时间|几点(?:了)?|现在几点|日期|今天几号|今天的日期|日期和时间)(?:是多少|多少|是几号)?|(?:what(?:'s| is) |check |show )?(?:local |current )?(?:time|date|date and time)",
    "disk": r"(?:本机|电脑|这台电脑|mac|macbook|我的电脑|当前)?(?:(?:磁盘|硬盘|存储空间|本地存储|存储)(?:容量(?:存储)?(?:情况|详情|信息)?|存储(?:情况|详情|信息)|剩余空间|可用空间|已用空间|使用情况|剩余容量|可用容量|还有多少|剩余多少|剩余|可用|空间|情况|详情|信息)|存储空间|本地存储)(?:多少|是多少|如何|怎么样)?|(?:check |show )?(?:local |my )?(?:disk space|free disk space|storage space)",
    "memory": r"(?:本机|电脑|这台电脑|mac|macbook|我的电脑|当前)?(?:总内存|物理内存|内存容量)(?:多少|是多少)?|(?:check |show )?(?:total |physical )?memory(?: capacity)?",
    "os": r"(?:本机|电脑|当前|mac|macbook)?(?:macos|系统|操作系统)(?:的)?版本(?:是多少|多少|是什么)?|(?:check |show )?(?:macos|os|system) version",
    "cpu": r"(?:本机|电脑|当前|mac|macbook)?(?:cpu|处理器|芯片)(?:型号|名称|是什么|参数)(?:是多少|是什么)?|(?:check |show )?(?:cpu|processor) (?:model|name)",
}

def match(text):
    if len(text) > 256:
        return None
    text = unicodedata.normalize("NFKC", text).strip().lower()
    # Permit explicit concise style clauses, not arbitrary extra requests.
    text = re.sub(r"^(?:请|麻烦|帮我|只|先|快速|直接|简单|看一下|查一下|查询一下|查看一下|查查|看看|查看|查询|查|看|告诉我|显示|\s)+", "", text)
    text = re.sub(r"(?:[\s,，。.!！?？]*(?:一句话(?:回答)?|只告诉我(?:结果)?|直接回答|不要分析|不用分析|不需要分析|无需分析|不用展开|不要展开|仅返回结果|不要思考|不要操作电脑|请简短回答))*[\s,，。.!！?？]*$", "", text)
    for kind, pattern in _PATTERNS.items():
        if re.fullmatch(pattern, text, re.I):
            return kind
    return None

def _run(argv):
    result = subprocess.run(argv, check=True, capture_output=True, text=True,
                            timeout=2, env={"PATH":"/usr/bin:/bin:/usr/sbin:/sbin", "LC_ALL":"C"})
    return result.stdout

def read(kind):
    """Return a verified observation and source. Raise on unknown data."""
    if kind == "battery":
        raw = _run(["/usr/bin/pmset", "-g", "batt"])
        # Internal battery only. Do not confuse external UPS or accessories.
        found = re.search(r"(?m)^\s*-?InternalBattery[^\n]*?\b(\d{1,3})%;\s*([^\n]+)", raw)
        if not found or not 0 <= int(found[1]) <= 100:
            raise ValueError("系统未报告本机电池百分比")
        details = found[2].strip().lower()
        if re.search(r"\bpresent:\s*false\b", details):
            raise ValueError("系统未报告本机电池百分比")
        fields = [part.strip() for part in re.sub(r"\s+present:\s*true\s*$", "", details).split(";")]
        charge = fields[0]
        # New macOS pmset reports the AC attachment as a separate field,
        # e.g. "AC attached; not charging present: true". The charger
        # attachment alone is not evidence of charging.
        if charge == "ac attached":
            charge = fields[1] if len(fields) > 1 else ""
        status = {"charging":"正在充电", "discharging":"正在使用电池", "charged":"已充满",
                  "not charging":"未充电", "finishing charge":"接近充满"}.get(charge)
        if status is None:
            raise ValueError("系统未报告可识别的充电状态")
        return f"本机电量 {found[1]}%，{status}。", "macOS 电源状态（pmset）"
    if kind == "time":
        return datetime.datetime.now().astimezone().strftime("本机当前时间：%Y年%m月%d日 %H:%M:%S %Z。"), "本机系统时钟"
    if kind == "disk":
        value = shutil.disk_usage(Path.home())
        if value.total <= 0 or min(value.free, value.used) < 0 or value.free + value.used > value.total:
            raise ValueError("系统未报告一致的磁盘容量")
        return (f"本机用户数据卷：可用 {value.free / 10**9:.1f} GB（{value.free / 1024**3:.1f} GiB），"
                f"已用 {value.used / 10**9:.1f} GB，总容量 {value.total / 10**9:.1f} GB（{value.total / 1024**3:.1f} GiB）。"
                "与 Finder 的可清除空间统计口径可能不同。", "本机文件系统")
    if kind == "memory":
        value = int(_run(["/usr/sbin/sysctl", "-n", "hw.memsize"]).strip())
        if value <= 0: raise ValueError("系统未报告物理内存")
        return f"本机物理内存容量 {value / 1024**3:g} GiB。", "macOS 硬件信息（sysctl）"
    if kind == "os":
        import platform
        version = platform.mac_ver()[0]
        if not re.fullmatch(r"\d+(?:\.\d+){0,3}", version): raise ValueError("系统未报告版本")
        return f"本机 macOS {version}。", "本机操作系统"
    if kind == "cpu":
        model = _run(["/usr/sbin/sysctl", "-n", "machdep.cpu.brand_string"]).strip()
        if not model or not model.isprintable() or len(model) > 256: raise ValueError("系统未报告处理器型号")
        return f"本机处理器：{model}。", "macOS 硬件信息（sysctl）"
    raise ValueError("未知本机信息类型")


def current_view_query(text):
    """Read an existing screen, not a request to navigate or act.
    Conservative full match; new/compound intents retain ordinary planning.
    """
    if len(text) > 180:
        return False
    text = unicodedata.normalize("NFKC", text).strip().lower()
    # Do not silently convert ordinary page/price searches into Guide mode.
    # Explicit screenshot/visible-only requests or no-action clauses only.
    explicit = bool(re.search(r"(?:不要点击|不点击|不要操作|只读取|不打开其他网页|不要打开其他网页|当前屏幕显示什么|当前屏幕上有什么|visible screen|without clicking|read only)", text))
    if not explicit:
        return False
    text = re.sub(r"^(?:请|麻烦|帮我|只|快速|直接|简单|\s)+", "", text)
    text = re.sub(r"(?:[\s,，。.!！?？]*(?:一句话(?:回答)?|直接回答|不要分析|不用分析|不展开|不要展开|不要点击|不点击|不要操作|不要打开其他网页|不打开其他网页|只读取))*[\s,，。.!！?？]*$", "", text)
    target = r"(?:当前|现在|这个|本)(?:的)?(?:页面|网页|屏幕|窗口|界面|文档)"
    content = r"(?:显示的?|上(?:的)?|里(?:的)?|的)?(?:订单状态|订单信息|价格|金额|余额|标题|内容|文字|文本|信息|日期|时间|温度|错误|报错|提示|状态|这段话|有什么|写了什么|显示什么|是什么|是什么内容|是否成功|是否完成)?(?:是多少|多少|如何|是什么|怎么样)?"
    chinese = r"(?:读取|查看|看一下|看看|查一下|检查|识别|解释|总结|告诉我|看|读)?" + target + content
    current_order = r"(?:读取|查看|看一下|看看|告诉我|检查)(?:当前|这个)订单(?:的)?(?:状态|金额|价格)"
    english = r"(?:read|show|summarize|check|what is on|what is the) (?:the )?(?:current|visible|this) (?:page|screen|window|document)(?: (?:price|status|text|title|contents|error|information))?"
    return bool(re.fullmatch(chinese, text) or re.fullmatch(current_order, text) or re.fullmatch(english, text))
