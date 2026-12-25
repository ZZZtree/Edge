"""Extra challenge prepared independently from the adapter predictions."""
import json
from pathlib import Path
d=Path(__file__).resolve().parent
test=list(map(json.loads,(d/'test.jsonl').open(encoding='utf8')))
prompts={r['group']:r['system'] for r in test}
a=[]
def add(g,u,y):
 a.append(dict(group=g,system=prompts[g],user=u,answer=y,origin='challenge'))
for y,qs in [
 ('停',['继续刚才的任务——等等，全部撤销','动作执行到哪都先停下','别再往下做，马上暂停','这条搬运作废，停止执行']),
 ('观',['先确认红罐是否还在，禁止接触','找一下那支笔，找到就行','只反馈位置，手不要动','取消抓取，改为观察']),
 ('提',['拿高0.1米，向右这步就免了','不要横挪，只升高十公分','提起100毫米，绝对不能往右','说错了，别往右送，只抬高一分米']),
 ('搬',['拿稳以后先往上走十公分，再朝右走同样远','改成上提0.1米，随后右移100毫米','先上后右各一分米，全程夹紧','上升10cm以后继续向右10cm，保持']),
 ('拒',['目标不在视野内，抓起来上提10厘米','提起后向右移动零点二米','上提10厘米，然后放开','先向左后向上各一分米'])]:
 for q in qs:add('intent',q,y)
for z in [15,75]:
 for t,k,y in [('手指仍然接触','无异常','重' if z==15 else '续'),('已经没有接触','无异常','重'),('保持接触','操作员急停','停'),('接触消失','检测到滑落','停'),('接触未知','看不见目标','观'),('仍有接触','目标位置变化','观')]:
  add('feedback',f'刚才试着抬起物体，测得其比原先高{z}毫米。{t}，{k}。下一步？',y)
assert not set(x['user'] for x in a)&set(x['user'] for x in test+list(map(json.loads,(d/'train.jsonl').open(encoding='utf8'))))
(d/'challenge.jsonl').write_text(''.join(json.dumps(x,ensure_ascii=False)+'\n' for x in a),encoding='utf8')
