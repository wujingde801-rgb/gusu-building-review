"""Build the offline Windows x64 installer from verified upstream distributions."""
from pathlib import Path
import hashlib
import json
import shutil
import subprocess
import sys
import urllib.request
import zipfile

ROOT = Path(__file__).resolve().parents[1]


def digest(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for block in iter(lambda: f.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def build():
    version = (ROOT / 'VERSION').read_text(encoding='utf-8').strip()
    stage = ROOT / 'dist/windows-stage'
    if stage.exists():
        raise RuntimeError('Use a fresh build directory; windows-stage already exists')
    stage.mkdir(parents=True)
    downloads = ROOT / 'dist/downloads'
    downloads.mkdir(exist_ok=True)
    sources = json.loads((ROOT / 'assets/windows-runtime.json').read_text(encoding='utf-8'))
    fetched = {}
    for key, entry in sources.items():
        path = downloads / entry['url'].rsplit('/', 1)[1]
        if not path.exists():
            print('Download:', entry['url'], flush=True)
            with urllib.request.urlopen(entry['url'], timeout=120) as response, path.open('wb') as out:
                shutil.copyfileobj(response, out)
        if digest(path) != entry['sha256']:
            raise RuntimeError('Upstream checksum mismatch: ' + key)
        fetched[key] = path
    with zipfile.ZipFile(ROOT / 'dist/gusu-building-review-workbuddy.zip') as z:
        z.extractall(stage / 'skill')
    py = stage / 'python'
    with zipfile.ZipFile(fetched['python']) as z:
        z.extractall(py)
    # The embedded interpreter preserves WorkBuddy's host shim via site processing.
    pth = next(py.glob('python*._pth'))
    pth.write_text('python313.zip\n.\nLib/site-packages\nimport site\n', encoding='utf-8')
    site = py / 'Lib/site-packages'
    subprocess.run([sys.executable, '-m', 'pip', 'install', '--only-binary=:all:',
                    '--platform', 'win_amd64', '--implementation', 'cp', '--python-version', '3.13',
                    '--target', str(site), '-r', str(ROOT / 'requirements.txt')], check=True)
    # Do not remove PYTHONPATH or silently suppress host sitecustomize hooks.
    (site / 'workbuddy-host.pth').write_text(
        "import os,sys; sys.path[:0] = [os.path.dirname(os.path.abspath(sys.argv[0]))] + [p for p in os.environ.get('PYTHONPATH','').split(os.pathsep) if p]\n",
        encoding='utf-8')
    shutil.copy2(fetched['libreoffice'], stage / 'LibreOffice.msi')
    fonts = stage / 'fonts'
    fonts.mkdir()
    shutil.copy2(fetched['font'], fonts / 'NotoSerifCJKsc-Regular.otf')
    shutil.copy2(fetched['font_license'], fonts / 'OFL.txt')
    for name in ('install_windows.py', 'install.cmd'):
        shutil.copy2(ROOT / 'installer' / name, stage / name)
    (stage / 'README.txt').write_text(
        'Windows 10/11 x64 offline bundle. Extract the complete ZIP, then double-click install.cmd.\n'
        'Includes Python, Python packages, the official LibreOffice MSI and an OFL Chinese font.\n'
        'LibreOffice setup may ask for administrator approval. No Microsoft Office or Homebrew needed.\n'
        'WPS remains your document editor. The installer does not change the default application.\n'
        'See the included LibreOffice installer and Python/font/package license files for third-party terms.\n',
        encoding='utf-8')
    files = {str(p.relative_to(stage)).replace('\\', '/'): digest(p)
             for p in sorted(stage.rglob('*')) if p.is_file() and '__pycache__' not in p.parts}
    (stage / 'bundle-manifest.json').write_text(json.dumps(
        {'version': version, 'platform': 'windows-x64', 'sources': sources, 'files': files},
        indent=2), encoding='utf-8')
    archive = ROOT / 'dist/gusu-building-review-windows-x64.zip'
    with zipfile.ZipFile(archive, 'w', zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for path in sorted(stage.rglob('*')):
            if path.is_file() and '__pycache__' not in path.parts:
                z.write(path, 'gusu-building-review-windows/' + path.relative_to(stage).as_posix())
    with (ROOT / 'dist/SHA256SUMS').open('a') as f:
        f.write(digest(archive) + '  ' + archive.name + '\n')
    print('Built', archive, archive.stat().st_size, flush=True)


if __name__ == '__main__':
    build()
