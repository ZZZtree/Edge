import json,os
from pathlib import Path
from contracts import describe
C=Path(os.environ['C'])
def get(f):return [json.loads(l) for l in (C/f).read_text().splitlines()]
data=get('diagnosis.jsonl')
compact=get('compact.jsonl')
assert len(data)==24 and len(compact)==12
for ctx in (False,True):
 a=[r for r in data if r['context']==ctx]
 print(ctx,sum(r['ok'] for r in a))
 if ctx:assert [describe(json.loads(r['input'])) for r in a]==[r['input'] for r in compact]
print(sum(x['response']==dict(miss='A',drop='B',placed='C')[x['truth']] for x in compact))
