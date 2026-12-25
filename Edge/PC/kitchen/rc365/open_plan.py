from intent import root,fcntl,json,urllib,time
def plan(goal,parts,slots,state=None):
 msg='你是机器人规划器。输出最短的搬运步骤，每步格式为 被移动物体名称→目标位置，多个步骤用逗号分隔。物体顶面和槽是不同位置。只移动用户指定的物体，不移动支撑物。无法执行输出STOP。'
 targets=[s+'顶面' for s in parts]+[s+'槽' for s in slots]+[s+'原位' for s in parts]
 text='物体：'+str(parts)+' 可用目标：'+str(targets)+'。用户指令：'+goal
 choices=lambda items:' | '.join(json.dumps(x,ensure_ascii=False) for x in items)
 if state:text+=" 当前状态："+str(state)
 data=dict(messages=[dict(role='system',content=msg),dict(role='user',content=text)],grammar='root ::= "STOP" | pair ("," pair){0,7}\npair ::= ('+choices(parts)+') "→" ('+choices(targets)+')',temperature=0,max_tokens=120,chat_template_kwargs=dict(enable_thinking=False))
 with (root/'studio31.infer.lock').open('a') as lock:
  fcntl.flock(lock,fcntl.LOCK_EX)
  req=urllib.request.Request('http://127.0.0.1:18754/v1/chat/completions',json.dumps(data).encode(),{'Content-Type':'application/json','Authorization':'Bearer '+(root/'key').read_text().strip()})
  t=time.monotonic()
  with urllib.request.urlopen(req,timeout=45) as f:r=json.load(f)
  raw=r['choices'][0]['message']['content'].strip()
  print('Qwen',raw,flush=True)
  if raw!='STOP':
   raw=','.join('ABCD'[parts.index(x)]+'ABCD12345678'[targets.index(y)] for x,y in (s.split('→') for s in raw.split(',')))
  return raw,round(1000*(time.monotonic()-t))

