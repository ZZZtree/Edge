from pathlib import Path
import json,urllib.request,subprocess,time,socket
from tasks11 import objects
h=Path.home();d=Path(__file__).parent/'results'
with socket.socket() as sk:
 sk.bind(('127.0.0.1',0));port=sk.getsockname()[1]
url=f'http://127.0.0.1:{port}'
def request(path,args=None):
 req=urllib.request.Request(url+path,headers={'Content-Type':'application/json'},data=json.dumps(args).encode() if args else None)
 with urllib.request.urlopen(req,timeout=50) as resp:return json.load(resp)
proc=subprocess.Popen([str(h/'llama.cpp/build/bin/llama-server'),'-m',str(h/'models/qwen3.5-9b-q4_k_m.gguf'),'-ngl','99','-c','2048','-np','1','-t','4','--host','127.0.0.1','--port',str(port),'--reasoning-budget','0','--no-warmup'])
try:
 for _ in range(90):
  if proc.poll()!=None:raise RuntimeError('server failed')
  try:
   if request('/health')['status']=='ok':break
  except Exception:time.sleep(1)
 sysmsg='你为右手机械臂安排动作。手指各自只有伸开和弯曲。悬空才可横移，位置由视觉闭环对准。请输出按时间排序的动作，说明哪些手指闭合，不写分析。用中文一行回答，限60字。'
 with (d/'natural.jsonl').open('w') as f:
  for i in [0,4,5,8,9,12,2,6]:
   name,shape,w,l=objects[i]
   u=f'{name}（{shape}，宽{w}毫米，长{l}毫米）在桌上，右手张开悬在正上方。把它搬到右侧托盘里并松开。该怎么做？'
   res=request('/v1/chat/completions',dict(model='local',messages=[dict(role='system',content=sysmsg),dict(role='user',content=u)],max_tokens=112,temperature=0,chat_template_kwargs=dict(enable_thinking=False)))
   c=res['choices'][0]
   rec=dict(i=i,item=name,user=u,answer=c['message']['content'],finish=c['finish_reason'])
   print(json.dumps(rec,ensure_ascii=False),file=f,flush=True);print(rec,flush=True)
finally:
 proc.terminate()
 try:proc.wait(timeout=10)
 except subprocess.TimeoutExpired:proc.kill();proc.wait()
