# Freefall 中文增强版 · Zhoustudio 社区维护版

> Independent, unofficial Chinese community edition based on [Freefall by Walid Boulanouar and contributors](https://github.com/walidboulanouar/freefall). 非官方衍生项目，与 Freefall 原作者和 OpenAI 无隶属、授权或背书关系。

本版本基于上游 v0.3.0，保留原设计与 MIT 许可，包含简体中文界面、普通话指令、书面任务回馈、任务历史和 Rex 本机入口、日期控件及复杂任务的有界改进。完整功能效果取决于模型、系统权限和目标应用，不保证达到 Skydive 或最新版上游的所有能力。

## 安装
[下载社区版 Releases](https://github.com/Zhoustudio/freefall-zh-community/releases)，阅读 [INSTALL.md](INSTALL.md) 并核对校验值。目前面向 Apple Silicon、macOS 14+。源代码部署从固定上游 DMG 校验后编译，所有登录、权限及模型配置均由每个使用者在自己的设备上完成。Windows 与 Intel Mac 不属于本次已验收的发行范围。

## 版本与更新
本社区版保留上游 MIT 许可；源码基线、改进和公开清理记录见 [NOTICE.md](NOTICE.md) 和 [CHANGELOG.md](CHANGELOG.md)。维护流程见 [RELEASE_PROCESS.md](RELEASE_PROCESS.md)。原始上游发布及后续官方版本请见 [官方仓库](https://github.com/walidboulanouar/freefall)。
社区版与官方版更新渠道相互独立。当前没有配置社区签名更新密钥，因此只接受手动核对版本和重新构建，不能自动安装未验证更新。

## 安全与隐私
电脑操作助手需要高敏感系统权限。只授予实际需要的录屏、辅助功能、麦克风权限；不关闭 Gatekeeper，不共享 API 密钥或设备签名私钥。远程模型可能接收当前任务的屏幕、文字、语音等数据；具体取决于模型与模式。退出前确认任务结束，遇到异常可使用停止控制。详见 [SECURITY.md](SECURITY.md)。

## 许可证
[MIT](LICENSE)。原有版权保留，第三方组件各自的许可证继续有效。模型服务和商标不因本许可证而获得授权。
