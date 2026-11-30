"""Coverage integration tests using synthetic project facts only."""
import copy
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from test_online_review import OnlineReviewTests
import technical_catalog
import review
import unittest
class CatalogTests(OnlineReviewTests):
    def test_counts_and_initial_state(self):
        data=technical_catalog.snapshot('detailed',None)
        self.assertEqual(len(data['rules']),162)
        self.assertFalse(any('湖南' in str(r) or '长沙' in str(r) for r in data['rules']))
        self.assertIn('FIRE-7.1.4-WIDE-STAIR-DIVISION',[r['rule_id'] for r in data['rules']])
        expanded=technical_catalog.expand(data)
        self.assertTrue(all(c['result']=='pending' and c['basis'] is None for c in expanded))
        self.assertTrue(len(self.state['checks'])>162)
    def test_cannot_delete_task(self):
        self.state['checks'].pop()
        self.assertTrue(any('原子检查' in e for e in review.validate(self.state)))
    def test_cannot_close_without_object_or_basis(self):
        c=next(c for c in self.state['checks'] if c['id']=='technical:FIRE-7.1.4-WIDE-STAIR-DIVISION')
        template=copy.deepcopy(self.check);template.update(id=c['id'],module=c['module'],canonical_question=c['canonical_question'],question=c['question'])
        c.update(template)
        self.assertTrue(any('逐对象' in e for e in review.validate(self.state)))
        self.state['objects']=[{'id':'stair1','type':'楼梯','pages':[1]}]
        c['object_reviews']=[{'object_id':'stair1','fact_ids':['f1'],'result':'violation','comparison':'模拟缺少分隔'}]
        self.assertEqual(review.validate(self.state),[])
        c['basis']=None
        self.assertTrue(review.validate(self.state))
    def test_specialty_filters(self):
        fire=technical_catalog.snapshot('specialty','fire')['rules']
        self.assertIn('FIRE-7.1.4-WIDE-STAIR-DIVISION',[r['rule_id'] for r in fire])
        self.assertLess(len(fire),162)
    def test_legacy_state_is_not_retroactively_expanded(self):
        self.state.pop('technical_snapshot'); self.state['checks']=[c for c in self.state['checks'] if c['module']!='technical']
        self.assertEqual(review.validate(self.state),[])
if __name__=='__main__':unittest.main(verbosity=2)
