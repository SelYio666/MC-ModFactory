"""One explicitly authorized batch, with no automatic replay after a restart."""
from contextlib import ExitStack
from copy import deepcopy
import threading
import time

from .ai_logs import scrub_log
from .build import VERSION
from .neoforge import pretty, sha
from .production import approval, batch_lock
from .schema import read, require
from .studio import atomic, digest, plain


POLL_SECONDS = 1.5
MAX_WAIT = 1800
STOPPING = '停止新的派单、写入和构建。已发送的工单可能继续计费，已启动的构建将正常结束。'


def summary(mid):
    return dict(mid=mid,id='',state='idle',stage='idle',message='',mode='',online=False,repair=False,
                repaired=False,applied='',run='',note='',rows=[],total=0,done=0)


def clean(message):
    return scrub_log(str(message))[:500] or '操作失败，请核对工单及构建记录'


class Stopped(Exception):
    pass


class Autopilot:
    """Studio.lock protects transitions. Never hold it while waiting on Foreman."""
    def __init__(self, studio):
        self.studio = studio
        self.active = None
        self.closed = False

    def busy(self,mid=None):
        with self.studio.lock:
            return self.active is not None and (mid is None or self.active.mid==mid)

    def shutdown(self):
        with self.studio.lock:
            self.closed=True
            if self.active:
                self.active.stop.set()

    def dispatch(self, q):
        s=self.studio
        with s.lock:
            folder=s.folder(q.get('mid'))
            mid=folder.name
            directory=plain(s.root/'.local'/'production'/mid)
            if q['action']=='auto_status':
                if self.busy(mid):
                    return deepcopy(self.active.info)
                return self.saved(mid,directory)
            if q['action']=='auto_stop':
                require(self.busy(mid) and self.active.info['id']==q.get('id'),'本工作台没有正在执行的该批次')
                self.active.stop.set()
                self.active.update()
                return deepcopy(self.active.info)
            require(q['action']=='auto_start','未知的自动制作操作')
            require(q.get('confirmed') is True,'请明确确认本次自动制作的范围和费用')
            require(q.get('mode') in ('test','generate'),'请选择构建并测试或仅生成源码')
            require(type(q.get('online',False)) is bool and type(q.get('repair',False)) is bool
                    and (not q.get('online') or q['mode']=='test'),'自动制作参数无效')
            require(not self.closed and not self.active and not s.production.lock.locked() and s.job.get('state')!='running'
                    and not s.job.get('ai_pending'),'工作台正忙或正在关闭，请稍后再试')
            plain(s.root/'.local')
            plain(s.root/'.work')
            plain(s.root/'builds'/mid)
            # Keep the process-wide file lease across waves, including the gaps
            # between polling requests. The worker owns it once Thread.start succeeds.
            lease=ExitStack()
            try:
                lease.enter_context(batch_lock(directory))
                batch=s.production.action(folder,dict(q,action='prod_status'),directory)
                require(batch and batch['id']==q.get('id') and not batch.get('stale'),
                        '项目或批次已变化，请刷新')
                require(not batch.get('blocked') and batch['plan']==q.get('plan')
                        and batch.get('proof')==q.get('proof'),'计划或预览已改变，请重新确认')
                require(all(r['state'] in ('running','queued','done') for r in batch['rows']),
                        '请先手动核实失败、待核实或被拒绝的工单')
                task=Run(self,folder,directory,batch,q)
                task.update(stage='plan',message='已确认计划，正在准备自动制作')
                self.active=task
                threading.Thread(target=task.worker,args=(lease,),name='modfactory-production',daemon=False).start()
                return deepcopy(task.info)
            except BaseException:
                self.active=None
                lease.close()
                raise

    @staticmethod
    def saved(mid,directory):
        ledger=plain(directory/'active.json')
        path=plain(directory/'auto.json')
        if not ledger.is_file() or not path.is_file():
            return summary(mid)
        info=read(path)
        if info['id']!=read(ledger)['id'] or info['mid']!=mid:
            return summary(mid)
        if info['state'] in ('running','stopping'):
            try:
                with batch_lock(directory):
                    info.update(state='interrupted',message='上次自动制作已中断。请核对原工单，确认后才能继续。')
            except ValueError:
                info.update(external=True,message='其他工作台正在处理此项目，请返回原窗口控制')
        return info


