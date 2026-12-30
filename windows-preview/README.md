# 006 Freefall 中文 Windows 适配（Windows 预览分支）

本分支继承官方 Freefall v0.3.2 和公开社区 Mac 源码的共享 Python 改进，非上游官方发行。Mac 的 Swift 原生界面不能直接运行在 Windows。Windows 官方实现目前是 Rust 原生客户端与命令窗口，不是完整的 Mac 风格桌面应用。

## 方案 A：先试无额度的中文预览（无需编译）

1. 在 Windows 10/11 x64 下载与解压本仓库 `windows-community-candidate` 分支源码。
2. 安装官方固定版 [Freefall-windows-x64.msi](https://github.com/walidboulanouar/freefall/releases/download/v0.3.2/Freefall-windows-x64.msi)。安装前在正常 PowerShell 执行：

   ```powershell
   Get-FileHash -Algorithm SHA256 .\Freefall-windows-x64.msi
   ```

   必须与此 SHA-256 完全一致（大小写无关）：
   `146223ce08cc334e49f388a767fa00d15088e561caff42fd3ade8ce24e6e2e19`。

   也可执行本目录 `Install-OfficialPreview.ps1`：它只下载上述固定版本到当前用户本地缓存、核对哈希、提示 INSTALL 后才调用官方 MSI；检测到 Program Files 中已有应用则不覆盖。正常 UAC 提示交由系统处理。不绕开 SmartScreen、签名检查或 PowerShell 执行策略。如果本地策略禁止运行未签名脚本，按上面的官方 MSI 手动安装，不要修改全局策略。

3. 安装到官方默认目录 `C:\Program Files\Freefall` 后，以普通用户双击本目录 **启动中文预览.cmd**。
4. 选择 1 可测试引擎连接（没有截图）；选择 2 可在模拟画面中演练（不触碰真实桌面，不调用收费模型）。

官方安装包本身没有被修改，仍保留英文原生 Start 菜单；上述中文入口使用源码目录中的封装。它不读取 Mac 钥匙串、既有 DeepSeek 密钥或 ChatGPT 会话，不会自动切换收费模型。

## 方案 B：构建本分支中文 MSI

需要 Windows x64 真实电脑或受控 Windows 构建环境：Rust/MSVC 工具链、Python 3.13、.NET SDK（WiX 5）、Git。获取这些工具只使用官方来源；无需 Mac 或 003 项目。建议短路径，避免旧 Windows 链接器的 260 字符限制。不允许降低原有依赖哈希或 Authenticode 检查。

```powershell
# 从 windows-zh 分支根目录，在普通 PowerShell 中运行：
python -B clients/windows/packaging/test_freefall_zh.py
cargo test --locked --manifest-path clients/Cargo.toml -p freefall-windows
python -B scripts/dmg_brain.py check-lock --target windows
.\clients\windows\packaging\build-msi.ps1 -HostPython python -Version 0.3.2
python -B scripts/ci/check_msi.py tables clients/windows/packaging/out/Freefall-0.3.2-x64.msi
```

MSI 版本 0.3.2 为 006 Windows 中文预览包装版本（核心已合入上游 v0.3.2），使用独立社区 UpgradeCode、安装目录和快捷方式，不覆盖官方 Freefall，也不修改机器 PATH。不要在有重要现有 Freefall 数据的生产电脑上首次测试；应先在干净 Windows 测试环境验收安装、更新和卸载。测试构建包未经商业 Authenticode 签名，可能受到 Smart App Control 限制，**不建议关闭系统保护**。

测试验收后安装 MSI，开始菜单的 Freefall ZH Community 将打开中文菜单，正常结束时关闭本次本地引擎。提供单 App 后台、演练和指引；真正任务需要使用者明确输入 DEEPSEEK 并提供本次密钥，明确知道收费与数据发送范围；无自动付费回退或密钥保存。此选项不是默认模型，未进行 API 实测。保持原有独立门禁；双 Esc 停止真实任务（管理员窗口下 Windows 钩子有已知限制，请不要以管理员运行）；原生授权提示英文仍可见，输入 n 拒绝、Enter 或 y 同意。后台拒绝所有高风险确认。任务文本与原始日志不强行翻译。

## 与 Mac 的差距与发布约束

- Windows 原生 Codex CLI 所有权校验尚未由上游支持，明确拒绝订阅驱动；没有复制 Mac 账户、使用假凭证、绕过所有权校验的方案。此限制是安全边界，不因汉化删除。
- 原生 Drive 需要 Windows 授权界面与真机测试，目前拒绝。Live、语音全双工和 Mac 快捷键/系统 UI 暂不移植。
- Windows x64；ARM64 尚未构建/验收。默认任务时限为 900 秒，用户可在 1–7200 秒范围设置，安全门禁不变。共享服务端任务书面回馈可输出到原生终端；待 Windows 编译、端到端验证后交付。
- 菜单及主要说明中文化；底层原生输出、MSI UI 和错误保留原文。不能将仅菜单汉化宣称为 Windows 全功能中文桌面版。
- 本分支没有签名私钥、订阅登录数据、API 密钥、其他项目或用户数据。自动启动本地引擎仅绑定 127.0.0.1，使用原生一次性 owner HMAC 验证。复用的旧引擎如果终止，则不自动重连；无模型自动回退。
- macOS 的本机签名、原有系统授权与正在使用的正式版完全独立，不需要修改或迁移。

## 正式启用前的测试清单

1. Windows 受控环境完成 MSI 表检查、安装/卸载回归并使用开始菜单启动；验证普通用户、首次及第二次启动。
2. 自检、模拟演练无实际截图或输入、无外部模型请求；错误本地端口、引擎退出、旧引擎、HMAC 不匹配均拒绝且无图像/task 外发。
3. Windows Fixture 端到端：指定应用绑定 pid/creation time、密码字段不可见、实际后台点击/输入、其他应用不受影响、双 Esc 停止。
4. 中文输入含引号、&、|、% 等保留为一个参数，不变成 shell 命令；不自动发起网络请求或索取密钥。
5. 可选真实模型仅另行批准后测试，保留 API 消耗记录、模型端业务错误停止和原生授权拒绝。不能仅凭成功编译判定电脑控制可用。
6. ChatGPT 订阅版需另做原生 Windows ACL/路径/进程信任和真实隔离验证，未通过之前不启用；Mac 继续使用稳定版。

当前在 Mac 上只能进行 Python 静态/逻辑自检与源码审计，不具备 Windows 原生运行、Wix 构建、Smart App Control 或真实 Windows 控件验证条件。后续在 Windows 验收后再生成签名安装发布包。

## 社区 MSI 与原版共存、Rex 类入口

- 候选 MSI 安装位置：`C:\Program Files\Freefall ZH Community`，英文 Start 菜单名称使用独立品牌避免与官方安装冲突。卸载社区版不应影响上游。
- 不自动将任何程序加到全局 PATH；在 PowerShell 终端（也可由自己的终端管理器打开）运行：

  ```powershell
  & "$env:ProgramFiles\Freefall ZH Community\freefall.cmd"
  ```

  这是同一个中文菜单，任务回馈在当前终端完整显示；不需要 Mac 的 Rex 插件或 Swift 套件。原生 CLI 仍可通过安装路径下的 `bin\freefall-windows.exe` 和 `freefall-brain.cmd` 调用。首次使用先选 1 自检、再选 2 离线演练；不发送真实桌面内容、不产生模型账单。
- GitHub Actions `Windows community candidate` 使用单次 GitHub Windows runner 执行 Rust 单元及原生模拟集成、依赖锁、上游 MSI 构建、MSI 表、全新安装及前版升级、原生 fake+owner HMAC 及中文回馈检查、卸载；仅上传带 SHA256 的**未签名候选 artifact**。不访问私人设备、不使用模型 API、不自动发布。
- 注意 GitHub 的服务器端 Windows 测试并非真实用户桌面操作验收。即使所有 CI 通过，需依照上文真实 Windows 验收表测试录屏、UIA、原生键盘、停止/隔离、复杂任务；未验收功能不得宣称与 Mac 等价。
