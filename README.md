# 姑苏建筑方案审查

面向苏州市姑苏区建筑改造、片区更新与历史建筑修缮活化方案的辅助审查技能，提供 WorkBuddy 使用说明、通用模板和辅助脚本。结果须人工专业复核，不替代施工图法定审查或结构鉴定。

## 同事安装与更新

Windows 10/11 x64同事推荐使用 **完整安装包**：

1. [下载Windows完整包](https://github.com/wujingde801-rgb/gusu-building-review/releases/latest/download/gusu-building-review-windows-x64.zip)，完整解压。
2. 双击 `install.cmd`。已附带Python、依赖、LibreOffice官方安装器和中文字体，安装过程无需另行下载这些组件。首次安装LibreOffice时可能出现管理员授权提示。
3. 等待安装与中文渲染自检通过；重新启动WorkBuddy或新建任务，在技能列表确认启用。日常用WPS编辑，自动渲染无需Microsoft Office或Codex。

完整包约数百MB，不要把它作为技能ZIP上传。安装器将技能复制到用户的 `.workbuddy/skills/gusu-building-review`，Python与日志放在本地用户目录，保留同事自己的配置和已有文件，升级前自动备份。

已有运行环境或macOS使用者可继续[下载轻量技能包](https://github.com/wujingde801-rgb/gusu-building-review/releases/latest/download/gusu-building-review-workbuddy.zip)，按 [环境说明](references/workbuddy-setup.md) 导入。轻量包不附带办公软件。

[最新版发布页](https://github.com/wujingde801-rgb/gusu-building-review/releases/latest)。已安装副本不会自动更新；下载新版完整包重新运行安装即可升级。Windows ARM、32位及macOS未包含在Windows完整包支持范围内。

## 对 WorkBuddy 说

> 请使用 gusu-building-review 技能，先阅读 references/workbuddy-setup.md 并检查本机环境，再审查我上传的方案 PDF。保留源文件，逐页记录实际阅读范围，联网核验规范全文，明确未审项与待人工复核事项。缺少工具时如实说明。

## 当前验证状态

0.5.0：提供Windows完整安装与中文渲染自检。GitHub Actions在Windows执行官方MSI安装、已安装Python全部回归、两份中文文档转PDF/页图及宿主钩子保留检查，全部通过才发版。WPS自动导出尚未接入，WPS用于编辑。具体运行记录见Actions，正式报告仍须实际逐页查看。

兼容目标是保留 WorkBuddy 的原生文件代理，不要求移除 PYTHONPATH，不依赖 Codex 软件。程序测试和虚构样例验证不代表真实项目审查正确性或所有操作系统均已验收。安装和运行验证范围随 Release 更新记录公布。

## 维护与发布

此仓库是对外分享版的维护源。在这里修改流程、脚本和模板，避免直接改 ZIP。维护过程见 [维护说明](MAINTAINING.md)。

- 修改：更新技能文件、VERSION、CHANGELOG.md。
- 检查打包：`python tools/package.py`，生成 ZIP 与 SHA256SUMS；检查失败不发版。
- 发布：推送与 VERSION 相符的 `v版本号` 标签，GitHub Actions 检查后创建 Release 并上传安装包。也可在 Actions 手动执行发布流程。
- 反馈：在 Issues 中描述客户端版本、现象和已脱敏截图，不上传真实项目、规范全文或个人信息。

## 资料与来源

本仓库只包含技能、通用模板及辅助脚本，不含原作者知识库、项目 PDF、账户或个人配置。规范和项目材料由使用者合法提供。参考项目及其许可见 references/provenance.md 与 references/upstream-MIT-LICENSE.txt；上游许可不代表第三方资料可任意分发。本仓库未额外授予新的开源许可。

[WorkBuddy 官方安装说明](https://www.workbuddy.cn/docs/workbuddy/From-Beginner-to-Expert-Guide/Function-Description/Skills-Market)
