"""WorkBuddy regressions: retain the host proxy, use the shipped PDFium backend."""
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from runtime_support import ensure_dir
import page_cache, review, pdf_evidence, render_word
from pypdf import PdfWriter
from PIL import Image


class WorkBuddyTests(unittest.TestCase):
    def test_existing_directories_with_host_proxy(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp)/'a'/'b'
            ensure_dir(folder)
            real=Path.mkdir
            def proxy(path,*args,**kwargs):
                if path.exists():raise FileExistsError(str(path))
                return real(path,*args,**kwargs)
            with patch.object(Path,'mkdir',proxy):
                self.assertEqual(ensure_dir(folder),folder)
                self.assertEqual(ensure_dir(folder/'c'),folder/'c')
            file=folder/'f';file.write_text('x')
            with self.assertRaises(NotADirectoryError):ensure_dir(file)

    def test_pdfium_cache_and_repeated_evidence(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);pdf=root/'x.pdf'
            writer=PdfWriter();writer.add_blank_page(width=100,height=200);writer.write(pdf)
            with patch('page_cache.shutil.which',return_value=None):
                first=page_cache.render_page(pdf,1,400,root/'cache')
                second=page_cache.render_page(pdf,1,400,root/'cache')
                self.assertFalse(first['cache_hit']);self.assertTrue(second['cache_hit'])
                self.assertEqual(first['spec']['renderer'],'pypdfium2')
                with Image.open(first['path']) as im:self.assertEqual(im.size,(200,400))
                review.start(pdf,root/'project',{'name':'虚构运行测试','stage':'planning','protection_identity':'unknown'},'quick')
                state=root/'project/review.json'
                for _ in range(2):pdf_evidence.capture(state,1,[0,0,1,1],'虚构测试空白页',cache=root/'cache2')
                self.assertEqual(len(review.read(state)['evidence']),2)

    def test_font_config_and_fail_closed_word_conversion(self):
        import xml.etree.ElementTree as ET
        from docx import Document
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);fonts=ensure_dir(root/'字体 & font')
            config,dirs=render_word.font_config(root/'config',[fonts])
            xml=ET.parse(config)
            self.assertIn(str(fonts.resolve()),[x.text for x in xml.findall('dir')])
            doc=root/'x.docx';Document().save(doc)
            with patch('render_word.find_soffice',return_value=None):
                with self.assertRaises(RuntimeError):render_word.render(doc,root/'out')
            self.assertFalse((root/'out').exists())


if __name__ == '__main__':
    unittest.main()
