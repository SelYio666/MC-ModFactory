"""Validate model responses in memory. Only one explicitly selected entry can change."""
import json
import re
from copy import deepcopy
from .schema import unique, validate, require, read
from .extensions import ROOT
from .ai_gear import gear_spec, gear_entry
from .ai_roles import role_spec, apply_role
from .ai_motion import motion_spec, apply_motion
from .ai_logs import scrub_log, diagnosis_prompt

KINDS=('character','weapon','mob','tree','animation','diagnose')


def parse_object(text):
    require(isinstance(text,str) and 0<len(text)<=64000,'AI 输出为空或过长')
    text=text.strip()
    fence=re.fullmatch(r'```json\s*\n(.*)\n```',text,re.S|re.I)
    try:
        data=json.loads(fence[1] if fence else text,object_pairs_hook=unique)
        require(isinstance(data,dict),'只接受一个 JSON 对象')
        json.dumps(data,allow_nan=False,ensure_ascii=False).encode('utf8')
        return data
    except (UnicodeError,RecursionError,json.JSONDecodeError) as exc:
        raise ValueError('模型没有返回有效的单个 JSON 对象，请调整描述后重试') from exc


def gates(project):
    return [k for k in ('dodge','charge','ultimate') if any(k in w.get('arts',{}) for w in project.get('weapons',[]))]


def locate(project,kind,target):
    require(isinstance(target,str) and '/' in target,'请先选择目标')
    group,key=target.split('/',1)
    require(group=='characters' or (kind=='animation' and group=='mobs'),'目标类型不符')
    for i,r in enumerate(project.get(group,[])):
        if r['id']==key:return group,i,r
    raise ValueError('目标已不存在，请刷新项目')


def prompt_for(project,q):
    k=q.get('kind')
    require(k in KINDS,'未知生成类型')
    text=q.get('text','')
    require(isinstance(text,str) and len(text)<=1800 and '\0' not in text,'请将要求限制在 1800 字以内')
    if k=='diagnose':
        raw=q.get('log','')
        require(isinstance(raw,str) and raw.strip(),'请提供构建报错')
        return diagnosis_prompt(scrub_log(raw),text)
    require(text.strip(),'请填写生成要求')
    if k in ('tree','animation'):
        _,_,owner=locate(project,k,q.get('target'))
        spec=motion_spec(owner,q.get('slot')) if k=='animation' else role_spec(k,gates(project))
        if k=='tree':
            spec+='\n角色名 '+owner['name']+'，初始技能点 '+str(owner['startPoints'])+'。'
        elif 'model' in owner:
            spec+='\n骨骼父子关系 '+json.dumps({b['id']:b['parent'] for b in owner['model']['bones']},ensure_ascii=False)
    else:
        spec=role_spec(k,gates(project)) if k=='character' else gear_spec(k)
    return ('请为 Minecraft Java 1.21.1 的原创模组设计数据。不访问任何文件，不调用工具，不写代码。'
            '只回复合法 JSON 对象，不加解释或 Markdown。所有 id 用小写英文字母开头，仅用小写字母、数字、下划线，最长48。'
            '每秒20刻。严格遵守要求的节点数量、标签与数值。\n'+spec+'\n创作要求\n'+text)


def make_draft(project,kind,target,slot,data):
    require(kind in KINDS[:-1] and isinstance(data,dict),'生成类型或结果错误')
    idx=-1
    if kind in ('weapon','mob'):
        group='weapons' if kind=='weapon' else 'mobs'
        entry=gear_entry(kind,data)
    elif kind=='character':
        group='characters'
        base=read(ROOT/'examples/tide.character.json')
        entry=apply_role(kind,data,base,gates(project))
    else:
        group,idx,owner=locate(project,kind,target)
        entry=apply_motion(owner,slot,data) if kind=='animation' else apply_role(kind,data,owner,gates(project))
    candidate=deepcopy(project)
    if idx==-1:candidate.setdefault(group,[]).append(entry)
    else:candidate[group][idx]=entry
    validate(candidate,project['id'])
    return group,idx,entry


def preview_entry(kind,slot,entry):
    if kind=='animation':
        return (entry['model']['clips'] if 'model' in entry else entry['poses'])[slot]
    if kind=='tree':return entry['tree']
    return {k:v for k,v in entry.items() if k not in ('poses','hud','skin','model')}
