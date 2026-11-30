"""Render Word to PDF and page PNGs with an isolated LibreOffice profile and font config."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import xml.etree.ElementTree as ET
from runtime_support import ensure_dir, find_soffice, runtime_config


def font_config(output, extra=()):
    output = Path(output)
    ensure_dir(output)
    root = ET.Element('fontconfig')
    paths = [Path.home() / 'Library/Fonts', Path('/Library/Fonts'), Path('/System/Library/Fonts'),
             Path.home() / '.local/share/fonts', Path.home() / '.fonts', Path('/usr/share/fonts')]
    if os.environ.get('WINDIR'):
        paths.append(Path(os.environ['WINDIR']) / 'Fonts')
    paths.extend(Path(p) for p in runtime_config().get('font_dirs', []))
    paths.extend(Path(p).expanduser().resolve() for p in extra)
    directories = [str(p) for p in dict.fromkeys(paths) if p.is_dir()]
    for directory in directories:
        ET.SubElement(root, 'dir').text = directory
    ET.SubElement(root, 'cachedir').text = str(ensure_dir(output / 'cache').resolve())
    for family in ('仿宋_GB2312', 'FangSong', 'serif', 'sans-serif'):
        alias = ET.SubElement(root, 'alias')
        ET.SubElement(alias, 'family').text = family
        prefer = ET.SubElement(alias, 'prefer')
        for fallback in ('FangSong_GB2312', 'FangSong', 'Noto Serif CJK SC', 'Source Han Serif SC', 'SimSun', 'Hiragino Sans GB', 'PingFang SC'):
            if fallback != family:
                ET.SubElement(prefer, 'family').text = fallback
    path = output / 'fonts.conf'
    ET.ElementTree(root).write(path, encoding='utf-8', xml_declaration=True)
    return path, directories


def render(source, output, soffice=None, font_dirs=()):
    from pypdf import PdfReader
    from page_cache import render_page, digest
    source = Path(source).resolve()
    if not source.is_file() or source.suffix.lower() != '.docx':
        raise ValueError('请输入存在的docx文件')
    executable = find_soffice(soffice)
    if not executable:
        raise RuntimeError('未找到渲染组件。Windows请解压GitHub Release中的windows-x64完整包并运行install.cmd（附带LibreOffice、Python与字体）；其他系统可自行安装LibreOffice或用 --soffice 指定。不得将未渲染报告标为已验收。')
    output = Path(output).resolve()
    if output.exists():
        raise ValueError('渲染目录已存在，请使用新目录以保留历史')
    ensure_dir(output)
    config, directories = font_config(output / 'fonts', font_dirs)
    profile = ensure_dir(output / 'office-profile')
    env = dict(os.environ, FONTCONFIG_FILE=str(config), XDG_CACHE_HOME=str(output / 'fonts/cache'))
    process = subprocess.run([executable, '--headless', '--norestore',
                              '-env:UserInstallation=' + profile.as_uri(), '--convert-to', 'pdf',
                              '--outdir', str(output), str(source)], capture_output=True, text=True, encoding='utf-8', errors='replace',
                             timeout=180, env=env)
    (output / 'conversion.log').write_text(process.stdout + process.stderr, encoding='utf-8')
    if process.returncode:
        raise RuntimeError('Word转PDF失败，请查看conversion.log')
    pdf = output / (source.stem + '.pdf')
    if not pdf.is_file():
        raise RuntimeError('转换未生成PDF，请查看conversion.log')
    pages = len(PdfReader(pdf).pages)
    images = []
    for page in range(1, pages + 1):
        item = render_page(pdf, page, cache=output / 'page-cache')
        # Keep final page images together for the caller to inspect in order.
        import shutil
        target = output / ('page-%03d.png' % page)
        shutil.copyfile(item['path'], target)
        images.append(str(target))
    result = {'source': str(source), 'source_sha256': digest(source), 'pdf': str(pdf),
              'pages': pages, 'page_images': images, 'font_directories': directories,
              'font_config': str(config), 'visual_qa': 'not_started',
              'note': '须实际逐页查看中文、分页与截图；程序成功不等于视觉验收。缺字时安装合法中文字体或用 --font-dir 指定后在新目录重渲染。'}
    (output / 'render-result.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
    return result


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('source'); p.add_argument('--out', required=True)
    p.add_argument('--soffice'); p.add_argument('--font-dir', action='append', default=[])
    a = p.parse_args()
    try:
        print(json.dumps(render(a.source, a.out, a.soffice, a.font_dir), ensure_ascii=False, indent=2))
    except Exception as exc:
        print(str(exc), file=sys.stderr)
        sys.exit(1)
