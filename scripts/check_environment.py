"""Read-only WorkBuddy environment discovery; never changes host settings."""
import importlib.util
import json
from pathlib import Path
import shutil
import sys
from runtime_support import find_soffice

if __name__ == "__main__":
    packages = {k: importlib.util.find_spec(v) is not None for k,v in
                {"pypdf":"pypdf", "Pillow":"PIL", "python-docx":"docx", "pypdfium2":"pypdfium2"}.items()}
    print(json.dumps({"python": sys.version, "executable": sys.executable,
        "python_supported": sys.version_info >= (3,10), **packages,
        "pdftoppm": shutil.which("pdftoppm"), "soffice": find_soffice(),
        "pdf_render_available": packages["pypdfium2"] or bool(shutil.which("pdftoppm")),
        "word_render_available": bool(find_soffice()), "curl": shutil.which("curl"),
        "note": "PDF可用PDFium，无需Poppler；Word渲染需LibreOffice，或明确指定已有工具路径。须实际查看中文页图。"}, ensure_ascii=False, indent=2))
