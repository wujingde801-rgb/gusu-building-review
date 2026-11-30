"""Export two editable Word documents from recorded findings, without mutating review state."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import tempfile
import time

LABELS={'insufficient':'资料不足','pending':'尚未审查','contradiction':'图文矛盾',
        'optimization':'优化建议','violation':'明确不符合','conforming':'已核对','not_applicable':'不适用'}
CATEGORY={'资料或依据不足':'资料不足','建议优化':'优化建议',**LABELS}


FIELD_LABELS={
    "accessibility": "无障碍通行",
    "accessibility_detail": "无障碍构造细节",
    "accessible_elevator": "无障碍电梯",
    "accessible_room": "无障碍用房",
    "accessible_room_detail": "无障碍用房细节",
    "accessible_route_gradient": "无障碍通路坡度",
    "code_basis_consistency": "规范依据一致性",
    "cross_drawing_consistency": "各图纸相互一致性",
    "detail_implementability": "节点实施可行性",
    "detail_traceability": "节点索引追溯",
    "document_traceability": "文件索引追溯",
    "door_window_identity": "门窗编号与属性",
    "door_window_safety": "门窗安全",
    "dormitory_acoustics": "宿舍隔声",
    "dormitory_refuse": "宿舍垃圾收集",
    "facade_safety_weather": "立面安全与耐候",
    "fire_egress": "消防疏散",
    "fire_rescue_openings": "消防救援窗口",
    "food_wet_room_vertical": "食品用房与湿区竖向关系",
    "function_layout": "功能布局",
    "height_clearance": "净高",
    "height_elevation": "高度与标高",
    "material_performance": "材料性能",
    "openings_rescue": "洞口与救援",
    "parapet_flashing": "女儿墙与泛水",
    "parking_special_spaces": "专用停车位",
    "pedestrian_vehicle_relationship": "人车流线关系",
    "project_applicability": "项目适用条件",
    "project_identity_function": "项目身份与功能",
    "project_scope_consistency": "项目范围一致性",
    "renewable_energy_safety": "可再生能源设施安全",
    "roof_access": "屋面可达性",
    "roof_drainage": "屋面排水",
    "roof_exit": "屋面出口",
    "roof_fall_protection": "屋面防坠落",
    "roof_guard": "屋面防护",
    "safety_coordination": "安全专业协调",
    "site_accessible_route": "场地无障碍通路",
    "site_assembly_space": "场地集散空间",
    "site_design_parameters": "场地设计参数",
    "site_elevation_relationship": "场地标高关系",
    "site_fire_access": "场地消防通道",
    "site_function_space": "场地功能空间",
    "site_vertical_drainage": "场地竖向与排水",
    "stair_geometry": "楼梯几何尺寸",
    "stair_guard": "楼梯防护",
    "vertical_relationship": "竖向关系",
    "waterproofing_detail": "防水节点",
    "wet_room_drainage": "湿区排水",
    "wet_room_hygiene": "湿区卫生",
    "window_sill_drainage": "窗台排水"
}

def normalize_findings(state):
    """Accept current finding records or the legacy id/result/check_id format."""
    rows=[];counts=Counter()
    for raw in state.get('review_findings',[]):
        f=dict(raw);category=CATEGORY.get(f.get('category'),f.get('category')) or LABELS.get(f.get('result'))
        if category not in LABELS.values():raise ValueError('意见分类未明确或不受支持')
        counts[category]+=1;number=category+str(counts[category])
        # Never silently renumber an explicitly authored Chinese report reference.
        if f.get('number') and f['number']!=number:raise ValueError('意见编号不连续，请先同步编号与交叉引用')
        f['number']=number;f['category']=category
        f['check_ids']=f.get('check_ids') or ([f['check_id']] if f.get('check_id') else [])
        f['shots']=f.get('screenshots') or f.get('shots') or []
        f['bases']=f.get('bases') or f.get('process_bases') or []
        rows.append(f)
    if not rows:raise ValueError('缺少审查意见记录；不能把201项原始检查直接当作主报告意见')
    return rows


def prepared_bases(state,finding):
    logs=state.get('verification_log',[]);out=[]
    for raw in finding['bases']:
        b=dict(raw);b['standard_code']=b.get('standard_code') or b.get('code','')
        recorded=[x for x in finding.get('process_bases',[]) if x.get('standard_code')==b['standard_code'] and x.get('clause')==b.get('clause')]
        if not b.get('force') and recorded:b['force']=recorded[0].get('force')
        if not b.get('source_locator') and b.get('page'):
            b['source_locator']=f"PDF物理第{b['page']}页，印刷第{b.get('printed','待核')}页"
        matches=[v for v in logs if v.get('standard_code')==b['standard_code'] and v.get('url')==b.get('url')]
        if len(matches)!=1:raise ValueError(finding['number']+'的依据未唯一关联核验记录')
        v=matches[0]
        if v.get('fulltext_status')!='read' or not any(x.get('clause')==b.get('clause') and x.get('source_locator')==b.get('source_locator') for x in v.get('reviewed_clauses',[])):
            raise ValueError(finding['number']+'的条款位置没有实际阅读记录')
        b['log']=v;out.append(b)
    return out


def export(state_path,outdir,poppler=None,font='仿宋_GB2312',allow_stage=False):
    started=time.perf_counter()
    import review
    import delivery_audit
    from page_cache import render_page,digest
    from PIL import Image
    from docx import Document
    from docx.shared import Mm,Pt,RGBColor
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    state_path=Path(state_path).resolve();state=review.read(state_path)
    errors=review.validate(state)
    if errors:raise ValueError('一致性校验未通过：'+'；'.join(errors[:5]))
    audit=delivery_audit.audit(state)
    if not audit['execution_ready'] and not allow_stage:raise ValueError('执行检查未通过；继续核查，真实阶段交付时显式使用--allow-stage')
    findings=normalize_findings(state);outdir=Path(outdir).resolve()
    if outdir.exists():raise ValueError('交付目录已存在，请用新版本目录保留历史')
    # Validate the complete plan before creating artifacts.
    evidence={e['id']:e for e in state['evidence']};checkids={c['id'] for c in state['checks']}
    shots=[];known_pages={p['page'] for p in state['inventory'] if p.get('visual_status')=='seen'}
    for f in findings:
        if not all(f.get(k) for k in ['title','comparison','action','pages','shots','check_ids']):raise ValueError(f['number']+'缺少意见、建议、位置、项目截图或对应检查项')
        if any(c not in checkids for c in f['check_ids']):raise ValueError(f['number']+'引用未知检查项')
        f['_bases']=prepared_bases(state,f)
        if not f['_bases'] and any((next(c for c in state['checks'] if c['id']==cid).get('execution') or {}).get('standards_required') for cid in f['check_ids']):
            raise ValueError(f['number']+'依赖正式规范，须显式提供已核依据及原文证据，不从检查摘要填入正文')
        for b in f['_bases']:
            if b.get('box') and (not b.get('image') or not Path(b['image']).is_file()):
                raise ValueError(f['number']+'的正式条文原页缺失，不能以页面编号代替截图')
            if not ((b.get('excerpt_verified') and (b.get('excerpt') or b.get('quote'))) or (b.get('image') and b.get('box'))):
                raise ValueError(f['number']+'缺少已核对的正式原文摘录或条文截图；请先核对并记录excerpt_verified，不能把摘要冒充原文')
        for shot in f['shots']:
            s=dict(shot) if isinstance(shot,dict) else dict(page=shot[0],bbox=shot[1])
            if s.get('page') not in known_pages:raise ValueError('截图页尚未实际视觉查看')
            box=s.get('bbox',[0,0,1,1])
            if len(box)!=4 or not all(isinstance(x,(float,int)) and 0<=x<=1 for x in box) or box[0]>=box[2] or box[1]>=box[3]:raise ValueError('截图坐标无效')
            s['bbox']=box;shots.append(s)
        f['_shots']=shots[-len(f['shots']):]
    before=digest(state_path);name=state['profile'].get('name','项目');date=state['date'];version=state.get('report_version',date)
    outdir.mkdir(parents=True);assets=outdir/'证据';assets.mkdir();reference_map=[]
    def newdoc(title):
        d=Document();s=d.sections[0];s.page_width=Mm(210);s.page_height=Mm(297)
        s.top_margin=s.bottom_margin=Mm(18);s.left_margin=s.right_margin=Mm(19)
        for key in ['Normal','Title','Heading 1','Heading 2','Caption']:
            st=d.styles[key];st.font.name=font;st._element.get_or_add_rPr().rFonts.set(qn('w:eastAsia'),font)
            st.font.size=Pt(10.5);st.font.color.rgb=RGBColor(0,0,0);st.paragraph_format.space_after=Pt(4)
            st.paragraph_format.line_spacing=1.05
        for key,sz in [('Title',20),('Heading 1',14),('Heading 2',11)]:d.styles[key].font.size=Pt(sz);d.styles[key].font.bold=True
        for st in d.styles:
            for el in list(st.element.xpath('.//w:pBdr')):el.getparent().remove(el)
        d.styles['Caption'].font.size=Pt(9)
        d.add_paragraph(title,style='Title');d.add_paragraph(f'{date}  版本 {version}  待人工复核')
        fp=s.footer.paragraphs[0];fp.alignment=1;fp.add_run('第 ')
        field=OxmlElement('w:fldSimple');field.set(qn('w:instr'),'PAGE');fp._p.append(field);fp.add_run(' 页')
        return d
    def para(d,text,bold=False):
        q=d.add_paragraph();q.add_run(str(text)).bold=bold
        if bold:q.paragraph_format.keep_with_next=True
        return q
    def link(d,label,url):
        if not review.valid_web_url(url):raise ValueError('无有效正式来源链接：'+label)
        q=d.add_paragraph();q.paragraph_format.space_after=Pt(2)
        h=OxmlElement('w:hyperlink');h.set(qn('r:id'),q.part.relate_to(url,'http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink',is_external=True))
        rr=OxmlElement('w:r');pr=OxmlElement('w:rPr');color=OxmlElement('w:color');color.set(qn('w:val'),'0563C1');pr.append(color);rr.append(pr)
        t=OxmlElement('w:t');t.text=label;rr.append(t);h.append(rr);q._p.append(h)
    def picture(d,path,caption,maxh=68):
        with Image.open(path) as im:w,h=im.size
        scale=min(170/w,maxh/h);q=d.add_paragraph();q.alignment=1
        q.add_run().add_picture(str(path),width=Mm(w*scale),height=Mm(h*scale));q.paragraph_format.keep_with_next=True
        d.add_paragraph(caption,style='Caption')
    main=newdoc(name+'审查报告');comp=newdoc(name+'审查伴生文档')
    mainfile=outdir/'审查报告.docx';compfile=outdir/'审查伴生文档.docx'
    counts=Counter(f['category'] for f in findings)
    para(main,'本报告就所收方案提出审查意见，供设计调整和人工复核，不替代法定审查、鉴定或审批。')
    para(main,'意见共'+str(len(findings))+'项：'+'、'.join(k+str(v)+'项' for k,v in counts.items())+'。',True)
    source=state['source'];unseen=[x['page'] for x in state['inventory'] if x.get('visual_status')!='seen']
    para(main,f"资料范围：{Path(source['path']).name}，共{source['pages']}页。未完成视觉核验页："+('、'.join(map(str,unseen)) if unseen else '无')+'。完整检查记录、规范核验日志与待补资料汇总见同版《审查伴生文档》。')
    if state['profile'].get('unknowns'):para(main,'影响判断的待确认条件：'+'；'.join(state['profile']['unknowns'])+'。')
    if not audit['execution_ready']:para(main,'阶段记录：执行检查未通过，尚有'+str(audit['blocker_count'])+'项执行缺口；不得解释为详细审查完成。',True)
    if any(c['result']=='pending' for c in state['checks']):para(main,'仍有尚未执行的检查，逐项见伴生文档。',True)
    for f in findings:
        h=main.add_heading(f['number']+' '+f['title'],1);h.paragraph_format.page_break_before=True
        para(main,'问题意见与建议',True);para(main,f['comparison']);para(main,'建议：'+f['action'])
        para(main,'页码与依据',True);para(main,'原PDF第'+'、'.join(map(str,f['pages']))+'页。')
        for note in f.get('reference_notes',[]):
            para(main,note['text'])
            for ref in note.get('sources',[]):
                if not any(ref['url'] in [v.get('url'),v.get('fulltext_url'),v.get('status_url')] for v in state.get('verification_log',[])):
                    raise ValueError('补充依据未关联本次实际核验记录')
        if not f['_bases']:
            for cid in f['check_ids']:
                c=next(c for c in state['checks'] if c['id']==cid)
                if c.get('basis'):
                    b=c['basis']
                    para(main,'依据：'+b.get('title','')+' '+b.get('clause','')+' '+b.get('source_locator',''))
                    para(main,b.get('excerpt','正式原文待补；保持待核实。'))
            if not f.get('reference_notes') and not any(next(c for c in state['checks'] if c['id']==cid).get('basis') for cid in f['check_ids']):
                para(main,'本项按项目内部图文与范围资料核查，不据此认定违反某条强制规范。')
        for b in f['_bases']:
            v=b['log'];para(main,b.get('title','')+' '+b['standard_code']+' '+str(b.get('version',''))+'版，第'+str(b.get('clause'))+'条；'+b['source_locator']+'；核验日期'+v['accessed_on'],True)
            para(main,'依据属性：'+{'mandatory':'强制性要求，仍须核实项目适用条件和例外','recommended':'推荐性要求，不直接据此判定违反强制规范','informative':'说明性依据，不独立作为强制要求'}.get(b.get('force'),'措辞属性待核定，不据此形成强制性不符合结论'))
            quote=b.get('excerpt') or b.get('quote')
            if quote:
                para(main,('正式原文摘录：' if b.get('excerpt_verified') else '条文内容（原文及上下文请据正式来源复核）：')+quote)
            if b.get('scope'):para(main,'适用条件与对应关系：'+b['scope'])
        para(main,'对应项目截图',True)
        for i,s in enumerate(f['_shots'],1):
            path=s.get('path')
            if path:
                path=Path(path)
                if not path.is_absolute():path=state_path.parent/path
                matches=[e for e in state['evidence'] if Path(e['path']).resolve()==path.resolve() and e['page']==s['page']]
                if len(matches)!=1 or digest(path)!=matches[0]['sha256']:raise ValueError('现成截图缺少唯一证据登记或已变更')
                img=path
            else:
                rendered=render_page(source['path'],s['page'],2400,poppler=poppler,expected_sha=source['sha256'])
                img=assets/f"{f['number']}-{i}.png"
                with Image.open(rendered['path']) as im:
                    w,h=im.size;im.crop(tuple(round(x*y) for x,y in zip(s['bbox'],[w,h,w,h]))).save(img)
            picture(main,img,f['number']+f" 图纸证据{i} 原PDF第{s['page']}页局部")
            reference_map.append({'number':f['number'],'page':s['page'],'bbox':s['bbox'],'path':str(img),'sha256':digest(img)})
        for i,b in enumerate(f['_bases'],1):
            path=b.get('image')
            if b.get('box'):
                if not path:raise ValueError('条文截图指定坐标但缺原页图片路径；请显式提供已核原页')
                with Image.open(path) as im:
                    w,h=im.size;target=assets/f"{f['number']}-条文{i}.png";im.crop(tuple(round(x*y) for x,y in zip(b['box'],[w,h,w,h]))).save(target)
                picture(main,target,b['standard_code']+' '+b['source_locator'],190)
    para(comp,'对应主报告：'+mainfile.name+'。两份文件项目、日期与版本一致；本文件保留完整查证与检查记录，不是设计方回复清单。')
    comp.add_heading('资料与执行范围',1);para(comp,'源文件：'+source['path']);para(comp,'源文件SHA256：'+source['sha256'])
    para(comp,'目录检查共'+str(len(state['checks']))+'项：'+'、'.join(k+str(v)+'项' for k,v in audit['check_counts'].items()))
    para(comp,'执行记录检查：'+('通过' if audit['execution_ready'] else '未通过')+'。仅检查记录完整性，不证明识图或专业结论正确。')
    for blocker in audit['blockers']:para(comp,blocker['check_id']+'：'+blocker['reason'])
    comp.add_heading('区位保护与报批核查',1)
    loc=state.get('location_review',{});para(comp,'位置：'+str(loc.get('location',{}).get('raw_address') or '待定位'))
    for key in ['designations','zones','actions','procedures']:
        for row in loc.get(key,[]):
            para(comp,str(row.get('name') or row.get('type') or '对象')+'：'+str(row.get('match_reason') or row.get('trigger_reason') or row.get('relation') or '详见实际记录'))
            for field in ['authority','authority_role','guide_locator','materials_sequence']:
                if row.get(field):para(comp,{'authority':'部门','authority_role':'角色','guide_locator':'办事依据','materials_sequence':'材料与顺序'}[field]+'：'+str(row[field]))
            for key2 in ['source_url','basis_url','guide_url']:
                if row.get(key2):link(comp,'官方来源',row[key2])
    for txt in loc.get('unresolved',[]):para(comp,'待确认：'+txt)
    comp.add_heading('线上依据与版本核验记录',1)
    for v in state.get('verification_log',[]):
        comp.add_heading(v.get('title','依据')+' '+v.get('standard_code',''),2)
        para(comp,'版本：'+str(v.get('version','待核'))+'；核验日期：'+str(v.get('accessed_on','待核')))
        para(comp,'来源身份：'+str(v.get('authority_note','待核'))+'；有效性说明：'+str(v.get('status_evidence','待核')))
        for row in v.get('reviewed_clauses',[]):para(comp,row['clause']+'；'+row['source_locator']+'；'+row['observation'])
    comp.add_heading('检索及失败记录',1)
    for log, include_link in (
        [(entry, False) for entry in state.get('standard_search_log', [])]
        + [(entry, True) for entry in loc.get('search_log', [])]
    ):
        para(comp,str(log.get('query',''))+'；日期：'+str(log.get('accessed_on') or log.get('checked_on') or '未记录')+'；结果：'+str(log.get('result') or {'read':'已读取所列条款','not_relevant':'非相关来源','fulltext_unavailable':'未取得全文'}.get(log.get('outcome'),'未记录')))
        for key in ['failure','fallback_attempt']:
            if log.get(key):para(comp,str(log[key]))
        if include_link and log.get('url'):link(comp,'检索来源',log['url'])
    comp.add_heading('逐项检查记录',1)
    object_names={o['id']:o['type'] for o in state.get('objects',[])}
    comp.add_heading('对象清单',2)
    for i,o in enumerate(state.get('objects',[]),1):
        para(comp,str(i)+' '+o['type']+'；原PDF第'+'、'.join(map(str,o['pages']))+'页。')
    # One table with fixed true grid widths, repeating header and nonsplitting rows.
    table=comp.add_table(rows=1,cols=4);table.style='Table Grid';table.autofit=False
    widths=[10,43,18,101]
    for col,w in zip(table.columns,widths):col.width=Mm(w)
    for cell,txt in zip(table.rows[0].cells,['序号','检查事项与对象','结果','实际核查与后续要求']):cell.text=txt
    header=OxmlElement('w:tblHeader');table.rows[0]._tr.get_or_add_trPr().append(header)
    rules={x['rule_id']:x for x in state.get('technical_snapshot',{}).get('rules',[])};mapping=[]
    for n,c in enumerate(state['checks'],1):
        rule=rules.get(c['id'].removeprefix('technical:'),{});title=c.get('review_label')
        if not title or re.search(r'(?:technical:|[A-Z]{3,}-)',title):
            facts=[x for x in rule.get('required_facts',[]) if re.search(r'[\u4e00-\u9fff]',x)]
            title='、'.join(facts) or rule.get('comparison_method') or c['question']
        title=re.sub(r'\b[a-z]+(?:[_.][a-z]+)*\b', lambda m: FIELD_LABELS.get(m.group().replace('.', '_'),m.group()),title)
        if not re.search(r'[\u4e00-\u9fff]',title):
            title='相关图纸与技术要求核对（详见内部编号对照）'
        cells=table.add_row().cells
        for cell,w in zip(cells,widths):cell.width=Mm(w)
        refs=[f['number'] for f in findings if c['id'] in f['check_ids']]
        names=list(dict.fromkeys(object_names.get(x.get('object_id'),'待定位对象') for x in c.get('object_reviews',[])))
        cells[0].text=str(n);cells[1].text=title+('\n对象：'+'、'.join(names) if names else '');cells[2].text=LABELS[c['result']]
        body=c['comparison']+'\n'+c['action'];b=c.get('basis') or {}
        if b:body+='\n依据：'+b.get('standard_code','')+' '+b.get('clause','')+'；'+b.get('source_locator','')
        if refs:body+='\n对应意见：'+'、'.join(refs)
        cells[3].text=body;table.rows[-1]._tr.get_or_add_trPr().append(OxmlElement('w:cantSplit'))
        mapping.append({'sequence':n,'check_id':c['id'],'finding_numbers':refs})
    for row in table.rows:
        for cell in row.cells:
            for q in cell.paragraphs:
                q.paragraph_format.space_after=Pt(2);q.paragraph_format.line_spacing=1
                for run in q.runs:run.font.size=Pt(8.5)
    comp.add_heading('待补充的项目资料及待确认条件',1)
    # Share identical attempt/blocker context, but retain every distinct missing input.
    # If the exact missing text already appears as the check's action, reference its table row.
    shortages={}
    for c in state['checks']:
        for short in c.get('execution',{}).get('shortages',[]):
            key=json.dumps({k:short.get(k) for k in ['cause','attempted','blocked_by']},ensure_ascii=False,sort_keys=True)
            entry=shortages.setdefault(key,{'shortage':short,'checks':[],'extra_missing':[]})
            entry['checks'].append(c['id'])
            if short.get('missing')!=c.get('action'):
                entry['extra_missing'].append((c['id'],short.get('missing','待明确')))
    for n,entry in enumerate(shortages.values(),1):
        sh=entry['shortage'];para(comp,str(n)+' '+{'project_missing':'项目资料待补充','applicability_unresolved':'适用条件待确认','source_unavailable':'正式来源尚未取得','judgment_external':'需外部专业输入'}.get(sh.get('cause'),'待补资料'),True)
        para(comp,'已核查：'+sh.get('attempted','待补')+'；仍需提供：'+sh.get('blocked_by','待补'))
        nums=[str(x['sequence']) for x in mapping if x['check_id'] in entry['checks']];para(comp,'对应检查序号：'+'、'.join(nums))
        para(comp,'各项具体待补材料已列于上述检查表的后续要求，按所列序号逐项提供；本汇总不合并或关闭各项判断。')
        for cid,text in entry['extra_missing']:
            seq=next(x['sequence'] for x in mapping if x['check_id']==cid)
            para(comp,'检查'+str(seq)+'另缺：'+text)
    if not shortages:para(comp,'无已记录的资料缺口；不据此推定工程全面合规。')
    comp.add_heading('复核安排与实际人工记录',1)
    for text in state.get('follow_up_priorities',[]):para(comp,text)
    human=state.get('human_review',{})
    para(comp,'人工确认：'+('尚未收到确认' if human.get('status') in [None,'pending'] else str(human.get('status'))))
    if human.get('note'):para(comp,human['note'])
    main.save(mainfile);comp.save(compfile)
    manifest={'source_state':str(state_path),'source_state_sha256':before,'source_pdf_sha256':source['sha256'],
              'review_date':date,'version':version,'findings':len(findings),'checks':len(mapping),
              'outputs':[{'role':'主报告','path':str(mainfile),'sha256':digest(mainfile)}, {'role':'伴生文档','path':str(compfile),'sha256':digest(compfile)}],
              'number_mapping':mapping,'screenshots':reference_map,'execution_ready':audit['execution_ready'],
              'visual_qa':'not_started','note':'导出只排版已记录内容，不改变阅读状态、审查结论或人工确认。必须分别渲染并逐页查看后交付。'}
    manifest['elapsed_seconds']=time.perf_counter()-started
    if digest(state_path)!=before:raise ValueError('导出过程中源台账发生变化，请重新导出')
    (outdir/'export-manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
    return manifest


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('state');p.add_argument('--out',required=True)
    p.add_argument('--poppler');p.add_argument('--font',default='仿宋_GB2312');p.add_argument('--allow-stage',action='store_true')
    a=p.parse_args();m=export(a.state,a.out,a.poppler,a.font,a.allow_stage);print(json.dumps({'outputs':m['outputs'],'visual_qa':m['visual_qa']},ensure_ascii=False,indent=2))


if __name__=='__main__':main()
