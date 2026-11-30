from runtime_support import ensure_dir
"""Bounded PDF text indexing; unreadable text queues OCR, never claims a page was read."""
import argparse
import json
from pathlib import Path
import re
import time


def parse_pages(spec, count):
    if not spec:
        return list(range(1, count + 1))
    found = set()
    for part in spec.split(','):
        if not re.fullmatch(r'\d+(?:-\d+)?', part.strip()):
            raise ValueError('页码应为5-8,12格式')
        pair = [int(x) for x in part.strip().split('-')]
        lo, hi = pair if len(pair) == 2 else (pair[0], pair[0])
        if not 1 <= lo <= hi <= count:
            raise ValueError('页码范围超出PDF或顺序错误')
        found.update(range(lo, hi + 1))
    return sorted(found)


def text_quality(text):
    stripped = re.sub(r'\s', '', text)
    bad = len(re.findall(r'\ufffd|[\ue000-\uf8ff]|\(cid:\d+\)|[\x00-\x08\x0e-\x1f]', stripped))
    cjk = len(re.findall(r'[\u3400-\u9fff]', stripped))
    if not stripped:
        return 'empty'
    if bad > max(2, len(stripped) * .02):
        return 'corrupted'
    # A Chinese standard represented only by Latin glyphs/numbers is not a usable Chinese index.
    if len(stripped) < 20 or cjk < 5:
        return 'needs_visual_check'
    return 'candidate_only'


def build_index(pdf, output, pages=None, mode='auto'):
    from pypdf import PdfReader
    if mode not in {'auto', 'all', 'none'}:
        raise ValueError('非法索引模式')
    reader = PdfReader(pdf); count = len(reader.pages)
    selected = parse_pages(pages, count) if pages else (list(range(1, count + 1)) if mode == 'all' else list(range(1, min(count, 10) + 1)))
    if mode == 'none': selected = []
    out = Path(output); ensure_dir(out)
    rows = []; started = time.perf_counter()
    for n in selected:
        try:
            text = reader.pages[n-1].extract_text() or ''; error = None
        except Exception as e:
            text = ''; error = type(e).__name__
        quality = text_quality(text)
        rows.append({'page': n, 'text': text, 'quality': quality, 'extract_error': error})
    # OCR is targeted to requested low-quality pages, not blindly launched over the whole book.
    plan = {'page_count': count, 'indexed_pages': selected,
            'unindexed_pages': [n for n in range(1, count+1) if n not in selected],
            'ocr_candidates': [x['page'] for x in rows if x['quality'] != 'candidate_only'],
            'visual_status': 'not_asserted', 'mode': mode,
            'elapsed_seconds': time.perf_counter()-started,
            'note': '文字质量仅用于定位分流；即使无乱码也须回看正式正文。未索引不等于缺页或无相关条款。'}
    (out/'text-pages.json').write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding='utf-8')
    (out/'text-index.txt').write_text('\n\n'.join(f"=== PDF物理页 {x['page']} ===\n{x['text']}" for x in rows), encoding='utf-8')
    (out/'index-plan.json').write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding='utf-8')
    return plan


def main():
    p = argparse.ArgumentParser(description=__doc__); p.add_argument('pdf'); p.add_argument('--out', required=True)
    p.add_argument('--pages'); p.add_argument('--mode', choices=['auto', 'all', 'none'], default='auto')
    a=p.parse_args(); print(json.dumps(build_index(a.pdf, a.out, a.pages, a.mode), ensure_ascii=False, indent=2))


if __name__ == '__main__': main()
