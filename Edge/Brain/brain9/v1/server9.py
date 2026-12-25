import json,time,subprocess,sys,os,urllib.request as http,socket
from pathlib import Path
work=Path(__file__).resolve().parent
def call(path,data=None):
 q=http.Request(url+path,data=json.dumps(data).encode() if data else None,headers={'Content-Type':'application/json'})
 with http.urlopen(q,timeout=90) as r:return json.load(r)
def ask(req):
 p='<|im_start|>system\n'+req['system']+'<|im_end|>\n<|im_start|>user\n'+req['user']+'<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n'
 t=time.perf_counter()
 z=call('/completion',dict(prompt=p,n_predict=9,temperature=0,cache_prompt=False,stream=False,grammar='root ::= [近降握捏升右持停观缺]{1,8}'))
 return dict(**req,pred=z['content'].strip(),ms=1000*(time.perf_counter()-t),timings=z.get('timings'))
def serve(name,run):
 global url
 with socket.socket() as s:
  s.bind(('127.0.0.1',0));port=str(s.getsockname()[1])
 url='http://127.0.0.1:'+port
 cmd=[str(Path.home()/'llama.cpp/build/bin/llama-server'),'-m',str(Path.home()/'models/qwen3.5-9b-q4_k_m.gguf'),'-ngl','99','-c','1024','-np','1','-t','4','--host','127.0.0.1','--port',port]
 if name=='sft':cmd+=['--lora',str(work/'brain9.gguf')]

 with open(work/('live_'+name+'.log'),'w') as log:
  p=subprocess.Popen(cmd,stdout=log,stderr=log)
  try:
   for _ in range(240):
    if p.poll()!=None:raise RuntimeError('server failed')
    try:
     if call('/health')['status']=='ok':break
    except OSError:time.sleep(.5)
   else:raise TimeoutError()
   run(name,ask)
  finally:
   p.terminate()
   try:p.wait(timeout=10)
   except subprocess.TimeoutExpired:p.kill();p.wait()


