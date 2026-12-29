# 安装和首次使用

适用：Apple Silicon Mac，macOS 14 或更高；需要已安装 Apple Command Line Tools (swift)。没有时由本人通过 macOS 正常安装，脚本不会静默安装工具、修改安全权限或使用 sudo。

## 最便捷：下载已验收的 macOS DMG（如该版本提供）

在 [Releases](https://github.com/Zhoustudio/freefall-zh-community/releases) 下载 `Freefall-ZH-macOS-arm64.dmg` 与 `SHA256SUMS`，在下载目录使用 `shasum -a 256 -c SHA256SUMS` 核验。双击 DMG；保留原 Freefall 副本且确认退出旧版后，将 Freefall.app 拖到应用程序文件夹。此社区包采用 ad-hoc 签名，尚未通过 Apple Developer ID 公证；必要时由你本人按 macOS 正常流程判断信任，不关闭 Gatekeeper 或绕过系统安全警告。首次配置仍需要你自己的账户和权限。若系统不允许运行，请使用下方源码部署路线或等待可验证的发行。

## 从源码构建（无需预编译社区包）

1. 从本仓库 Releases 选择固定的社区源代码版本并下载，解压后进入该目录。不要使用未经确认的分支或直接执行网络下载脚本。
2. 在终端运行：

   ```bash
   bash install.sh
   ```

   该入口下载上游固定 v0.3.0 DMG，核对内置 SHA-256，再编译中文版本并生成 `dist/Freefall.app`。也可执行 `bash install.sh /path/to/Freefall-macOS.dmg` 使用已取得的官方文件。默认采用 ad-hoc 签名，只生成候选，不覆盖已安装应用、不启动应用、不更改钥匙串。
3. 检查脚本输出、来源及系统签名提示。首次启动请走 macOS 正常信任与隐私授权流程，若拒绝或无法确认可信来源，停止而不是关闭系统保护。现有 Freefall 先退出并保留备份，再自行将候选移到应用程序目录。
4. 在应用中使用自己的模型账户或 API 配置；按用途授予辅助功能、录屏、麦克风等权限。无需也不应复制其他人的授权、账号、聊天历史或签名材料。ChatGPT 订阅与 API 费用相互独立，实际模型调用可能收费。
5. 默认中文快捷键：⌘⇧Space 命令框，⌃⇧Space 按住说话。Rex 可使用 `python3 deployment/rex-006.py` 连接同一用户已安装的应用；无需额外开放网络端口。只有本人可信的本机程序应有该接口访问权。
6. 更新时重复固定版本部署、退出旧版并保留可回退副本；不要安装未经验证的自动更新本体。

若有意为自己设备生成稳定本机签名，可阅读原上游 local-identity.sh，再明确运行 `FREEFALL_SIGNING_MODE=local bash install.sh`。该选项会创建或复用本机专用签名身份，恢复钥匙串搜索列表；私钥留在本机。默认方式不会运行它。

完整第三方设备安装、Windows 适配、Apple Developer ID 签名和公证需独立验收。本源码并非已经公证的跨设备通用安装包。使用前了解上游许可及软件可见屏幕、控制电脑的权限风险。

## Windows x64（单独社区候选）

Windows 不使用 Mac DMG 或 `install.sh`。详细见 [Windows 安装与验收说明](windows-preview/README.md)。候选构建采用原始 Rust Win32/UIA 客户端与 WiX MSI，不是 Mac Swift 界面的直接移植。只有在候选通过 Windows 真实验收且 Releases 提供标明平台的安装包时，才应当作为正式版使用。不要关闭 Smart App Control、绕过 UAC 或签名警告。
