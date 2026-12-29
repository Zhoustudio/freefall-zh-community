"""Exact Mandarin instant matching against the installed parser, no model or I/O."""
from freefall.instant import match

pairs = {
    "向下滚动": "scroll down", "往上滚动。": "scroll up",
    "向下翻一页": "page down", "向上滚动一页": "page up",
    "放大页面": "zoom in", "缩小页面！": "zoom out",
    "切换到下一个标签页": "next tab", "切换到上一个标签页": "previous tab",
    "在本页查找": "find", "返回上一页": "go back",
    "前进到下一页": "go forward", "刷新网页": "reload", "新建标签页": "new tab",
}
count = 0
for platform in ("macos", "windows", "linux"):
    for chinese, english in pairs.items():
        a = match(chinese, app="Safari", platform=platform)
        b = match(english, app="Safari", platform=platform)
        assert a is not None and a == b, (chinese, platform, a, b)
        count += 1
    for chinese in ("在本页查找", "返回上一页", "前进到下一页", "刷新网页", "新建标签页"):
        for app in (None, "Mail", "Xcode"):
            assert match(chinese, app=app, platform=platform) is None, (chinese, app)
            count += 1
for chinese in ("向下滚动然后购买", "向下滚动并点击购买", "向下滚动\n然后购买",
                "“向下滚动”", "向下滚动 100 页", "刷新网页并登录", "返回上一页，然后发送"):
    assert match(chinese, app="Safari", platform="macos") is None, chinese
    count += 1
print(f"ZH INSTANT: {count}/{count} passed")
