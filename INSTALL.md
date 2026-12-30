# 安装和首次使用

## 选择安装包

无需自己编译：[Mac Apple Silicon DMG](https://github.com/Zhoustudio/freefall-zh-community/releases/tag/v0.3.0-zh-community.1)，或 [Windows x64 MSI](https://github.com/Zhoustudio/freefall-zh-community/releases/tag/v0.3.1-zh-community.windows-preview.1)。两种均为非官方社区预览，分别核实对应发行的校验文件。不要将不同平台的校验文件混用。

## Windows x64 安装与首次使用

1. 在 [Windows 0.3.1 预览发行](https://github.com/Zhoustudio/freefall-zh-community/releases/tag/v0.3.1-zh-community.windows-preview.1) 下载 `Freefall-ZH-Windows-x64-preview.msi` 与 `SHA256SUMS`。在下载目录打开正常 PowerShell：

   ```powershell
   Get-FileHash -Algorithm SHA256 .\Freefall-ZH-Windows-x64-preview.msi
   ```

   本次发行 MSI 的 SHA-256 必须与发行文件逐字一致：`3cd431822fa4a2ee7295f67bccddf42d56059d003dfadea1e72f6f9d4a9cb998`。不同则停止安装。Windows 云端测试报告：[run 52562519047](https://github.com/Zhoustudio/freefall-zh-community/actions/runs/52562519047)。
2. 双击 MSI，按照系统正常安装提示完成；社区版使用 `C:\Program Files\Freefall ZH Community` 独立安装目录，不覆盖上游、不修改机器 PATH。它**尚未 Authenticode 签名**，可能被 Smart App Control 或系统策略拒绝；不要绕过任何系统安全警告或关闭安全功能。若不被允许运行，请停止并等待可靠签名/兼容性验证。Windows 10/11 x64 是目标范围，不承诺所有硬件和版本已验证。
3. 从开始菜单选择 **Freefall ZH Community**，使用普通用户运行。先选 1 自检，再选 2 离线模拟，中文书面回馈会在终端显示；模拟不触碰真实桌面、不调用付费模型。后续如主动选择 DEEPSEEK 实际任务，需自行提供本次合法密钥、了解数据发送与费用，并在授权范围内操作；真实终端任务尚未完成物理电脑实测。不支持 Windows Codex 订阅路径、Drive 及 Mac 图形/语音功能的完整对等。默认不自动回退至收费模型。
4. 通过「设置 → 应用 → 已安装的应用」卸载 **Freefall ZH Community**；保留用户数据和原版。升级前记录安装版本，确保原来可回退版本仍可用。不可把已通过的 Windows 云端模拟当成所有真实电脑验收。

Windows 源码与 MSI 构建脚本保存在固定[发行标签](https://github.com/Zhoustudio/freefall-zh-community/tree/v0.3.1-zh-community.windows-preview.1)；本页默认分支的下面 `install.sh` 仅用于 Mac，不在 Windows 运行。

## macOS Apple Silicon

适用：macOS 14 或更高。直接使用 DMG 不需要开发工具；**从源码构建**需要 Apple Command Line Tools (swift)。没有时由本人通过 macOS 正常安装，脚本不会静默安装工具、修改安全权限或使用 sudo。

### 最便捷：下载 macOS DMG

在 [Releases](https://github.com/Zhoustudio/freefall-zh-community/releases) 下载 `Freefall-ZH-macOS-arm64.dmg` 与 `SHA256SUMS`，在下载目录使用 `shasum -a 256 -c SHA256SUMS` 核验。双击 DMG；保留原 Freefall 副本且确认退出旧版后，将 Freefall.app 拖到应用程序文件夹。此社区包采用 ad-hoc 签名，尚未通过 Apple Developer ID 公证；必要时由你本人按 macOS 正常流程判断信任，不关闭 Gatekeeper 或绕过系统安全警告。首次配置仍需要你自己的账户和权限。若系统不允许运行，请使用下方源码部署路线或等待可验证的发行。

### 从源码构建（无需预编译社区包）

1. 从本仓库 Releases 选择固定的社区源代码版本并下载，解压后进入该目录。不要使用未经确认的分支或直接执行网络下载脚本。
2. 在终端运行：

   ```bash
   bash install.sh
   ```

   该入口下载上游固定 v0.3.2 DMG，核对内置 SHA-256，再编译中文版本并生成 `dist/Freefall.app`。也可执行 `bash install.sh /path/to/Freefall-macOS.dmg` 使用已取得的官方文件。默认采用 ad-hoc 签名，只生成候选，不覆盖已安装应用、不启动应用、不更改钥匙串。
3. 检查脚本输出、来源及系统签名提示。首次启动请走 macOS 正常信任与隐私授权流程，若拒绝或无法确认可信来源，停止而不是关闭系统保护。现有 Freefall 先退出并保留备份，再自行将候选移到应用程序目录。
4. 在应用中使用自己的模型账户或 API 配置；按用途授予辅助功能、录屏、麦克风等权限。无需也不应复制其他人的授权、账号、聊天历史或签名材料。ChatGPT 订阅与 API 费用相互独立，实际模型调用可能收费。
5. 默认中文快捷键：⌘⇧Space 命令框，⌃⇧Space 按住说话。Rex 可使用 `python3 deployment/rex-006.py` 连接同一用户已安装的应用；无需额外开放网络端口。只有本人可信的本机程序应有该接口访问权。
6. 更新时重复固定版本部署、退出旧版并保留可回退副本；不要安装未经验证的自动更新本体。

若有意为自己设备生成稳定本机签名，可阅读原上游 local-identity.sh，再明确运行 `FREEFALL_SIGNING_MODE=local bash install.sh`。该选项会创建或复用本机专用签名身份，恢复钥匙串搜索列表；私钥留在本机。默认方式不会运行它。

完整第三方设备安装、真实 Windows 桌面操作、签名与 Apple 公证需独立验收。本源码及发行不等于已经签名公证的跨设备通用安装包。使用前了解上游许可及软件可见屏幕、控制电脑的权限风险。

## Windows x64 源码构建候选

Windows 不使用 Mac DMG 或 `install.sh`。详见 [Windows 安装与验收说明](windows-preview/README.md)，保留独立 MSI 安装目录与升级标识。真正 Windows 实机未验收时不得宣称正式版；不要关闭原生系统安全机制。
