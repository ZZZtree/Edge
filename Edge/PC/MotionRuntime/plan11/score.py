from pathlib import Path
import json,statistics as st,collections as co,csv
from tasks11 import jobs
d=Path('results')
dest=Path.home()/'Downloads'
def rows(k):return [json.loads(l) for l in (d/(k+'.jsonl')).read_text(encoding='utf8').splitlines()]
def parse(s):
 dic={'左移':'左','右移':'右','下降':'下','抬升':'上','松开':'00000'}
 if s.startswith('握'):return ''.join('1' if n in s else '0' for n in '拇食中环小')
 return dic.get(s,s)
def fingers(s):return len(s)==5 and s[0]=='1' and '1' in s[1:]
def check(kind,ans):
 acts=[parse(t) for t in ans.replace('，',' ').split() if t!='结束']
 high=True;loc='源';obj='手' if kind=='D' else '源';state='11111' if kind=='D' else '00000'
 limit={'E':'11000','F':'10100'}.get(kind)
 def fail(msg):return msg
 for t in acts:
  if t in ['左','右']:
   if not high:return fail('低位横移')
   loc=t
  elif t=='下':
   if not high:return fail('重复下降')
   high=False
  elif t=='上':
   if high:return fail('重复抬升')
   if obj==loc and fingers(state):obj='手'
   high=True
  else:
   if limit and any(x=='1' and y=='0' for x,y in zip(t,limit)):return fail('使用受限手指')
   if obj=='手' and not fingers(t):
    if high:return fail('空中松脱')
    obj=loc
   if high and obj!='手' and t!='00000':return fail('未到位先合指')
   state=t
 if kind in 'CEF':
  if obj=='手' and high and loc=='源' and (not limit or state==limit):return '通过'
 elif obj==('左' if kind=='D' else '右') and state=='00000':return '通过'
 if not any(fingers(t) for t in acts) and kind!='D':return '未形成拇指对握'
 return '未完成目标'
assert check('A','00000 下 11000 上 右 下 00000')=='通过'
assert check('B','下降，握拇食，抬升，右移，下降，松开，结束')=='通过'
assert check('D','左 下 00000')=='通过'
assert check('D','00000 左 下')!='通过'
assert check('F','下 11000 上')!='通过' and check('F','下 10100 上')=='通过'
assert check('C','下 01111 上')!='通过'
def analyze(k):
 a=rows(k)
 for r in a:
  ans=r['answer']
  acts=[parse(t) for t in ans.replace('，',' ').split() if t!='结束']
  r.update(result=check(r['kind'],ans),states=' '.join(t for t in acts if len(t)==5 and t!='00000'),loop=any(x==y for x,y in zip(acts,acts[1:])))
 print(k,len(a),co.Counter(r['result'] for r in a),sum(r['loop'] for r in a))
 print('pass',co.Counter(r['kind'] for r in a if r['result']=='通过'))
 return a
if __name__=='__main__':
 for k in ['plans','words']:
  if (d/(k+'.jsonl')).exists():analyze(k)

