# Freefall 中文增强版 · Zhoustudio 社区维护版

> Independent, unofficial Chinese community edition based on [Freefall by Walid Boulanouar and contributors](https://github.com/walidboulanouar/freefall). 非官方衍生项目，与 Freefall 原作者和 OpenAI 无隶属、授权或背书关系。

本中文增强版源自上游 v0.3.0，本次安全版已回补上游 v0.3.2 源码与测试，保留原设计与 MIT 许可，包含简体中文界面、普通话指令、书面任务回馈、任务历史和 Rex 本机入口、日期控件及复杂任务的有界改进。完整功能效果取决于模型、系统权限和目标应用，不保证达到 Skydive 或最新版上游的所有能力。

## 与上游 Freefall v0.3.0 的差异

这里比较固定的 v0.3.0，而不是上游不断更新的最新版。原项目已有语音、屏幕理解、四种操作模式、任务历史、MCP、模型路由及安全确认；本社区版不冒领上述能力。

| 方面 | 上游 v0.3.0 | 中文社区增强 |
|---|---|---|
| 操作界面 | 英文为主、原生 macOS 菜单及设置 | 简体中文界面、设置与快捷入口 |
| 中文交互 | 原有多语言语音识别和 zh 设置 | 精确中文短指令、本地语言回馈，保留原模型与语音路径 |
| 任务结果 | 原有可见答复和历史 | 可复制中文书面任务收据，区分完成、部分完成、待补充、停止及核验限制 |
| Rex 终端 | 原有原生控制接口和MCP | 复用同一用户的本机接口，中文输入、状态、等待、停止，窄窗口表格保留全部内容 |
| 快速查询 | 原有规划与原生动作链路 | 明确的本机只读查询（电量、时间、存储等）优先原生读取；不准确则回退原规划 |
| 复杂任务 | 原有限时、规划及终态判断 | 在原安全边界内按已交付进展有界延续，明确缺项与真实来源，不用提前停止换速度 |
| 浏览器日期 | 原有AX/后台控件操作 | 精确日期分段、焦点和写后读取验证；无法核验时停止，非所有网页保证成功 |
| 使用安全 | 原有授权、确认、双Esc停止和模式隔离 | 保留原判据；修复停止后输入栅栏、可恢复就绪快捷键，额外如实显示拒绝/失败 |
| 安装与更新 | 官方发行与上游签名更新机制 | 独立社区发行及固定上游DMG构建；不自动安装未经社区签名的更新 |

未扩展系统级权限、未要求使用维护者账号、未宣称超过上游最新版本。部分真实网页和不同设备场景仍需使用者确认。

## 下载与安装（选择你的系统）

**可信下载来源：** 本社区维护版只从 [Zhoustudio 社区 Releases](https://github.com/Zhoustudio/freefall-zh-community/releases) 下载对应版本并核对 SHA256SUMS；如需原作者正式版，请访问 [原作者 Freefall Releases](https://github.com/walidboulanouar/freefall/releases) 或 https://freefall.run 。两者不是同一发行，不混用校验文件。遇到仿冒社区项目可在 [社区 Issues](https://github.com/Zhoustudio/freefall-zh-community/issues) 提醒维护者；原作者项目问题向上游反馈。

| 目标平台 | 安装包 | 发行与验收范围 |
|---|---|---|
| Apple Silicon Mac（macOS 14+） | [下载 DMG](https://github.com/Zhoustudio/freefall-zh-community/releases/download/v0.3.2-zh-community.1/Freefall-ZH-macOS-arm64.dmg) · [说明及校验](https://github.com/Zhoustudio/freefall-zh-community/releases/tag/v0.3.2-zh-community.1) | 0.3.2 中文安全预览；Mac 本机升级与离线自检，ad-hoc 签名，未 Apple 公证 |
| Windows x64（10/11，实际设备待核验） | [下载 MSI](https://github.com/Zhoustudio/freefall-zh-community/releases/download/v0.3.2-zh-community.windows-preview.1/Freefall-ZH-Windows-x64-preview.msi) · [说明及校验](https://github.com/Zhoustudio/freefall-zh-community/releases/tag/v0.3.2-zh-community.windows-preview.1) | 0.3.2 中文终端安全预览；[原生 Windows-2025 CI](https://github.com/Zhoustudio/freefall-zh-community/actions/runs/52651994197) 编译、干净安装、旧版升级、源文件哈希、模拟回馈、卸载通过；未 Authenticode 签名，物理电脑实际操控尚未验收 |

直接下载安装包不需要自行编译。请同时下载**对应发行**的 SHA256SUMS，按 [INSTALL.md](INSTALL.md) 核验及安装，使用自己的模型、凭据和正常系统授权。不关闭安全机制。

上述功能差异表主要描述 Mac 中文增强版，Windows 使用独立 Rust 原生终端和中文菜单，并非 Mac 图形界面的完整移植；Codex 订阅、Drive、全双工语音、Mac 专属操作功能暂不支持。具体安全边界与固定源码见 [Windows x64 发行标签](https://github.com/Zhoustudio/freefall-zh-community/tree/v0.3.2-zh-community.windows-preview.1)。Windows ARM64、Intel Mac 与 Linux 不提供已验收社区安装包。

[查看全部社区发行](https://github.com/Zhoustudio/freefall-zh-community/releases)。

## 版本与更新
本社区版保留上游 MIT 许可；源码基线、改进和公开清理记录见 [NOTICE.md](NOTICE.md) 和 [CHANGELOG.md](CHANGELOG.md)。维护流程见 [RELEASE_PROCESS.md](RELEASE_PROCESS.md)。原始上游发布及后续官方版本请见 [官方仓库](https://github.com/walidboulanouar/freefall)。
社区版与官方版更新渠道相互独立。当前没有配置社区签名更新密钥，因此只接受手动核对版本和重新构建，不能自动安装未验证更新。

## 安全与隐私
本次已合入 [上游 v0.3.1 凭证确认修复](https://github.com/walidboulanouar/freefall/security/advisories/GHSA-cc54-3fw8-r5f3) 及 [v0.3.2 安全修复](https://github.com/walidboulanouar/freefall/releases/tag/v0.3.2)，同时保留中文功能。敏感凭证、登录、支付及系统级动作应由本人确认。已输入文本的日志与中文回馈增加脱敏；不意味着全部隐私风险消除。建议更新至本页列出的新版，旧版仅保留历史和回滚用途。
电脑操作助手需要高敏感系统权限。只授予实际需要的录屏、辅助功能、麦克风权限；不关闭 Gatekeeper，不共享 API 密钥或设备签名私钥。远程模型可能接收当前任务的屏幕、文字、语音等数据；具体取决于模型与模式。退出前确认任务结束，遇到异常可使用停止控制。详见 [SECURITY.md](SECURITY.md) 和 [发布前安全及测试审查](SECURITY-REVIEW.md)。

## 许可证
[MIT](LICENSE)。原有版权保留，第三方组件各自的许可证继续有效。模型服务和商标不因本许可证而获得授权。
