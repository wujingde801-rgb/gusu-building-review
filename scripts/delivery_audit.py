#!/usr/bin/env python3
"""Audit recorded execution completeness, never infer professional correctness."""
import argparse
from collections import Counter
import json
from pathlib import Path


def audit(state):
    blockers = []
    def fail(cid, reason):
        blockers.append({'check_id': cid, 'reason': reason})
    checks = state.get('checks', [])
    if not checks:
        fail('项目', '没有检查清单')
    evidence = {e.get('id') for e in state.get('evidence', [])}
    logs = {v.get('id'): v for v in state.get('verification_log', [])}
    searches = {s.get('id'): s for s in state.get('standard_search_log', [])}
    rules = {r['rule_id']: r for r in state.get('technical_snapshot', {}).get('rules', [])}
    limited = state.get('mode') == 'quick'
    for page in state.get('inventory', []):
        if page.get('visual_status') == 'unseen' and not limited:
            fail('页面'+str(page.get('page')), '尚未视觉查看')
    for check in checks:
        cid = check.get('id', '缺编号')
        result = check.get('result')
        if result == 'pending':
            if not limited:
                fail(cid, '尚未审查；不能以资料不足替代未执行')
            continue
        ex = check.get('execution') or {}
        for field, label in [('scope_reason', '对象及适用范围理由'), ('steps_done', '真实已执行步骤'), ('standards_reason', '是否需查规范的理由')]:
            if not ex.get(field):
                fail(cid, '缺少'+label)
        refs = ex.get('evidence_ids', [])
        if not refs or any(ref not in evidence for ref in refs):
            fail(cid, '执行记录未关联有效项目证据')
        if 'local_work_remaining' not in ex or not isinstance(ex['local_work_remaining'], list):
            fail(cid, '未明确仍可独立完成的工作')
        elif ex['local_work_remaining']:
            fail(cid, '仍有本轮可执行工作：'+'；'.join(map(str, ex['local_work_remaining'])))
        shortages = ex.get('shortages', [])
        if result == 'insufficient':
            if not shortages:
                fail(cid, '资料不足未记录具体缺口和外部阻碍')
            for shortage in shortages:
                if shortage.get('cause') not in {'project_missing', 'source_unavailable', 'applicability_unresolved', 'judgment_external'} or not all(shortage.get(f) for f in ['missing', 'attempted', 'blocked_by']):
                    fail(cid, '缺项原因或实际尝试记录不完整')
        if result == 'not_applicable':
            continue  # Positive scope evidence is also checked by review.py validate.
        rule = rules.get(cid.removeprefix('technical:'), {})
        required = rule.get('authority_mode') == 'normative' or ex.get('standards_required') is True
        if not isinstance(ex.get('standards_required'), bool):
            fail(cid, '未判断本项是否需要正式规范')
        if not required:
            continue
        ids = ex.get('search_ids', [])
        found = [searches[i] for i in ids if i in searches]
        if not ids or len(found) != len(ids):
            fail(cid, '需要规范但无对应实际检索记录')
        for search in found:
            if not all(search.get(f) for f in ['query', 'url', 'accessed_on']):
                fail(cid, '规范查询缺少查询词、链接或日期')
            if search.get('outcome') not in {'read', 'fulltext_unavailable', 'not_relevant'}:
                fail(cid, '标准尚未读完；下载或元数据不能代替正文阅读')
        read_ids = ex.get('verification_ids', [])
        read_logs = [logs[i] for i in read_ids if i in logs]
        unavailable = bool(found) and all(s.get('outcome') == 'fulltext_unavailable' and s.get('failure') and s.get('fallback_attempt') for s in found)
        blocked_source = result == 'insufficient' and any(s.get('cause') == 'source_unavailable' for s in shortages)
        if unavailable and blocked_source and not read_ids:
            continue  # Genuine recorded source failure permits a bounded stage result.
        if not read_ids or len(read_logs) != len(read_ids):
            fail(cid, '需要规范但缺正式条文实际阅读记录')
        for log in read_logs:
            clauses = log.get('reviewed_clauses', [])
            if log.get('fulltext_status') != 'read' or not log.get('fulltext_url') or not clauses or any(not all(c.get(f) for f in ['clause', 'source_locator', 'observation']) for c in clauses):
                fail(cid, '正式条文阅读位置或上下文观察缺失')
        basis = check.get('basis') or {}
        vid = basis.get('verification_id')
        if not basis or vid not in read_ids:
            fail(cid, '已读规范未关联到本项正式依据')
        elif not any(c.get('clause') == basis.get('clause') and c.get('source_locator') == basis.get('source_locator') for c in logs.get(vid, {}).get('reviewed_clauses', [])):
            fail(cid, '本项依据与实际读过的条款位置不匹配')
    labels = {'pending': '尚未审查', 'insufficient': '资料或依据不足', 'contradiction': '图文矛盾', 'optimization': '建议优化', 'conforming': '已核对', 'violation': '明确不符合', 'not_applicable': '不适用'}
    counts = Counter(c.get('result') for c in checks)
    return {'execution_ready': not blockers, 'mode': state.get('mode'), 'check_counts': {labels.get(k, str(k)): v for k, v in counts.items()}, 'blocker_count': len(blockers), 'blockers': blockers, 'note': '仅核对执行记录；须另跑一致性校验，不能证明看图、条文理解、完整覆盖或专业结论正确。快速初筛允许保留未审项，不代表详细审查完成。'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('review')
    args = parser.parse_args()
    result = audit(json.loads(Path(args.review).read_text('utf-8')))
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result['execution_ready'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
