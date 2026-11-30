"""Check real Chinese DOCX -> PDF -> PNG output; never mark human/visual review done."""
from pathlib import Path
import argparse
import json
from runtime_support import ensure_dir
from render_word import render


def verify(output):
    from docx import Document
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from docx.shared import Inches
    from pypdf import PdfReader
    from PIL import Image, ImageDraw
    output = Path(output).resolve()
    if output.exists():
        raise ValueError('Use a fresh self-test directory')
    ensure_dir(output)
    picture = output / '测试截图.png'
    im = Image.new('RGB', (640, 200), 'white')
    ImageDraw.Draw(im).rectangle((20, 20, 620, 180), outline='blue', width=4)
    im.save(picture)
    results = []
    for name in ('主报告', '伴生文档'):
        doc = Document()
        style = doc.styles['Normal']
        style.font.name = 'Noto Serif CJK SC'
        props = style.element.get_or_add_rPr()
        fonts = OxmlElement('w:rFonts'); fonts.set(qn('w:eastAsia'), 'Noto Serif CJK SC'); props.append(fonts)
        doc.add_paragraph('姑苏建筑审查安装测试：' + name)
        doc.add_paragraph('虚构样例，仅验证中文、表格、截图与分页，不构成审查结论。')
        table = doc.add_table(rows=2, cols=2)
        table.cell(0, 0).text = '检查事项'; table.cell(0, 1).text = '检查状态'
        table.cell(1, 0).text = '无障碍通行'; table.cell(1, 1).text = '尚未审查'
        doc.add_picture(str(picture), width=Inches(5.5))
        doc.add_page_break(); doc.add_paragraph('第二页：人工确认尚未收到。')
        path = output / (name + '.docx'); doc.save(path)
        result = render(path, output / ('render-' + name))
        pdf = PdfReader(result['pdf'])
        text = ''.join(p.extract_text() for p in pdf.pages)
        if len(pdf.pages) != 2 or '姑苏建筑审查安装测试' not in text or '人工确认尚未收到' not in text:
            raise RuntimeError('Chinese text or pagination self-test failed: ' + name)
        for image in result['page_images']:
            with Image.open(image) as page:
                if page.width < 100 or page.height < 100:
                    raise RuntimeError('Invalid page image')
        results.append(result)
    report = {'runtime_test': 'pass', 'documents': results, 'visual_qa': 'not_started',
              'note': '自动检查证明转换链路与中文文本可用；仍须在WorkBuddy逐页查看正式报告，不等于人工验收。'}
    (output / 'self-test-result.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__); parser.add_argument('--out', required=True)
    print(json.dumps(verify(parser.parse_args().out), ensure_ascii=False, indent=2))
