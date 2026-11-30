"""Read-only grouped work and dependency plan. Never deletes tasks or changes conclusions."""
import argparse
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import re


def fingerprint(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True).encode()).hexdigest()


def build(state, previous=None, intent='review'):
    if intent not in {'review', 'revision', 'document'}: raise ValueError('非法任务类型')
    rules={r['rule_id']:r for r in state.get('technical_snapshot',{}).get('rules',[])}
    standards=defaultdict(list); topics=defaultdict(list); objects=defaultdict(list); unlocated=[]
    for c in state['checks']:
        rule=rules.get(c['id'].removeprefix('technical:'),{})
        hint=rule.get('basis_hint') or {}; b=c.get('basis') or {}
        display=hint.get('display_name') or ''
        match=re.search(r'(?:GB(?:\s*/\s*T)?|JGJ(?:\s*/\s*T)?|DB\d+(?:\s*/\s*T)?)\s*\d+\s*-\s*\d{4}',display)
        code=b.get('standard_code') or (re.sub(r'\s+','',match.group()) if match else None)
        if rule.get('authority_mode')=='normative' or (c.get('execution') or {}).get('standards_required'):
            # Exclusion is preserved, never inferred from absent drawings or a failed lookup.
            if c.get('result')!='not_applicable':
                standards[code or '尚待定位正式标准'].append({'check_id':c['id'], 'clause_hint':b.get('clause') or hint.get('article'), 'status':c['result']})
        else: topics[rule.get('coverage_topic') or c['module']].append(c['id'])
        refs=[x.get('object_id') for x in c.get('object_reviews',[]) if x.get('object_id')]
        if not refs: unlocated.append(c['id'])
        for oid in dict.fromkeys(refs):objects[oid].append(c['id'])
    plan={'intent':intent, 'check_count':len(state['checks']), 'check_ids':[c['id'] for c in state['checks']],
          'standard_batches':dict(standards), 'topic_batches':dict(topics),
          'object_batches':dict(objects), 'checks_needing_object_location':unlocated,
          'page_queue':[x['page'] for x in state.get('inventory',[]) if x.get('visual_status')!='seen'],
          'notice':'标准和条号为定位线索；分组不表示已读、不适用、通过或可省略子义务。每项仍须独立回写实际证据。'}
    if previous:
        same_pdf=state['source']['sha256']==previous['source']['sha256']
        same_catalog=fingerprint(state.get('technical_snapshot'))==fingerprint(previous.get('technical_snapshot'))
        same_profile=fingerprint(state.get('profile'))==fingerprint(previous.get('profile'))
        same_date=state.get('date')==previous.get('date')
        substantive=['checks','facts','objects','evidence','inventory','verification_log',
                     'standard_search_log','location_review','review_findings','human_review']
        changed=[key for key in substantive if fingerprint(state.get(key))!=fingerprint(previous.get(key))]
        exact=same_pdf and same_catalog and same_profile and same_date and not changed
        plan['reuse']={'same_pdf':same_pdf,'same_catalog':same_catalog,'same_profile':same_profile,
                       'same_review_date':same_date,'changed_sections':changed,
                       'document_only_eligible':intent=='document' and exact,
                       'mechanical_page_cache_eligible':same_pdf,
                       'required_reassessment':'用户要求重新审查时仍按review执行；日期变化重核现行性，未知条件继续保留。' if intent=='review' else '受影响事实、对象、条文与跨图关系须复核，不能仅复用旧通过状态。',
                       'source_change_action':'新建审查工作区；可用页图指纹辅助定位变化，完整目录保留。' if not same_pdf else '可复用机械产物；视觉阅读与适用性判断单独记录。'}
    return plan


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('state');p.add_argument('--previous')
    p.add_argument('--intent',choices=['review','revision','document'],default='review');p.add_argument('--out',required=True)
    a=p.parse_args();out=Path(a.out)
    if out.exists():raise ValueError('计划文件已存在，请使用新版本文件名')
    state=json.loads(Path(a.state).read_text('utf-8'));prev=json.loads(Path(a.previous).read_text('utf-8')) if a.previous else None
    out.write_text(json.dumps(build(state,prev,a.intent),ensure_ascii=False,indent=2),encoding='utf-8')
    print(str(out.resolve()))


if __name__=='__main__':main()
