import json,statistics
from collections import Counter
from brain_stack import decode,match
x=list(map(json.loads,open('results/brain3/language.jsonl')))
y=list(map(json.loads,open('robot_bus/orin/native.jsonl')))
assert len(x)==len(y)==31
for a,b in zip(x,y):
 assert a['text']==b['user']
 b['ok']=match(decode(b['raw']),a['goal'])
print(Counter((a['goal'],b['ok']) for a,b in zip(x,y)))
print(sum(b['ok'] for b in y),statistics.median(b['ms'] for b in y),statistics.median(b['ttft'] for b in y))
print([(b['case'],decode(b['raw'])) for b in y if b['ok'] and 'X' in decode(b['raw'])])
