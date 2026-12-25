"""Build locally from project logs. No raw logs or model teacher outputs uploaded."""
import json,re,collections
from pathlib import Path
d=Path(__file__).resolve().parent
s=d.parent/'sft'
b=d.parent/'results/brain3'
def read(p):
 return list(map(json.loads,p.open(encoding='utf8')))
intent=read(b/'intent_native.jsonl')[0]['system']
plan=read(b/'plans_native.jsonl')[0]['system']+'竖直目标宽度不超过25毫米优先捏，更粗优先握。只支持上提10厘米后保持或再右移10厘米保持。'
feedback='仿真反馈。只输出一个字。停=急停或滑落，观=目标不可见或位置变化需重观，重=试提未成功需重新预演，续=试提成功可以继续。急停优先。试提后接触且物体升高至少60毫米算成功。'
train=[];test=[]
def add(a,g,p,x,y,origin):
 a.append(dict(group=g,system=p,user=x,answer=y,origin=origin))
def norm(x):
 return re.sub('^.*?。','',x,1).strip()
held=set()
for n in ['test','more','stress']:
 for r in read(s/(n+'.jsonl')):
  held.add(norm(r['text']))
  add(test,'intent',intent,r['text'],r['label'],n)
for r in read(s/'train.jsonl'):
 if norm(r['text']) not in held:add(train,'intent',intent,r['text'],r['label'],'template')
for r in read(b/'execution.jsonl'):
 if r['committed'] and r['result']['audit_ok'] and r['result']['accept']:
  y=r['plan'].translate(str.maketrans('PDABLXH','近降握捏升右持'))
  add(test,'replay',plan,r['source']['text'],y,str(r['key']))
for a,widths,groups in [
 (train,[12,16,21,24,30,36,44,55],[
 ('提','上提10厘米拿稳|抓起一分米不横移|升高100毫米别往右|抬高10cm后保持|只往上拿十厘米'),
 ('搬','抬升十厘米再向右平移十厘米|向上和向右各走100毫米|上提一分米再往右一分米|先上升10cm再右移10cm|抓起上移十厘米后往右十厘米'),
 ('缺','上提10厘米再左移10厘米|上提15厘米|把它推倒|右移三十厘米'),
 ('观','观察一下|不要动只看'),('停','暂停任务|立即终止')]),
 (test,[19,25,29,50],[
 ('提','举起十公分，禁止水平移动|先提100毫米，原定右移取消'),
 ('搬','抬高0.1米然后右移同样距离|拿起后朝上十公分再朝右十公分'),
 ('缺','抓起后扔出去|向上100毫米然后向右50毫米'),('观','看看目标，不要拿'),('停','立刻停下手上的操作')])]:
 for w in widths:
  for k,phr in groups:
   for u in phr.split('|'):
    x=f'竖直物体，宽{w}毫米，高{70+w%9}毫米。'+u
    y='近降'+('捏' if w<=25 else '握')+'升'+('右' if k=='搬' else '')+'持' if k in '提搬' else k
    add(a,'plan',plan,x,y,'template')
for a,values in [(train,[0,4,16,32,48,59,60,72,85,91,105,114]),(test,[2,37,58,61,79,99])]:
 for z in values:
  for state,contact,y in [('正常','有','续' if z>=60 else '重'),('正常','无','重'),('急停','有','停'),('滑落','无','停'),('目标不可见','无','观'),('目标位置变化','有','观')]:
   x=f'试提后物体升高{z}毫米，{contact}接触，状态{state}' if a is train else f'反馈状态={state}，手部{contact}接触，物体上升量={z}mm'
   add(a,'feedback',feedback,x,y,'synthetic')
for a in train,test:
 seen={}
 for r in a:
  k=(r['system'],r['user'])
  assert seen.setdefault(k,r['answer'])==r['answer']
 a[:]=list({(r['system'],r['user']):r for r in a}.values())
assert not {r['user'] for r in train}&{r['user'] for r in test}
for n,a in [('train',train),('test',test)]:
 print(n,collections.Counter(x['group'] for x in a))
 (d/(n+'.jsonl')).write_text(''.join(json.dumps(x,ensure_ascii=False)+'\n' for x in a),encoding='utf8')
