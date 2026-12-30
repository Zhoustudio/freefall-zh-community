# 0.3.2 中文社区安全回补审查

- 上游安全源码基线 `23c2f77a6c980ef8a0a006e224c8325723bce5bb`（v0.3.2），包含 v0.3.1 [凭证输入确认修复](https://github.com/walidboulanouar/freefall/security/advisories/GHSA-cc54-3fw8-r5f3)。核心门禁、系统项识别与权限提示模块与该上游版本一致。合入重复发送、焦点复核、密码管理器遮蔽与输入文本脱敏；中文历史及反馈增加同样的脱敏处理。
- Mac 打包源码 `e7995beaa218e6162c30951d4fed4ccde74563ec`；DMG SHA-256 `281286e66cef367b7eb1f84d66c9a9f7b51936f75cd978ac8579e9f2520b83dc`，包内 Python 文件 113/113 与源码相同。全量 Python 首次 7877 通过、3 个问题分别在修订文档测试和含完整测试依赖的隔离 Python 环境中复验通过，46 条件跳过；Swift 650 通过，另 1 个键盘布局实机环境测试原社区版也有相同失败。已安装新版的离线 Demo 自检通过。
- Windows 打包源码 `6a597f682e999305a41ae59b8b0dedbb148680b7`；[CI 52651994197](https://github.com/Zhoustudio/freefall-zh-community/actions/runs/52651994197)，MSI SHA-256 `6eaf92d6432d4ef9217e76d041446845763c82f457970027dc6785330ab08f73`。原生 Rust 与合成安全测试、干净安装、旧版升级、安装源码校验、中文回馈及卸载过关；未验证实际物理桌面操作、所有模型及系统策略。
- 依赖锁定未增加第三方版本；Pillow 13.0.0 [GHSA-rr9w-vmjp-9cg9](https://github.com/advisories/GHSA-rr9w-vmjp-9cg9) 中危拒绝服务暂无正式修复，产品源码未直接使用受影响 ImageMath 运算，不宣称完全不可达。持续跟踪。Mac/Windows 公版仍未完成开发者签名公证，不绕过系统信任机制。

下方保留前一社区版本的历史验收记录；不代表新发行的测试或现状。

---

# 社区 v0.3.0-zh-community.1 发布前审查

**审查日期：2026-12-29。范围：本次公开源码和 macOS Apple Silicon 安装候选；不代表上游官方审计或安全认证。**

## 来源、权限与隐私

- 本社区版基于 [Freefall v0.3.0](https://github.com/walidboulanouar/freefall/tree/v0.3.0)，固定上游提交 `8fc22dd0255aebf05d1aa777dd2920ebdcdd472a`，保留原 MIT 版权以及第三方许可。对应社区构建源码为 `1db5e2c0391e91375996a7271d9055079e56716f`；发布标签额外含本审查说明。固定原始 DMG SHA-256 与脚本匹配。
- 发布采用全新公开 Git 历史，不包含个人开发历史、配置、实机授权、账户或真实任务记录。公开历史完整性检查通过；809个独立 Git blob 的密钥形状扫描发现14处匹配，都在公开上游测试中已存在，无新增命中。候选应用9428个普通文件的已知私人标记与敏感文件名检查未发现命中。这些静态检查不能证明不存在未知秘密或恶意代码。
- 对比上游 v0.3.0 的变更，保留原有披露、权限和安全停止边界；本机快捷查询是限定命令和参数的只读系统调用，未知需求继续原规划路径。Rex 使用原有本机控制接口，不新增远程监听服务。模型路由、安全门禁核心和许可要求不因中文化而放宽。
- 本社区更新源与上游区分，社区更新签名密钥未配置，不支持自动安装未经验证的更新。请通过固定发布标签与 SHA-256 手动更新。

## 验收

| 检查 | 实际结果 |
|---|---|
| Python 全量回归（离线、隔离HOME、真实打包依赖） | 5030通过，45跳过，0失败 |
| Swift 定向核心/应用回归 | 374通过；随后仅修改 Python 监听诊断、测试和说明，无 Swift 变更 |
| 中文指令、回馈、原生查询、长任务、日期与快捷键专项 | 192通过 |
| 首轮全量发现的问题 | 旧测试口径修正；新版电池状态、监听错误诊断修复；60定向复验通过 |
| 应用自带 Demo | 披露门禁通过，5个模拟步骤执行完成，无真实模型调用、无屏幕采集和真实点击 |
| DMG | 只读挂载，映像校验、深层代码签名验证和源文件比对通过 |
| macOS 签名 | 临时 ad-hoc 签名，无 Apple Developer ID、公证及跨设备信任保证 |

45项跳过主要是 Windows/Linux 专有运行环境、PowerShell、ShellCheck 未安装或上游私有开发仓文档/脚本未包含于公开快照。不把这些项目宣称为已通过。未验收其他真实Mac、新系统权限流程、真实第三方账号、真实模型及所有网页任务。本节的历史 Mac 验收不包含 Windows、Linux 或 Intel Mac；Windows 预览的独立证据见下方追加记录。

实际 DMG SHA-256：`e63096f02aa6cf4738b7b0e038b30818c29555631c20299815cb2b054c6be963`。请与发布页 `SHA256SUMS` 比对。

## 依赖审查与已知风险

通过 OSV 公开数据库查询227个固定版本依赖。打包运行时有54个 Python 包，除本软件自身外，实际版本均与固定依赖声明一致。第三方许可记录见 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。

- Pillow 13.0.0：[GHSA-rr9w-vmjp-9cg9 / CVE-2026-137940](https://github.com/advisories/GHSA-rr9w-vmjp-9cg9)，中危拒绝服务；当次数据库无已发布修复版本。产品源码未找到受影响的 ImageMath 运算调用；这不是所有动态或间接路径不可达的形式化证明。继续跟踪上游修复；不宣称零已知漏洞。
- Rust Linux 客户端依赖 zbus 5.13.2 存在 [RUSTSEC-2026-0724](https://rustsec.org/advisories/RUSTSEC-2026-0724.html) 中危 D-Bus 可用性问题，以及 [RUSTSEC-2026-0370](https://rustsec.org/advisories/RUSTSEC-2026-0370.html)、[0371](https://rustsec.org/advisories/RUSTSEC-2026-0371.html)、[0372](https://rustsec.org/advisories/RUSTSEC-2026-0372.html) 三项停止维护提醒。仅保留 Linux 源码参考，不随本次 Mac 安装包发布 Linux 二进制。

## 使用者须知

屏幕识别和辅助功能权限本质敏感。仅对可信应用授权，按自身选择的模式和模型理解数据可能传输至模型服务；不要复制他人的 API 密钥、登录凭据、私有签名或个人配置，不禁用系统安全机制。遇到不可信来源、签名提示或异常行为应停止。本次审查不是第三方独立渗透测试、形式化验证或保证绝无后门。


## Windows x64 社区预览追加审查（2026-12-29）

独立源提交 `bbe7f035a17cc4876990ebf15d902bccdab7c9b2`，发行 `v0.3.1-zh-community.windows-preview.1`。官方 Windows-2025 runner 的 [run 52562519047](https://github.com/Zhoustudio/freefall-zh-community/actions/runs/52562519047) 成功：13项启动器、153项 Rust 回归、36项依赖哈希锁，通过MSI数据库检查、安装/导入、严格 owner 握手、中文离线任务回馈和卸载。首轮出现的三项 CP1252 编码问题在新提交中修复并复验。安装包 SHA-256 `3cd431822fa4a2ee7295f67bccddf42d56059d003dfadea1e72f6f9d4a9cb998` 已与 Actions 产物及公开发行独立核对。

此 Windows 安装包为未 Authenticode 签名的**预览**，不含私人凭据，不依赖维护者账户；诚实区分模拟和实际操作。Windows 物理电脑上的真实 UIA/录屏/输入、真实模型调用、Smart App Control 与不同系统的兼容性尚未验收。未在其他设备上验收的功能不视为通过，不保证与 macOS 等价。独立安装目录、原生 owner 检查、固定依赖与原来安全边界保留。若系统拒绝，请停止，不关闭系统保护。
