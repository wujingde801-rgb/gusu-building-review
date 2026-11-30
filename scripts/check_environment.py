"""Read-only WorkBuddy environment discovery; never changes host settings."""
import importlib.util
import json
from pathlib import Path
import shutil
import sys
from runtime_support import find_soffice, runtime_config

if __name__ == "__main__":
    packages = {k: importlib.util.find_spec(v) is not None for k,v in
                {"pypdf":"pypdf", "Pillow":"PIL", "python-docx":"docx", "pypdfium2":"pypdfium2"}.items()}
    print(json.dumps({"python": sys.version, "executable": sys.executable,
        "python_supported": sys.version_info >= (3,10), **packages,
        "pdftoppm": shutil.which("pdftoppm"), "soffice": find_soffice(),
        "pdf_render_available": packages["pypdfium2"] or bool(shutil.which("pdftoppm")),
        "word_render_available": bool(find_soffice()), "curl": shutil.which("curl"),
        "installed_runtime": runtime_config(),
        "note": "Windows完整包附带Python、依赖、LibreOffice安装器和中文字体，先运行install.cmd。WPS用于日常编辑，不调用Microsoft Office；须实际查看中文页图。"}, ensure_ascii=False, indent=2))
