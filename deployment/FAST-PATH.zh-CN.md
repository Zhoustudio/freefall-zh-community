# 006 快速任务和 Rex 输入体验

## 选择成熟实现，少造轮子
- 原 Freefall 已有 instant 匹配器、原生 AX、驱动与后台执行、任务终止及回馈协议。保留这些实现和安全门禁；不建立第二个 Agent、Shell 执行器或联网服务。
- [Apple libedit 开源发行](https://github.com/apple-oss-distributions/libedit)：Rex 的系统 Python 内建 readline 后端是 libedit，直接使用其成熟终端编辑（中文自动折行、退格、光标），不另写文本编辑器、不安装依赖、不落盘输入历史。
- [Hammerspoon 的 battery 扩展](https://github.com/Hammerspoon/hammerspoon/blob/master/extensions/battery/libbattery.m) / [AX 扩展](https://github.com/Hammerspoon/hammerspoon/blob/master/extensions/axuielement/axuielement.lua)：成熟的系统查询及辅助功能例子。Hammerspoon 自身采用 MIT，但部分扩展使用私有 API；本阶段无需另安装 Lua 运行时或扩大权限，复用 macOS 已有 pmset、sysctl 和 Python 文件系统接口。只匹配有明确边界的本机查询；其他请求原样交给现有 Agent。
- 开放源码候选只是取证参考，未复制任何未经审查的外部源码。进一步涉及网页和跨应用时优先复用 Freefall 已有目标应用 AX 表与浏览器官方可访问接口，不能跨应用扩大截图/凭证读取权限。

## 真实语义
- 快读只有可信本机 Mac owner 会话才会命中。单项电量/充电状态、日期/时间、磁盘可用容量、物理内存、macOS版本、CPU型号；不接受复合请求、第二设备、天气、系统修改或任意 shell。快读失败、超时或数据无效时，保留同一任务及原请求，检查原模式、原提供商、原安全门禁后进入原完整规划流程；原路径也不可用则如实说明。取消或安全停止不可自动回退。
- 明确只读当前可见页面（价格、信息、订单状态、错误等）复用原有 Guide 规划/动作限制：保留原完整回合及时间上限，不开启浏览器导航或点击、不降低屏幕防护。其他自然语言任务按原规划流处理。
- Rex 继承 Freefall 当前选定的模式。操控模式可直接操作前台（仍服从既有明确授权、接管/停止及高风险确认）；后台模式不抢用户鼠标。
- 速度滑块不得缩短原应用响应时间窗口或强制精简复杂规划；只在已证明无损的路径减少重复操作，不跳过安全检查、视觉生效核验，失败不盲目重复。
- 单一原生结果与回馈同步到桌面、历史、Rex；等待补充与成功明确区分。长输入使用内建 readline，而非手工字符处理。多段粘贴请使用 /multi 和 /send。

## 验收
通过部署脚本的 fast-path.py：真实本机电池原生接口、匹配与负例、owner 限制、错误回馈、速度参数、24列 PTY 中文跨行退格等。主流开源项目的原生能力采用最小必要适配；通用 GUI 复杂任务速度仍受所选模型、目标应用和网络时延约束，不虚称达到 Skydive 的所有功能/速度。

