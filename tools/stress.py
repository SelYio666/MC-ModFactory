"""Exercise the V1 large-method regression in an isolated temporary project."""
import argparse
import json
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from core.build import produce, verify
from core.schema import read


def fixture(n):
    return dict(id='batchsample',name='Batch sample',version='1.0.0',
                items=[dict(id=f'item_{i}',name=f'Item {i}') for i in range(n)],
                blocks=[],recipes=[
                    dict(id=f'recipe_{i}',type='shapeless',
                         ingredients=['minecraft:stone' if i == 0 else f'item_{i-1}'],
                         result=f'item_{i}') for i in range(n)])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--count', type=int, default=1000)
    parser.add_argument('--online', action='store_true')
    parser.add_argument('--generate-only',action='store_true')
    a = parser.parse_args()
    if not 1 <= a.count <= 5000:
        parser.error('choose 1..5000')
    scratch = ROOT/'.work'
    scratch.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=scratch,prefix='mass-') as tmp:
        base = Path(tmp)
        if (ROOT/'local.json').is_file():
            (base/'local.json').write_bytes((ROOT/'local.json').read_bytes())
        project = base/'projects'/'batchsample'
        project.mkdir(parents=True)
        (project/'project.json').write_text(json.dumps(fixture(a.count)),encoding='utf8')
        try:
            out = produce(base,'batchsample','generate' if a.generate_only else 'test',a.online)
            report = verify(out)
            print(json.dumps(report,indent=2))
        except Exception:
            for log in base.glob('builds/*/*/gradle.log'):
                print(log.read_text('utf8',errors='replace')[-2800:])
            raise


if __name__ == '__main__':
    main()
