"""Optional local Foreman 0.3.x client. CLI arguments never go through a shell."""
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import time
from .schema import require

AGENTS={
    'kiro':('Kiro · Claude Opus 5.5','claude-opus-5.5'),
    'opencode':('OpenCode · DeepSeek Flash','deepseek/deepseek-flash'),
    'antigravity':('Google Antigravity · 反重力',None),
    'codex':('Codex CLI · GPT-6 Astra','gpt-6-astra'),
    'doubao_work':('豆包工作 · DeepSeek V4.1 Flash',None),
    'doubao_kimi':('豆包工作 · Kimi K3.2 Flash',None),
    'dsh_codearts':('华为码道 · DeepSeek V4.1 Flash',None)
}
RESULT_MODELS={'kiro':'claude-opus-5.5','doubao_kimi':'person-kimi-k3-2-flash'}
ID=re.compile(r'job-[a-z0-9]{4,32}-[0-9a-f]{6}')
NOTICE='已检测程序，登录与额度以实际回复为准。Foreman 在本机明文留存任务，所选服务可能使用云端额度。'
KIMI_TIP='请确认已升级到支持豆包工作 Kimi K3.2 Flash 的 Foreman，Agent2API 3065 正在运行，豆包工作账号授权有效且 Kimi K3.2 Flash 模型通道没有返回错误'


class Foreman:
    def __init__(self,home=None):
        self.home=Path(home or os.environ.get('MC_FOREMAN_HOME') or
                       Path.home()/'Documents'/'新建文件夹'/'codex-foreman').expanduser()
        self.cache=None

    def command(self,file,*args):
        exe=shutil.which('node')
        require(exe,'未检测到 Node.js，安装后请重启工作台')
        require(self.home.is_absolute() and (self.home/file).is_file(),
                '找不到 Foreman，请设置 MC_FOREMAN_HOME 为含 foreman.mjs 和 submit.mjs 的绝对目录')
        try:
            proc=subprocess.run([exe,str(self.home/file),*args],cwd=self.home,stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,timeout=50,
                creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
            obj=json.loads(proc.stdout.decode('utf-8-sig'))
            require(isinstance(obj,dict),'Foreman 返回格式错误')
            return obj
        except (OSError,subprocess.TimeoutExpired,ValueError) as e:
            raise ValueError('Foreman 本机调用未取得有效回复，请检查服务和任务记录后再决定是否重试') from e

    def info(self):
        if self.cache and time.monotonic()-self.cache[0]<60:return self.cache[1]
        try:
            found={a['agent'] for a in self.command('foreman.mjs','scan')['agents'] if a.get('available')}
            agents=[dict(id=k,label=v[0]) for k,v in AGENTS.items() if k in found]
            result=dict(agents=agents,message=NOTICE if agents else 'Foreman 没有发现受支持的入口')
        except (ValueError,KeyError,TypeError) as e:
            return dict(agents=[],message=str(e))
        self.cache=(time.monotonic(),result)
        return result

    def call(self,agent,file,*args):
        try:return self.command(file,*args)
        except ValueError as e:
            if agent=='doubao_kimi':raise ValueError('豆包工作 Kimi K3.2 Flash 调用失败，'+KIMI_TIP) from e
            raise

    def submit(self,agent,prompt):
        require(agent in AGENTS,'所选入口不可用')
        if agent not in [a['id'] for a in self.info()['agents']]:
            raise ValueError(('当前 Foreman 未提供豆包工作 Kimi K3.2 Flash，旧版 Foreman 可能不支持该入口，'+KIMI_TIP)
                             if agent=='doubao_kimi' else '所选入口不可用')
        require(0<len(prompt.encode('utf-16-le'))<=24000 and '\0' not in prompt,'发送内容过长或包含无效字符')
        model=AGENTS[agent][1]
        # Leave the empty working directory available while the background worker runs.
        cwd=Path(tempfile.mkdtemp(prefix='mc-factory-ai-')).resolve()
        result=self.call(agent,'submit.mjs',agent,prompt,str(cwd),*([model] if model else []))
        job=result.get('job_id','')
        if not (isinstance(job,str) and ID.fullmatch(job)):
            raise ValueError(('未取得任务编号，旧版 Foreman 可能不支持豆包工作 Kimi K3.2 Flash，'+KIMI_TIP)
                             if agent=='doubao_kimi' else '未取得任务编号，请先查看本机 Foreman 记录')
        return job,cwd

    def collect(self,agent,job,cwd):
        require(agent in AGENTS and ID.fullmatch(job),'无效工单')
        result=self.call(agent,'foreman.mjs','collect',job)
        require(result.get('jobId')==job and result.get('agent')==agent and Path(result.get('cwd',''))==cwd,
                '工单来源与本次请求不一致')
        status=result.get('status')
        if status=='running':return None
        if cwd.parent == Path(tempfile.gettempdir()).resolve() and cwd.name.startswith("mc-factory-ai-"):
            try:cwd.rmdir()
            except OSError:pass
        if status!='done':
            tip={'doubao_work':'检查 Agent2API 3065 和账号','doubao_kimi':'检查 Agent2API 3065 是否运行、豆包工作账号授权是否过期，以及 Kimi K3.2 Flash 模型是否返回错误',
                 'dsh_codearts':'检查码道本地中继与登录',
                 'kiro':'检查 Kiro Crew 桌面端和登录','codex':'检查 Codex 账号和可用模型'}.get(agent,'请检查登录、网络和额度')
            raise ValueError('任务未成功，'+tip+'。可按编号查看本机记录。')
        if agent in RESULT_MODELS:
            require(result.get('model')==RESULT_MODELS[agent],
                    'Kiro 回复的模型与所选模型不一致' if agent=='kiro'
                    else '豆包工作 Kimi K3.2 Flash 返回的模型不符合要求，必须为 person-kimi-k3-2-flash；请检查 Agent2API 3065 配置与账号授权')
        text=result.get('output')
        require(isinstance(text,str) and text.strip(),'模型没有返回正文')
        return text.strip()
