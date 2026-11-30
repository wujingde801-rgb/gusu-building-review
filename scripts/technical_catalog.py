"""Expand discovery tasks; imported hints never become verified normative bases."""
import json
from pathlib import Path
CATALOG=Path(__file__).resolve().parents[1]/'assets/technical-checks.json'
MAP={'fire':['003','016'],'accessibility':['005'],'sanitary':['004','005'],'structure':['004'],'systems':['016'],'planning':['004'],'appearance':['004'],'construction':['006'],'identity':['001'],'consistency':['001'],'heritage':['004','006'],'district':['004']}
def snapshot(mode,specialty):
 data=json.loads(CATALOG.read_text(encoding='utf-8'))
 if mode=='specialty':
  prefixes=MAP.get(specialty,[])
  data['rules']=[r for r in data['rules'] if any(r['specialty'].startswith(p) for p in prefixes)]
 return data

def expand(data):
 result=[]
 for r in data['rules']:
  prompt=r['rule_id']+'：'+r['comparison_method']
  result.append({'id':'technical:'+r['rule_id'],'module':'technical','question':prompt,'canonical_question':prompt,'routing':'candidate','result':'pending','fact_ids':[],'basis':None,'comparison':'','action':'','risk':r.get('risk_level','unassessed'),'human':{'status':'pending','note':''},'applicability':{k:{'result':'unknown','reason':''} for k in ('identity','date','region','project_type','stage','scope','exceptions','conflicts')},'counterevidence':{'searched':[],'result':'unknown','reason':''},'required_facts':r.get('required_facts',[]),'object_reviews':[]})
 return result

def object_errors(check,objects,facts):
 if check['result'] not in {'conforming','violation','contradiction','optimization'}:return []
 errors=[];rows=check.get('object_reviews',[])
 if not rows:return ['技术检查未记录逐对象检查结果']
 ids=[r.get('object_id') for r in rows]
 if len(ids)!=len(set(ids)):errors.append('同项对象重复')
 for r in rows:
  if r.get('object_id') not in objects:errors.append('技术检查引用未知对象')
  if r.get('result') not in {'conforming','violation','contradiction','optimization','not_applicable'} or not r.get('comparison'):errors.append('逐对象结论或比较记录未完成')
  if not r.get('fact_ids') or any(f not in facts or f not in check.get('fact_ids',[]) for f in r.get('fact_ids',[])):errors.append('逐对象判断缺少对应项目事实')
  if r.get('result')=='violation' and check['result'] not in {'violation','contradiction'}:errors.append('不得以整体已核对掩盖对象不符合')
 return errors
