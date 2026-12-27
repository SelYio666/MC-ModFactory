"""Per-workbench job ledger. The AI endpoint never writes project files."""
import json
import re
import secrets
import threading
from .foreman import Foreman, AGENTS
from .schema import read, require
from .ai_inputs import prompt_for, parse_object, make_draft, preview_entry
from .ai_logs import scrub_log

LABELS=dict(character='角色',weapon='武器',mob='生物',tree='技能树',animation='骨骼动画',diagnose='编译诊断')


class Assistant:
    def __init__(self,studio,client=None):
        self.studio=studio
        self.client=client or Foreman()
        self.lock=threading.RLock()
        self.jobs={}
        self.auto={}

    def project(self,mid,rev):
        from .studio import digest
        with self.studio.lock:
            folder=self.studio.folder(mid)
            require(digest(folder)==rev,'项目已修改，请刷新后重新生成')
            return read(folder/'project.json')

    def log(self,mid,run):
        from .studio import plain
        require(isinstance(run,str) and re.fullmatch('r[0-9]+',run),'缺少构建记录')
        base=plain(self.studio.root/'builds'/mid/run)
        report=read(plain(base/'report.json'))
        require(report.get('state')=='failed' and report.get('id')==mid,'只分析本项目失败的构建')
        logfile=plain(base/'gradle.log')
        if logfile.is_file():
            with logfile.open('rb') as f:
                offset=max(0,logfile.stat().st_size-262144)
                f.seek(offset)
                raw=f.read(262144).decode('utf8','replace')
                if offset:raw=raw.partition('\n')[2]
        else:raw=''
        return scrub_log(raw or report.get('error',''))

    def submit(self,mid,rev,q,prompt):
        agent=q['agent']
        require(isinstance(agent,str) and agent in AGENTS,'请选择已支持的 AI')
        job,cwd=self.client.submit(agent,prompt)
        row=dict(mid=mid,rev=rev,agent=agent,cwd=cwd,kind=q['kind'],target=q.get('target',''),
                 slot=q.get('slot',''),run=q.get('run',''),lock=threading.Lock())
        with self.lock:
            self.jobs[job]=row
            if len(self.jobs)>64:
                self.jobs.pop(next(iter(self.jobs)))
        return dict(job_id=job,status='running')

    def result(self,job,row):
        with row['lock']:
            if 'result' in row:return row['result']
            text=self.client.collect(row['agent'],job,row['cwd'])
            if text is None:return dict(job_id=job,status='running')
            kind=row['kind']
            if kind=='diagnose':
                out=dict(summary='编译诊断 · 建议需人工复核',preview=text[:24000],token='')
            else:
                try:
                    project=self.project(row['mid'],row['rev'])
                    group,i,item=make_draft(project,kind,row['target'],row['slot'],parse_object(text))
                    summary=('新增' if i<0 else '替换')+LABELS[kind]+' · '+item['name']
                    if kind=='animation':summary+=' / '+row['slot']
                    preview=preview_entry(kind,row['slot'],item)
                    if i>=0:
                        old=project[group][i]
                        before=preview_entry(kind,row['slot'],old) if kind=='tree' else (
                            old['model']['clips'] if 'model' in old else old['poses']).get(row['slot'])
                        preview={'生成结果':preview,'原有内容':before}
                    out=dict(summary=summary,preview=json.dumps(preview,ensure_ascii=False,indent=2),
                             token=secrets.token_hex(16))
                    row['draft']=dict(group=group,index=i,entry=item,kind=kind,slot=row['slot'])
                except (ValueError,KeyError,TypeError,OverflowError,RecursionError) as err:
                    out=dict(summary='未通过本地校验，未应用',preview=(str(err)[:500]+'\n\n'+text[:12000]).encode('utf8','replace').decode('utf8'),token='')
            out.update(job_id=job,status='done')
            row['result']=out
            return out

    def on_failure(self,mid,run):
        from .studio import digest
        agent=self.auto.get(mid)
        if not agent or not run:return
        try:
            q=dict(agent=agent,kind='diagnose',run=run,log=self.log(mid,run))
            prompt=prompt_for({},q)
            result=self.submit(mid,digest(self.studio.folder(mid)),q,prompt)
            update=dict(ai_job=result['job_id'])
        except Exception as err:
            update=dict(ai_error=str(err)[:240])
        with self.studio.lock:
            if self.studio.job.get('mid')==mid and self.studio.job.get('run')==run:
                self.studio.job.update(update)

    def dispatch(self,q):
        action,mid=q['action'],q.get('mid')
        self.studio.folder(mid)
        if action=='ai_info':
            return dict(self.client.info(),auto=self.auto.get(mid,''))
        if action=='ai_auto':
            agent=q.get('agent','')
            require(agent=='' or agent in AGENTS,'未知入口')
            if agent:self.auto[mid]=agent
            else:self.auto.pop(mid,None)
            return True
        if action=='ai_log':return self.log(mid,q.get('run'))
        if action in ('ai_preview','ai_submit'):
            project=self.project(mid,q.get('rev'))
            prompt=prompt_for(project,q)
            if action=='ai_preview':return dict(prompt=prompt)
            require(q.get('prompt')==prompt,'发送内容已改变，请重新预览')
            return self.submit(mid,q['rev'],q,prompt)
        if action=='ai_recent':
            with self.lock:
                return [dict(job_id=k,kind=v['kind'],agent=v['agent'],run=v['run'])
                        for k,v in reversed(self.jobs.items()) if v['mid']==mid][:12]
        if action=='ai_status':
            job=q.get('job_id')
            with self.lock:row=self.jobs.get(job)
            require(row and row['mid']==mid,'请从本次工作台工单中选择')
            return self.result(job,row)
        if action=='ai_draft':
            token=q.get('token')
            with self.lock:
                row=next((v for v in self.jobs.values() if v['mid']==mid and token
                          and v.get('result',{}).get('token')==token),None)
            require(row is not None and row['rev']==q.get('rev'),'草稿已过期，请重新生成')
            self.project(mid,row['rev'])
            return row['draft']
        raise ValueError('未知 AI 操作')
