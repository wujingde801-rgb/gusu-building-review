"""Safety and reuse regressions; synthetic fixtures, never real compliance conclusions."""
import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
sys.path.insert(0,str(Path(__file__).resolve().parent))
import page_cache,text_index,workplan,export_word,review
from test_online_review import OnlineReviewTests
from pypdf import PdfWriter
from PIL import Image


class PageCacheTests(unittest.TestCase):
    def test_reuse_quality_source_and_corruption(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp);pdf=p/'x.pdf';w=PdfWriter();w.add_blank_page(width=100,height=100);w.write(pdf)
            exe=p/'renderer';exe.write_text('test', encoding='utf-8');calls=[]
            def render(cmd,**kwargs):
                calls.append(cmd);Image.new('RGB',(400,400),'white').save(cmd[-1]+'.png')
            with patch('page_cache.subprocess.run',side_effect=render):
                a=page_cache.render_page(pdf,1,400,p/'cache',str(exe))
                b=page_cache.render_page(pdf,1,400,p/'cache',str(exe))
                self.assertFalse(a['cache_hit']);self.assertTrue(b['cache_hit']);self.assertEqual(len(calls),1)
                page_cache.render_page(pdf,1,800,p/'cache',str(exe));self.assertEqual(len(calls),2)
                Path(a['path']).write_bytes(b'corrupt')
                self.assertFalse(page_cache.render_page(pdf,1,400,p/'cache',str(exe))['cache_hit'])
                self.assertEqual(len(calls),3)
                with self.assertRaises(ValueError):page_cache.render_page(pdf,1,400,p/'cache',str(exe),expected_sha='old')
                self.assertEqual(b['visual_review'],'not_asserted')


class IndexAndPlanTests(unittest.TestCase):
    def test_index_is_bounded_and_not_reading(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp);pdf=p/'x.pdf';w=PdfWriter()
            for _ in range(25):w.add_blank_page(width=100,height=100)
            w.write(pdf);plan=text_index.build_index(pdf,p/'index')
            self.assertEqual(plan['indexed_pages'],list(range(1,11)));self.assertEqual(len(plan['unindexed_pages']),15)
            self.assertEqual(plan['visual_status'],'not_asserted')
            self.assertEqual(text_index.parse_pages('2-4,4,9',25),[2,3,4,9])
            for bad in ['0','26','4-2','1,x']:
                with self.assertRaises(ValueError):text_index.parse_pages(bad,25)
            self.assertEqual(text_index.text_quality('(cid:123)'*50),'corrupted')
    def test_plan_never_filters_or_autocloses(self):
        state={'source':{'sha256':'a'},'profile':{},'date':'2026-11-23','checks':[{'id':'technical:X','module':'technical','result':'pending'}],
               'technical_snapshot':{'rules':[{'rule_id':'X','authority_mode':'normative','basis_hint':{'display_name':'《测试》GB 55019-2021','article':'2.1.1'}}]},'inventory':[{'page':1,'visual_status':'unseen'}]}
        original=copy.deepcopy(state);a=workplan.build(state,state,'document')
        self.assertEqual(state,original);self.assertEqual(a['check_ids'],['technical:X']);self.assertEqual(a['page_queue'],[1])
        self.assertTrue(a['reuse']['document_only_eligible']);self.assertIn('GB55019-2021',a['standard_batches'])
        changed=copy.deepcopy(state);changed['date']='2026-11-24';b=workplan.build(changed,state,'document')
        self.assertFalse(b['reuse']['document_only_eligible'])
        self.assertFalse(workplan.build(state,state,'review')['reuse']['document_only_eligible'])
        for key in ['review_findings','inventory','human_review']:
            changed=copy.deepcopy(state);changed[key]=[{'page':1,'visual_status':'seen'}] if key=='inventory' else [{'changed':True}]
            self.assertFalse(workplan.build(changed,state,'document')['reuse']['document_only_eligible'])


