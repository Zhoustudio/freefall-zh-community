# Freefall 中文增强社区版：安装及安全核验

非官方独立衍生项目：https://github.com/Zhoustudio/freefall-zh-community/releases

0.4.0 融合版为隔离候选，本文不表示安装包已经正式发布。以固定的已验收发行标签、对应 SHA256SUMS 为准。旧版固定发行保留：
- macOS 0.3.2：https://github.com/Zhoustudio/freefall-zh-community/releases/tag/v0.3.2-zh-community.1
- Windows 0.3.2 预览：https://github.com/Zhoustudio/freefall-zh-community/releases/tag/v0.3.2-zh-community.windows-preview.1

1. 下载匹配系统架构的安装包与校验文件。Mac Apple Silicon macOS 14+；Windows x64 预览；Linux 和 Intel Mac 未承诺社区安装包。
2. Mac 执行 shasum -a 256 -c SHA256SUMS；Windows 使用 Get-FileHash -Algorithm SHA256，再与同一发行 SHA256SUMS 比较。校验或信任界限不满足时停止。社区包尚未 Developer ID 公证或 Authenticode 签名，不要关闭系统保护或绕过警告。
3. 备份并退出旧版，经正常系统安装和授权流程安装。选择自己的合法模型服务，先 Demo/离线模拟（零付费模型、无真实操作）。
4. Mac 双 Esc 停止，Ctrl+Shift+Cmd+R 恢复就绪仅改变显示，不重启旧任务；Rex 使用 python3 deployment/rex-006.py 连接同一用户的已认证本机服务，不开放网络端口。Windows 按其独立中文预览入口说明，云端构建和模拟不等于物理桌面验收。

## 从已验收固定源码构建 (Mac)

在明确核对来源和许可证的源码目录运行：bash install.sh

原版 0.4.0 的成熟固定 runtime/哈希锁构建流程只生成候选 DMG，并运行隔离自检，不安装、不启动正常程序、不更改钥匙串或权限。需要开发工具与访问公开 GitHub/PyPI 依赖。没有社区签名更新密钥时，自动更新故意拒绝；仅手动校验下载。安装工具的订阅不等于 Freefall 运行模型额度。
