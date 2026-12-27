"""Deterministic ordering and fingerprints for local generation steps."""
import hashlib
import json
import re
from dataclasses import dataclass
from graphlib import TopologicalSorter, CycleError


class PlanError(ValueError):
    pass


@dataclass(frozen=True)
class Step:
    id: str
    deps: tuple[str, ...]
    summary: str


def parse_tickets(specs):
    if not isinstance(specs,list) or not specs:
        raise PlanError('工单不能为空')
    steps = {}
    for i, raw in enumerate(specs):
        if (not isinstance(raw,dict) or set(raw) != {'id','route','summary','deps'}
                or raw['route'] != 'script'):
            raise PlanError(f'第 {i+1} 张工单格式无效')
        key, deps, summary = raw['id'], raw['deps'], raw['summary']
        if not isinstance(key,str) or not re.fullmatch(r'[a-z][a-z0-9_.]{0,63}',key) or key in steps:
            raise PlanError(f'工单编号无效或重复 {key}')
        if (not isinstance(deps,list) or not all(isinstance(x,str) for x in deps)
                or len(set(deps)) != len(deps)):
            raise PlanError(f'{key} 依赖格式无效或重复')
        if not isinstance(summary,str) or not summary.strip():
            raise PlanError(f'{key} 摘要为空')
        steps[key] = Step(key,tuple(sorted(deps)),summary)
    unknown = {d for step in steps.values() for d in step.deps} - steps.keys()
    if unknown:
        raise PlanError(f'依赖不存在 {sorted(unknown)}')
    sorter = TopologicalSorter({k:steps[k].deps for k in sorted(steps)})
    try:
        return [steps[k] for k in sorter.static_order()]
    except CycleError as exc:
        raise PlanError('工单存在循环依赖') from exc


def plan_fingerprint(steps):
    rows = sorted((s.id, s.deps, s.summary) for s in steps)
    canonical = json.dumps(['local-v2',rows],separators=(',',':')).encode()
    return hashlib.sha256(canonical).hexdigest()
