import copy
import sys
from pathlib import Path
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import delivery_audit

class CompletionTests(unittest.TestCase):
    def state(self):
        return {'mode':'detailed', 'inventory':[{'page':1,'visual_status':'seen'}],
                'evidence':[{'id':'E1'}], 'checks':[{'id':'technical:T1','result':'insufficient',
                'execution':{'scope_reason':'公共场地入口高差','steps_done':['比对入口及竖向图'],
                'evidence_ids':['E1'],'standards_required':True,'standards_reason':'核无障碍路线',
                'search_ids':['S1'],'verification_ids':['V1'],'local_work_remaining':[],
                'shortages':[{'cause':'project_missing','missing':'坡道净宽','attempted':'检查入口尺寸与总图','blocked_by':'需设计方补图'}]},
                'basis':{'verification_id':'V1','clause':'2.1.1','source_locator':'正文2页'}}],
                'standard_search_log':[{'id':'S1','query':'模拟标准','url':'https://example.org','accessed_on':'2026-11-20','outcome':'read'}],
                'verification_log':[{'id':'V1','fulltext_status':'read','fulltext_url':'https://example.org/full.pdf',
                  'reviewed_clauses':[{'clause':'2.1.1','source_locator':'正文2页','observation':'测试句段及上下文'}]}],
                'technical_snapshot':{'rules':[{'rule_id':'T1','authority_mode':'normative'}]}}
    def test_project_dimension_missing_does_not_require_false_compliance(self):
        self.assertTrue(delivery_audit.audit(self.state())['execution_ready'])
    def test_global_standard_without_check_link_is_not_completion(self):
        s=self.state();s['checks'][0]['basis']=None
        self.assertFalse(delivery_audit.audit(s)['execution_ready'])
    def test_download_is_not_reading(self):
        s=self.state();s['standard_search_log'][0]['outcome']='pdf_fetched';s['verification_log'][0]['fulltext_status']='not_started'
        self.assertFalse(delivery_audit.audit(s)['execution_ready'])
    def test_relabelling_unperformed_work_cannot_pass(self):
        s=self.state();s['checks'][0]['execution']['steps_done']=[]
        self.assertFalse(delivery_audit.audit(s)['execution_ready'])
        s=self.state();s['checks'][0]['execution']['local_work_remaining']=['阅读已取得的正文']
        self.assertFalse(delivery_audit.audit(s)['execution_ready'])
    def test_pending_detailed_fails_quick_remains_limited(self):
        s=self.state();s['checks'][0]['result']='pending'
        self.assertFalse(delivery_audit.audit(s)['execution_ready'])
        s['mode']='quick';self.assertTrue(delivery_audit.audit(s)['execution_ready'])
    def test_source_failure_requires_real_attempt_and_fallback(self):
        s=self.state();c=s['checks'][0];c['basis']=None;c['execution']['verification_ids']=[]
        c['execution']['shortages'][0]['cause']='source_unavailable'
        s['standard_search_log'][0].update(outcome='fulltext_unavailable',failure='测试超时',fallback_attempt='测试官方替代入口也失败')
        self.assertTrue(delivery_audit.audit(s)['execution_ready'])
        del s['standard_search_log'][0]['fallback_attempt']
        self.assertFalse(delivery_audit.audit(s)['execution_ready'])
    def test_wrong_clause_link_is_blocked(self):
        s=self.state();s['checks'][0]['basis']['clause']='9.9'
        self.assertFalse(delivery_audit.audit(s)['execution_ready'])

if __name__=='__main__':unittest.main()
