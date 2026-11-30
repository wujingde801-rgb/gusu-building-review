"""Offline, per-user skill/Python setup with the official LibreOffice MSI."""
from pathlib import Path
import argparse
import ctypes
from ctypes import wintypes
import datetime
import hashlib
import json
import os
import platform
import shutil
import subprocess
import sys


def digest(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for block in iter(lambda: f.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def verify_bundle(root):
    manifest = json.loads((root / 'bundle-manifest.json').read_text(encoding='utf-8'))
    for name, expected in manifest['files'].items():
        p = (root / name).resolve()
        if not p.is_relative_to(root.resolve()) or digest(p) != expected:
            raise RuntimeError('Bundle integrity check failed: ' + name)
    return manifest


def office_path():
    for key in ('PROGRAMFILES', 'PROGRAMFILES(X86)'):
        p = Path(os.environ.get(key, '')) / 'LibreOffice/program/soffice.com'
        if p.is_file():
            return p.resolve()
    return None


def install_office(msi, log, quiet):
    args = ['/i', str(msi), '/qn' if quiet else '/passive', '/norestart',
            'REGISTER_NO_MSO_TYPES=1', 'REGISTER_ALL_MSO_TYPES=0',
            '/L*v', str(log)]
    if ctypes.windll.shell32.IsUserAnAdmin():
        result = subprocess.run(['msiexec.exe', *args], timeout=900).returncode
    else:
        # Elevate only the official MSI; user-owned skill/config stays in the original profile.
        class SHELLEXECUTEINFOW(ctypes.Structure):
            _fields_ = [('cbSize', wintypes.DWORD), ('fMask', wintypes.ULONG),
                        ('hwnd', wintypes.HWND), ('lpVerb', wintypes.LPCWSTR),
                        ('lpFile', wintypes.LPCWSTR), ('lpParameters', wintypes.LPCWSTR),
                        ('lpDirectory', wintypes.LPCWSTR), ('nShow', ctypes.c_int),
                        ('hInstApp', wintypes.HINSTANCE), ('lpIDList', ctypes.c_void_p),
                        ('lpClass', wintypes.LPCWSTR), ('hkeyClass', wintypes.HKEY),
                        ('dwHotKey', wintypes.DWORD), ('hIcon', wintypes.HANDLE),
                        ('hProcess', wintypes.HANDLE)]
        info = SHELLEXECUTEINFOW()
        info.cbSize = ctypes.sizeof(info); info.fMask = 0x40
        info.lpVerb = 'runas'; info.lpFile = 'msiexec.exe'
        info.lpParameters = subprocess.list2cmdline(args); info.nShow = 1
        shell = ctypes.WinDLL('shell32', use_last_error=True)
        kernel = ctypes.WinDLL('kernel32', use_last_error=True)
        shell.ShellExecuteExW.argtypes = [ctypes.POINTER(SHELLEXECUTEINFOW)]
        kernel.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
        kernel.GetExitCodeProcess.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD)]
        kernel.CloseHandle.argtypes = [wintypes.HANDLE]
        if not shell.ShellExecuteExW(ctypes.byref(info)):
            raise ctypes.WinError(ctypes.get_last_error())
        try:
            if kernel.WaitForSingleObject(info.hProcess, 900000) != 0:
                raise RuntimeError('LibreOffice installer has not finished; check the MSI log before retrying')
            code = wintypes.DWORD()
            if not kernel.GetExitCodeProcess(info.hProcess, ctypes.byref(code)):
                raise ctypes.WinError(ctypes.get_last_error())
            result = code.value
        finally:
            kernel.CloseHandle(info.hProcess)
    if result not in (0, 3010):
        raise RuntimeError('LibreOffice MSI failed: %s; log: %s' % (result, log))
    return result


