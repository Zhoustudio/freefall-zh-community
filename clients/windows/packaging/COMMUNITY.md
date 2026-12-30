# Freefall 0.4 中文社区 Windows 候选（待 Windows 原生验收）

仅用于有授权的一次性 Windows CI 环境，不是已发布的安装包。
社区版与上游原生 MSI 的安装目录、产品名称、注册标识独立，不写入机器或用户 PATH，
且沿用 0.3.2 社区 UpgradeCode，支持已验证旧社区版的原位升级。

- 构建：`pwsh clients/windows/packaging/build-msi.ps1 -HostPython python -Version 0.4.0 -Community`
- 产物：`clients/windows/packaging/out-zh/Freefall-ZH-0.4.0-x64.msi`
- 安装表：`python -I scripts/ci/check_msi.py community-tables <MSI>`
- 安装验收：在一次性 Windows runner 上运行 `check-msi.ps1 -Community -Msi <MSI> -Version 0.4.0`。
  先验收干净安装与卸载，再用已发布 0.3.2 社区 MSI（SHA256 固定）验收升级与卸载。
  不执行真实桌面操作，不调用模型。检查旧文件被移除、无全局 PATH 修改、新 PE 原生命令参数完整、
  内置 brain 的来源哈希与中文回馈。
- 原始上游默认构建（不加 `-Community`）只用于原生基线对照，不是社区安装包或本项目发行入口。
- 当前候选未签名、未原生安装验收。Windows Smart App Control、实际桌面任务与用户设备兼容仍未验收。
- CI `.github/workflows/windows-community-candidate.yml` 仅手动触发或唯一隔离分支 `windows-community-040-candidate` 推送触发，`contents: read`，
  不发布 release、不要求模型密钥；原上游工作流逐字节移至 `docs/upstream-workflows/`，不执行；推送前必须独立审查整个候选代码。不允许覆盖前代候选分支或现有发行。
