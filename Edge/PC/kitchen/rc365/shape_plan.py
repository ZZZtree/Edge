from intent import root,fcntl,json,urllib,time
def plan(goal,parts,slots):
 msg='你控制双手分拣。根据本次工位清单理解指令，自行选择物体、槽位和执行顺序。每步输出物体字母和槽位数字，无重复，逗号分隔。仅列出用户要求移动的物体。无法完成输出STOP。'
 text='物体'+str(dict(zip('ABCD',parts)))+' 槽位'+str(dict(zip('1234',slots)))+' 指令：'+goal
 data=dict(messages=[dict(role='system',content=msg),dict(role='user',content=text)],grammar='root ::= "STOP" | pair ("," pair){0,3}\npair ::= [A-D] [1-4]',temperature=0,max_tokens=40,chat_template_kwargs=dict(enable_thinking=False))
 with (root/'studio31.infer.lock').open('a') as lock:
  fcntl.flock(lock,fcntl.LOCK_EX)
  req=urllib.request.Request('http://127.0.0.1:18754/v1/chat/completions',json.dumps(data).encode(),{'Content-Type':'application/json','Authorization':'Bearer '+(root/'key').read_text().strip()})
  t=time.monotonic()
  with urllib.request.urlopen(req,timeout=45) as f:r=json.load(f)
  return r['choices'][0]['message']['content'].strip(),round(1000*(time.monotonic()-t))
if __name__=='__main__':
 from shape_rig import layout
 for seed in range(8,12):
  a,b=layout(seed)
  for goal in ['把全部物品放入形状对应的槽位','先放三角形，再放圆形，只移动这两件，分别放入同形槽']:
   raw,ms=plan(goal,a,b)
   ids=range(4) if goal.startswith('把') else [a.index(s) for s in ('三角形','圆形')]
   ref=['ABCD'[i]+str(b.index(a[i])+1) for i in ids]
   print(seed,ref,raw,ms,sorted(raw.split(','))==sorted(ref) if len(ref)==4 else raw.split(',')==ref)