def install_font(source):
    import winreg
    folder = Path(os.environ['LOCALAPPDATA']) / 'Microsoft/Windows/Fonts'
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / source.name
    shutil.copy2(source, target)
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER,
                         r'Software\Microsoft\Windows NT\CurrentVersion\Fonts') as key:
        winreg.SetValueEx(key, 'Noto Serif CJK SC (OpenType)', 0, winreg.REG_SZ, str(target))
    gdi = ctypes.WinDLL('gdi32', use_last_error=True)
    gdi.AddFontResourceExW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, ctypes.c_void_p]
    if not gdi.AddFontResourceExW(str(target), 0, None):
        raise RuntimeError('Unable to load the bundled Chinese font')
    return target


def install(root, quiet=False, force_office=False):
    if sys.platform != 'win32' or platform.machine().lower() not in ('amd64', 'x86_64'):
        raise RuntimeError('This bundle supports Windows 10/11 x64 only')
    manifest = verify_bundle(root)
    version = manifest['version']
    stamp = datetime.datetime.now().strftime('%Y%m%d-%H%M%S-%f')
    data = Path(os.environ['LOCALAPPDATA']) / 'GusuBuildingReview'
    run = data / 'install-logs' / stamp
    run.mkdir(parents=True)
    office = office_path()
    msi_code = None
    if not office or force_office:
        print('Installing the official LibreOffice package. Approve the Windows UAC prompt if shown.', flush=True)
        msi_code = install_office(root / 'LibreOffice.msi', run / 'libreoffice-msi.log', quiet)
        office = office_path()
    if not office:
        raise RuntimeError('LibreOffice executable was not found after installation')
    # Use a new runtime directory on every setup; upgrades never overwrite an in-use runtime.
    runtime = data / 'runtimes' / (version + '-' + stamp)
    shutil.copytree(root / 'python', runtime / 'python')
    font = install_font(root / 'fonts/NotoSerifCJKsc-Regular.otf')
    workbuddy = Path.home() / '.workbuddy'
    target = workbuddy / 'skills/gusu-building-review'
    backup = run / 'previous-skill'
    if target.exists():
        shutil.copytree(target, backup)
    target.mkdir(parents=True, exist_ok=True)
    source = root / 'skill/gusu-building-review'
    for p in source.rglob('*'):
        if p.is_file():
            dest = target / p.relative_to(source)
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(p, dest)
    config_path = workbuddy / 'gusu-building-review-runtime.json'
    if config_path.exists():
        shutil.copy2(config_path, run / 'previous-runtime.json')
    config = {'version': version, 'python': str(runtime / 'python/python.exe'),
              'python_args': ['-X', 'utf8'], 'soffice': str(office), 'font_dirs': [str(font.parent)],
              'install_log': str(run), 'msi_exit_code': msi_code, 'status': 'self_test_pending'}
    config_path.write_text(json.dumps(config, ensure_ascii=False, indent=2), encoding='utf-8')
    print('Running installed runtime self-test...', flush=True)
    test = subprocess.run([config['python'], *config['python_args'], str(target / 'scripts/verify_install.py'),
                           '--out', str(run / 'self-test')], capture_output=True, text=True,
                          encoding='utf-8', errors='replace', timeout=300,
                          env=dict(os.environ, PYTHONIOENCODING='utf-8'))
    (run / 'self-test.log').write_text(test.stdout + test.stderr, encoding='utf-8')
    config['status'] = 'ready' if test.returncode == 0 else 'self_test_failed'
    config['self_test_exit_code'] = test.returncode
    config_path.write_text(json.dumps(config, ensure_ascii=False, indent=2), encoding='utf-8')
    if test.returncode:
        raise RuntimeError('Installation self-test failed; inspect ' + str(run / 'self-test.log'))
    print(json.dumps(config, ensure_ascii=False, indent=2))
    return config


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--quiet', action='store_true', help='Unattended MSI UI for CI or managed setup')
    parser.add_argument('--force-office', action='store_true', help='Run the bundled official MSI even if already installed')
    args = parser.parse_args()
    try:
        install(Path(__file__).resolve().parent, args.quiet, args.force_office)
    except Exception as exc:
        print(str(exc), file=sys.stderr)
        sys.exit(1)
