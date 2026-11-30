"""Portable runtime helpers; preserve host security settings and surface real failures."""
from pathlib import Path
import os
import shutil
import json


def runtime_config():
    """Read the local installer record, which is never included in releases."""
    path = Path.home() / '.workbuddy/gusu-building-review-runtime.json'
    if not path.is_file():
        return {}
    try:
        value = json.loads(path.read_text(encoding='utf-8'))
    except (ValueError, OSError):
        return {}
    return value if isinstance(value, dict) else {}


def ensure_dir(path):
    """Avoid redundant mkdir calls intercepted incorrectly by some host file proxies."""
    path = Path(path)
    if path.is_dir():
        return path
    if path.exists():
        raise NotADirectoryError(str(path))
    if path.parent != path:
        ensure_dir(path.parent)
    try:
        path.mkdir()
    except FileExistsError:
        if not path.is_dir():
            raise
    return path


def find_soffice(explicit=None):
    if explicit:
        path = Path(explicit).expanduser()
        if not path.is_file():
            raise FileNotFoundError(str(path))
        return str(path.resolve())
    candidates = [runtime_config().get('soffice'), shutil.which('soffice'), shutil.which('libreoffice'),
                  '/Applications/LibreOffice.app/Contents/MacOS/soffice']
    for key in ('PROGRAMFILES', 'PROGRAMFILES(X86)'):
        if os.environ.get(key):
            candidates.append(str(Path(os.environ[key]) / 'LibreOffice/program/soffice.com'))
    for item in candidates:
        if item and Path(item).is_file():
            return str(Path(item).resolve())
    return None
