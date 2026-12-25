from pathlib import Path
import time,base64,fcntl,json,urllib.request,sys
root=Path('/dev/shm/ehmini')
def ask(images,goal,extra):
 msg=goal+'。图像来自同一机器人左右两台相机。判定指定的最上层抽屉当前状态及下一动作。完全打开才算开到位，完全推回才算关闭，未到位继续操作，已到位则结束。'+extra
 parts=[dict(type="image_url",image_url=dict(url='data:image/jpeg;base64,'+base64.b64encode(im.read_bytes()).decode())) for im in images]+[dict(type='text',text=msg)]
 parts=parts[-1:]+parts[:-1];parts[0]['text']+=' 请先简短说明依据，再以 当前状态|下一动作 结尾。'
 data=dict(messages=[dict(role='user',content=parts)],temperature=0,max_tokens=100,chat_template_kwargs=dict(enable_thinking=False))
 with (root/'studio31.infer.lock').open('a') as lock:
  fcntl.flock(lock,fcntl.LOCK_EX)
  req=urllib.request.Request('http://127.0.0.1:18754/v1/chat/completions',json.dumps(data).encode(),{'Content-Type':'application/json','Authorization':'Bearer '+(root/'key').read_text().strip()})
  t=time.monotonic()
  with urllib.request.urlopen(req,timeout=90) as f:r=json.load(f)
  return dict(raw=r['choices'][0]['message']['content'],ms=round(1000*(time.monotonic()-t)),timings=r['timings'])
for p in sorted(Path('.').glob('*Drawer*.meta')):
 meta=json.loads(p.read_text())
 images=sorted(Path('.').glob(p.stem+'robot*.jpg'))
 assert len(images)==2
 x=meta['opening']
 state='关闭' if x<=.05 else '打开' if x>=.95 else '部分打开'
 for extra in ['',f'目标抽屉行程传感器读数为{x*100:.2f}%，0%全关，100%全开。']:
  for op in ['拉开','推回']:
   goal=op+('左' if 'left' in meta['lang'] else '右')+'侧最上层抽屉'
   ref='结束' if (x>=.95 if op=='拉开' else x<=.05) else op
   row=ask(images,goal,extra)
   row.update(goal=goal,sensor=extra,ref=state+'|'+ref,scene=p.stem)
   print(p.stem,goal,bool(extra),row['ref'],row['raw'],row['ms'])
   with open('free.jsonl','a') as f:print(json.dumps(row,ensure_ascii=False),file=f)
