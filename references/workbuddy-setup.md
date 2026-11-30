# WorkBuddy 安装、运行与验收

## 安装和升级

从本仓库 Releases 下载完整 gusu-building-review-workbuddy.zip，通过 WorkBuddy「技能→添加技能→上传技能」安装并启用，不只上传 SKILL.md。新任务先读已安装目录的 VERSION。更新前保留自定义修改与旧版安装包，按客户端确认是否需要覆盖同名技能。

## 一次性环境准备

1. 定位本机 Python 3.10+（WorkBuddy 自带 Python 也可），运行 scripts/check_environment.py。
2. 用该 Python 建独立虚拟环境，再用虚拟环境 Python 执行 `-m pip install -r <技能目录>/requirements.txt`。按 WorkBuddy 提示处理测试目录内的必要文件操作，不改系统 Python。
3. 使用虚拟环境 Python 运行全部技能脚本。保持 WorkBuddy 原生文件代理与权限；本版已修复重复目录创建，不需要移除 PYTHONPATH 或关闭代理。
4. PDFium 由 requirements.txt 安装，PDF转图、缓存与裁图可直接运行，不要求安装 Poppler；已有 Poppler 可经 --poppler 指定。渲染不会标记页面已看。
5. Word 转 PDF/页图需要 LibreOffice。优先发现 PATH 中的 soffice 或常规安装位置；已有其他位置可用 --soffice 指定。没有时从官方安装：https://www.libreoffice.org/download/download-libreoffice/ 。不要求安装 Codex，不依赖任何 Codex 专属目录或工具。
6. 中文字体由使用者合法安装。本版渲染器自动加载用户及系统字体目录，也可用 --font-dir 指定额外字体目录。未安装中文字体、或仍出现缺字时先补齐字体并在新目录重渲染；机器生成页图不证明中文字形正确。

## 日常调用

以下 python 表示虚拟环境中已核实的解释器，路径按本机实际安装目录展开：

```sh
python scripts/check_environment.py
python -m unittest discover -s scripts/tests -p 'test_*.py'
python scripts/page_cache.py <项目PDF> --pages 1-3
python scripts/export_word.py <review.json> --out <新Word目录> --allow-stage
python scripts/render_word.py <新Word目录/审查报告.docx> --out <新渲染目录/主报告>
python scripts/render_word.py <新Word目录/审查伴生文档.docx> --out <新渲染目录/伴生文档>
```

--allow-stage 只用于确实有外部缺口的阶段交付，仍须披露未审范围，不可绕过实质审查。Word渲染自动用独立配置与字体缓存，不改全局字体/办公软件配置，不调用 AppleScript。render-result.json 的 visual_qa 初始未检查，必须逐页查看并另记实际检查结果；禁止自动填写人工验收姓名。

## 验收和失败处理

用无敏感或全虚构PDF测试：连续两次截图、缓存命中、完整测试、Word主报告与伴生文档导出和逐页查看。默认文件代理下失败须保留完整错误，不能移除代理后宣称原生通过。无LibreOffice时Word生成与视觉验收分开报告：保留已完成结果，说明安装需求；不得静默降为只有Markdown。

curl 用于公开规范读取。检索、详情、全文与正文阅读逐步核验；失败保持待核实，不能用搜索摘要生成条文。截图与PDFium转图为阅读工具，不给合规或已看结论。

本包仅含技能和通用模板，不含个人路径、账户、知识库或项目资料。当前本机实测与其他机器/操作系统的可用性应分别说明。

官方技能入口：https://www.workbuddy.cn/docs/workbuddy/From-Beginner-to-Expert-Guide/Function-Description/Skills-Market
