# WorkBuddy 安装、运行与验收

## Windows推荐：完整离线安装包

适用Windows 10/11 x64。从Releases下载 `gusu-building-review-windows-x64.zip`，完整解压后双击 `install.cmd`。不要把这个大包上传为技能。已包含官方Python嵌入版、Python依赖、LibreOffice官方MSI和OFL中文字体，安装时无需Homebrew、Microsoft Office、Codex或额外下载。

安装器校验完整包所有文件，缺少LibreOffice时运行附带MSI，Windows可能要求管理员授权（企业设备需管理员协助）。保留Microsoft格式文件的默认打开方式，日常继续使用WPS。安装器不删除旧技能；升级先备份至本地安装日志目录，保留原有自定义配置与WorkBuddy元数据。Python放在用户LOCALAPPDATA目录，不改系统Python/PATH；运行位置与字体登记在用户目录 `.workbuddy/gusu-building-review-runtime.json`。

安装后自动生成两份中文虚构DOCX，各转PDF与PNG，检查中文文本与分页，结果写入本地安装日志。只有实际转换自检通过才显示安装成功。自检的visual_qa仍为not_started，不代表机器已看图或人工验收。若失败，保留MSI日志、self-test.log与配置的失败状态，不关闭代理重试或伪称可用。

WorkBuddy新任务先读VERSION，再读取本地运行配置：后续所有Python命令使用配置中python绝对路径与python_args参数（-X utf8），render_word.py自动发现配置中soffice。不要改用缺少依赖的系统python。启用技能后再开始审查。

WPS负责编辑与直接查看DOCX；自动转PDF和页图由完整包配好的LibreOffice承担。目前不宣称已接入WPS批量导出。也可在WPS手动导出PDF供逐页检查，但不能因此跳过实际看图。

## 其他系统或已有运行环境：轻量技能包

下载 `gusu-building-review-workbuddy.zip`，通过WorkBuddy「技能→添加技能→上传技能」导入并启用。此包仅包含技能，不包含Python或LibreOffice。新任务先读VERSION。更新前保留自定义修改与旧版包，按客户端确认同名覆盖方式。macOS继续按下文准备环境，Windows完整包不适用于macOS、Windows ARM或32位。

## 轻量包的一次性环境准备

1. 定位本机 Python 3.10+（WorkBuddy 自带 Python 也可），运行 scripts/check_environment.py。
2. 用该 Python 建独立虚拟环境，再用虚拟环境 Python 执行 `-m pip install -r <技能目录>/requirements.txt`。按 WorkBuddy 提示处理测试目录内的必要文件操作，不改系统 Python。
3. 使用虚拟环境 Python 运行全部技能脚本。保持 WorkBuddy 原生文件代理与权限；本版已修复重复目录创建，不需要移除 PYTHONPATH 或关闭代理。
4. PDFium 由 requirements.txt 安装，PDF转图、缓存与裁图可直接运行，不要求安装 Poppler；已有 Poppler 可经 --poppler 指定。渲染不会标记页面已看。
5. Word 转 PDF/页图需要 LibreOffice。优先发现 PATH 中的 soffice 或常规安装位置；已有其他位置可用 --soffice 指定。没有时从官方安装：https://www.libreoffice.org/download/download-libreoffice/ 。不要求安装 Codex，不依赖任何 Codex 专属目录或工具。
6. 中文字体由使用者合法安装。本版渲染器自动加载用户、系统及完整包登记的字体目录，也可用 --font-dir 指定额外字体目录。未安装中文字体、或仍出现缺字时先补齐字体并在新目录重渲染；机器生成页图不证明中文字形正确。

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

用无敏感或全虚构PDF测试：连续两次截图、缓存命中、完整测试、Word主报告与伴生文档导出和逐页查看。默认文件代理下失败须保留完整错误，不能移除代理后宣称原生通过。若渲染组件缺失，Windows先引导运行完整包install.cmd并核查本地运行配置；其他系统按轻量包说明安装。补齐前仍将Word生成与视觉验收分开报告，不静默降为只有Markdown。

curl 用于公开规范读取。检索、详情、全文与正文阅读逐步核验；失败保持待核实，不能用搜索摘要生成条文。截图与PDFium转图为阅读工具，不给合规或已看结论。

本包仅含技能和通用模板，不含个人路径、账户、知识库或项目资料。当前本机实测与其他机器/操作系统的可用性应分别说明。

官方技能入口：https://www.workbuddy.cn/docs/workbuddy/From-Beginner-to-Expert-Guide/Function-Description/Skills-Market
