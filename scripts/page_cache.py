from runtime_support import ensure_dir
"""Temporary page render cache. Cache hits never assert visual reading or compliance."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import time


def digest(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def render_page(pdf, page, scale=2400, cache=None, poppler=None, expected_sha=None):
    started = time.perf_counter()
    from pypdf import PdfReader
    pdf = Path(pdf).resolve()
    sha = digest(pdf)
    if expected_sha and sha != expected_sha:
        raise ValueError('源PDF已变化，不能复用旧页图或旧证据')
    if not isinstance(page, int) or not 1 <= page <= len(PdfReader(pdf).pages):
        raise ValueError('非法PDF页码')
    if not isinstance(scale, int) or not 400 <= scale <= 12000:
        raise ValueError('渲染长边需为400至12000像素')
    exe = poppler or shutil.which('pdftoppm')
    if exe:
        exe = str(Path(exe).resolve())
        renderer = {'renderer': exe, 'renderer_mtime_ns': Path(exe).stat().st_mtime_ns}
    else:
        import pypdfium2 as pdfium
        from importlib.metadata import version
        renderer = {'renderer': 'pypdfium2', 'renderer_version': version('pypdfium2')}
    spec = {'source_sha256': sha, 'page': page, 'scale': scale,
            **renderer, 'format': 'png'}
    key = hashlib.sha256(json.dumps(spec, sort_keys=True).encode()).hexdigest()
    root = Path(cache) if cache else Path(tempfile.gettempdir()) / 'gusu-review-page-cache'
    folder = root / key
    image = folder / 'page.png'
    meta = folder / 'render.json'
    if image.is_file() and meta.is_file():
        try:
            record = json.loads(meta.read_text('utf-8'))
            if record['spec'] == spec and record['image_sha256'] == digest(image):
                return {**record, 'path': str(image.resolve()), 'cache_hit': True,
                        'elapsed_seconds': time.perf_counter() - started, 'visual_review': 'not_asserted'}
        except (ValueError, KeyError, OSError):
            pass
    ensure_dir(root)
    # Each render writes its own staging folder. A failed process cannot leave a valid cache entry.
    with tempfile.TemporaryDirectory(prefix='render-', dir=root) as tmp:
        stem = Path(tmp) / 'page'
        if exe:
            subprocess.run([exe, '-f', str(page), '-l', str(page), '-singlefile', '-scale-to',
                            str(scale), '-png', str(pdf), str(stem)], check=True,
                           timeout=60, capture_output=True)
        else:
            # PDFium applies the PDF page rotation; evidence coordinates use displayed pages.
            with pdfium.PdfDocument(str(pdf)) as document:
                pdfpage = document[page - 1]
                width, height = pdfpage.get_size()
                bitmap = pdfpage.render(scale=scale / max(width, height))
                try:
                    bitmap.to_pil().save(str(stem) + '.png')
                finally:
                    bitmap.close()
                    pdfpage.close()
        from PIL import Image
        generated = Path(str(stem) + '.png')
        with Image.open(generated) as check:
            check.verify()
        ensure_dir(folder)
        shutil.copyfile(generated, image)
        record = {'spec': spec, 'image_sha256': digest(image)}
        meta.write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding='utf-8')
    return {**record, 'path': str(image.resolve()), 'cache_hit': False,
            'elapsed_seconds': time.perf_counter() - started, 'visual_review': 'not_asserted'}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('pdf'); p.add_argument('--pages', required=True)
    p.add_argument('--scale', type=int, default=2400); p.add_argument('--cache'); p.add_argument('--poppler')
    a = p.parse_args()
    from text_index import parse_pages
    count = len(__import__('pypdf').PdfReader(a.pdf).pages)
    for page in parse_pages(a.pages, count):
        print(json.dumps(render_page(a.pdf, page, a.scale, a.cache, a.poppler), ensure_ascii=False))


if __name__ == '__main__':
    main()