class Run:
    def __init__(self,owner,folder,directory,batch,q):
        self.owner=owner
        self.studio=owner.studio
        self.folder=folder
        self.mid=folder.name
        self.path=plain(directory/'auto.json')
        self.stop=threading.Event()
        self.last=None
        self.batch=batch
        self.info=dict(summary(self.mid),id=batch['id'],state='running',mode=q['mode'],
                       online=q.get('online',False),repair=q.get('repair',False))

    def update(self,**values):
        # Keep cwd, private prompts, draft bodies and raw logs out of the progress feed.
        with self.studio.lock:
            info=self.info
            rows=[{k:r[k] for k in ('kind','agent','state','job','repaired') if k in r}
                  for r in self.batch['rows']]
            for row,raw in zip(rows,self.batch['rows']):
                if 'error' in raw:
                    row['error']=clean(raw['error'])
            info.update(rows=rows,total=len(rows),done=sum(r['state']=='done' for r in rows),
                        note=self.batch['rows'][-1].get('answer',{}).get('note',''),
                        repaired=any(r.get('repaired') for r in rows),**values)
            if self.stop.is_set() and info['state'] in ('running','stopping'):
                info.update(state='stopping',message=STOPPING)
            if not self.path.is_file() or self.last!=info:
                atomic(self.path,pretty(info))
                self.last=deepcopy(info)

    def checkpoint(self):
        if self.stop.is_set():
            raise Stopped

    def written(self,rev):
        # Called immediately after the backup and project save, even if the
        # local approval receipt or build cannot subsequently be written.
        self.batch=dict(self.batch,applied=rev,wave=[],stale=True)
        self.info['applied']=rev

    def action(self,op,repair=None):
        self.checkpoint()
        b=self.batch
        q=dict(action=op,mid=self.mid,rev=b['rev'],id=b['id'],proof=b['proof'])
        return self.studio.production.action(self.folder,q,self.path.parent,automatic=self,repair=repair)

    def advance(self):
        deadline=time.monotonic()+MAX_WAIT
        while True:
            self.checkpoint()
            b=self.batch
            require(not b.get('blocked'),b.get('blocked','批次无法继续'))
            rows=b['rows']
            require(not any(r['state']=='rejected' for r in rows),'独立评审未通过，请查阅评审意见并归档重新规划')
            failed=[r for r in rows if r['state']=='failed']
            repair=None
            if failed:
                if (len(failed)!=1 or not failed[0].get('invalid') or not self.info['repair']
                        or any(r.get('repaired') for r in rows)):
                    raise ValueError(failed[0].get('error','工单失败，请先手动核实'))
                repair=failed[0]['kind']
            if all(r['state']=='done' for r in rows):
                break
            require(time.monotonic()<deadline,'等待工单超时，请手动刷新原工单，未重新派单')
            active=[r for r in rows if r['state']=='running']
            if active:
                review=active[0]['kind']=='review'
                self.update(stage='review' if review else 'poll',message='等待独立评审' if review else '等待回复与本地校验')
                if self.stop.wait(POLL_SECONDS):
                    raise Stopped
                result=self.action('prod_poll')
            else:
                require(b['wave'],'工单状态待核实，请检查 Foreman 本机记录')
                review=b['wave'][0]['kind']=='review'
                self.update(stage='review' if review else 'send',message='提交独立评审' if review else
                            '正在同一入口修正一次草稿' if repair else '正在派发制作任务')
                result=self.action('prod_send',repair)
            with self.studio.lock:
                self.batch=result
                self.update()

        self.update(stage='apply',message='独立评审通过，正在备份并保存')
        with self.studio.lock:
            data=self.action('prod_apply')
            self.update()
        self.checkpoint()
        mode=self.info['mode']
        s=self.studio
        with s.lock:
            self.checkpoint()
            require(digest(self.folder)==data['rev'] and s.job.get('state')!='running',
                    '保存后项目改变或工作台正忙，请手动重新构建')
            self.update(stage='build',message='正在构建并运行 GameTest' if mode=='test' else '正在生成工程源码')
            s.job=dict(state='running',mode=mode,mid=self.mid)
            s.current=None
        result=s.run(self.mid,mode,self.info['online'],automatic=self)
        if result['state']!='success':
            raise ValueError(result['message'])
        self.checkpoint()

    def check_result(self,directory,report):
        # An older, otherwise valid build cannot satisfy this batch.
        receipt=plain(directory/'PRODUCTION.json')
        record=read(receipt)
        require(directory==self.studio.root/'builds'/self.mid/self.info['run']
                and report.get('factory')==VERSION and report['id']==self.mid and report['mode']==self.info['mode']
                and report.get('production')==sha(receipt.read_bytes())
                and record.get('approved') is True
                and record==approval(self.batch,sha((self.folder/'project.json').read_bytes()))
                and digest(self.folder)==self.info['applied']
                and record['project']==sha((directory/'source'/'factory-project.json').read_bytes()),
                '构建产物与当前项目或评审记录不一致')
        require(report['mode']=='generate' or report.get('game_test')=='passed','缺少通过的 GameTest 记录')

    def worker(self,lease):
        result=dict(state='interrupted',message='制作中断，请先核对原工单')
        try:
            self.advance()
            result=dict(state='success',stage='done',message='生成源码并核验通过' if self.info['mode']=='generate'
                        else '构建、GameTest 和产物核验通过')
        except Stopped:
            result=dict(state='stopped',message='已停止后续操作。已提交的工单可手动刷新，已启动的构建可查构建记录。')
        except Exception as exc:
            result=dict(state='failed',message=clean(exc))
        finally:
            with self.studio.lock:
                try:
                    self.update(**result)
                finally:
                    self.owner.active=None
                    lease.close()
