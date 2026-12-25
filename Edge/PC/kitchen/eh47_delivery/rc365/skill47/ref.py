import sys,subprocess,time,json,urllib.request,socket
from pathlib import Path
d=Path('runs/20261220-skill47')
def read(name):
 return [json.loads(r) for r in (d/(name+'.jsonl')).read_text().splitlines()]
home=Path.home()
tag=Path(__file__).stem
model='qwen3.5-2b-q8_0.gguf' if tag.endswith('2b') else 'qwen3.5-9b-q4_k_m.gguf'
with socket.socket() as sock:
 sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
url='http://127.0.0.1:'+str(port)
def send(endpoint,data=None):
 req=urllib.request.Request(url+endpoint,None if data is None else json.dumps(data).encode(),{'Content-Type':'application/json'})
 return json.load(urllib.request.urlopen(req,timeout=60))
proc=subprocess.Popen([str(home/'llama.cpp/build/bin/llama-server'),'-m',str(home/'models'/model),'-c','2048','-np','1','-t','4','-ngl','99','--host','127.0.0.1','--port',str(port)],stderr=subprocess.STDOUT)
try:
 for _ in range(120):
  if proc.poll()!=None:raise RuntimeError('server exited')
  try:
   if send('/health')['status']=='ok':break
  except Exception:time.sleep(.5)
 with (d/(tag+'.jsonl')).open('w') as f:
  for r in read('named')+[a for a in read('second') if a['level'] in [1,2]]:
   msg,user=r['system'],r['user']
   for kind in (['plain','grammar'] if r['level']==9 and r['case']<2 else ['grammar']):
    prompt=f'<|im_start|>system\n{msg}<|im_end|>\n<|im_start|>user\n{user}<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n'
    data=dict(prompt=prompt,temperature=0,n_predict=40,cache_prompt=False)
    if kind=='grammar':data['grammar']=r['grammar']
    t=time.monotonic()
    res=send('/completion',data)
    a=dict(level=r['level'],case=r['case'],kind=kind,raw=res['content'],expected=r['expected'],ms=round(1000*(time.monotonic()-t),2),timings=res['timings'])
    print(json.dumps(a,ensure_ascii=False),file=f,flush=True)
    print('RESULT',r['level'],r['case'],kind,repr(a['raw']),flush=True)
finally:
 proc.terminate();proc.wait(timeout=20)