class IdentityDependencyTests(OnlineReviewTests):
    def independent(self):
        self.state['profile']['protection_identity']='unknown'
        self.state['objects']=[{'id':'o1','type':'测试门口','pages':[1]}]
        self.check['identity_dependency']={'mode':'independent','reason':'模拟正式条文及例外已查，该尺寸判断不受保护身份影响；不涉及改变保护构件',
            'fact_ids':['f1'],'object_ids':['o1'],'basis_reference':{k:self.b[k] for k in ['verification_id','clause','source_locator']}}
        # Use a common safety module; identity/heritage obligations remain identity-dependent.
        target=next(c for c in self.state['checks'] if c['module']=='accessibility')
        keep={k:target[k] for k in ['id','module','question','canonical_question']}
        target.update(copy.deepcopy(self.check));target.update(keep)
        self.check['result']='pending';return target
    def test_global_unknown_default_blocked(self):
        self.state['profile']['protection_identity']='unknown'
        self.assertTrue(review.validate(self.state))
    def test_explicit_independence_retains_all_other_gates(self):
        c=self.independent();self.assertEqual(review.validate(self.state),[])
        c['applicability']['exceptions']['result']='unknown';self.assertTrue(review.validate(self.state))
    def test_no_blanket_identity_bypass(self):
        c=self.independent();c['identity_dependency']['object_ids']=[];self.assertTrue(review.validate(self.state))
        c['identity_dependency']['object_ids']=['o1'];c['identity_dependency']['basis_reference']['clause']='9.9';self.assertTrue(review.validate(self.state))


class ExportTests(OnlineReviewTests):
    def fixture(self):
        self.check.update(result='insufficient')
        self.state['review_findings']=[{'category':'资料不足','number':'资料不足1','title':'测试门口净宽待核',
            'comparison':'模拟项目缺少门净宽，未判合规。','action':'补完成面净宽。','pages':[1],
            'check_ids':[self.check['id']], 'shots':[{'page':1,'bbox':[0,0,1,1],'path':str(self.root/'e.png')}],
            'bases':[dict(self.b,excerpt_verified=True)]}]
        path=self.root/'state.json';path.write_text(json.dumps(self.state,ensure_ascii=False), encoding='utf-8');return path
    def test_two_docs_preserve_source_and_split_tables(self):
        from docx import Document
        p=self.fixture();before=p.read_bytes();out=self.root/'export'
        m=export_word.export(p,out,allow_stage=True)
        self.assertEqual(p.read_bytes(),before);self.assertEqual(len(m['outputs']),2);self.assertEqual(m['visual_qa'],'not_started')
        main=Document(out/'审查报告.docx');comp=Document(out/'审查伴生文档.docx')
        self.assertFalse(main.tables);self.assertEqual(len(comp.tables[0].rows)-1,len(self.state['checks']))
        self.assertIn('资料不足1','\n'.join(x.text for x in main.paragraphs))
        self.assertIn(self.b['excerpt'], '\n'.join(x.text for x in main.paragraphs))
        for document in (main, comp):
            self.assertFalse(any(rel.is_external for rel in document.part.rels.values()))
        with self.assertRaises(ValueError):export_word.export(p,out,allow_stage=True)
    def test_export_blocks_unread_clause_or_unverified_quote(self):
        p=self.fixture();self.state['review_findings'][0]['bases'][0].pop('excerpt_verified')
        p.write_text(json.dumps(self.state), encoding='utf-8');out=self.root/'out'
        with self.assertRaises(ValueError):export_word.export(p,out,allow_stage=True)
        self.assertFalse(out.exists())
        p=self.fixture();self.state['review_findings'][0]['bases'][0]['clause']='9.9';p.write_text(json.dumps(self.state), encoding='utf-8')
        with self.assertRaises(ValueError):export_word.export(p,out,allow_stage=True)



class SourceFailureTests(unittest.TestCase):
    def test_authentication_json_is_not_network_or_pdf_success(self):
        import ccsn
        raw=json.dumps({'error_response':{'Code':'-1','Msg':'用户未登陆'}},ensure_ascii=False).encode()
        with self.assertRaises(ccsn.SourceResponseError) as cm:ccsn.reject_api_error(raw)
        self.assertEqual(cm.exception.failure_type,'authentication_required')
        self.assertIsNone(ccsn.reject_api_error(b'%PDF-1.7'))
        self.assertIsNone(ccsn.reject_api_error(b'{"List":[]}'))

if __name__=='__main__':unittest.main()
