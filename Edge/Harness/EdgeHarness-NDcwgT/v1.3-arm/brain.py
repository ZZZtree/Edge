from pathlib import Path
import os,sys,json,secrets,time,threading,socket,urllib.request,subprocess,ctypes as ct
from world import ITEMS,ZONES
BASE=Path(__file__).resolve().parent
SHARED=BASE.parent/'v1.1'
ACTIONS=['home','open','close','clarify']+['pick_'+k for k in ITEMS]+['place_'+k for k in ZONES]+['point_'+k for k in ITEMS]
INSTRUCTION="""你是桌面机械臂的动作规划器，必须按用户的中文指令和当前状态输出 JSON，只有 actions 一个数组，不要解释。
物品 ID: red 红色方块(红块)，blue 蓝色罐子(蓝罐/蓝杯)，yellow 黄色小球，green 绿色长方体(绿块)，purple 紫色瓶子。
动作 pick_物品ID 表示抓住并提起保持；point_物品ID 表示移动到物品上方；place_left 放下到左边的蓝色托盘，place_right 放下到右边的绿色托盘，place_center 放到桌子中间，place_origin 放回物品初始位置。home 空手回到待机位，open 张开手，close 握拳。
严格执行用户指定的步骤，不附加动作。手空时要先抓再放。手中已有物体时，“它”指代手中物体，不要重复抓。只有提起、抓住要求就停在抓住状态。说“放下”没给位置默认放回原位。多个物品依次抓放。左侧/左边/左边的盘子都用left，右同理。语音可能有谐音。目标颜色或名称必须符合场景；指令不明、超出能力、物品不存在时仅返回 clarify。
举例：把绿块放右边 -> {"actions":["pick_green","place_right"]}。拿起紫瓶 -> {"actions":["pick_purple"]}。手中是蓝罐，把它放回去 -> {"actions":["place_origin"]}。"""
class Brain:
 def __init__(self):
  self.proc=None;self.ready=False
  self.stopped=threading.Event()
  with socket.socket() as s:
   s.bind(('127.0.0.1',0));self.port=s.getsockname()[1]
  self.api='http://127.0.0.1:'+str(self.port)
  self.secret=secrets.token_hex(24)
  self.http=urllib.request.build_opener(urllib.request.ProxyHandler({}))
 def request(self,path,data=None,timeout=50):
  r=urllib.request.Request(self.api+path,data=json.dumps(data).encode() if data else None,headers={'Content-Type':'application/json','Authorization':'Bearer '+self.secret})
  with self.http.open(r,timeout=timeout) as f:return json.load(f)
 def start(self):
  h=Path.home();exe=h/'llama.cpp/build/bin/llama-server'
  model=h/'models/qwen3.5-9b-q4_k_m.gguf'
  args=[str(exe),'-m',str(model),'--host','127.0.0.1','--port',str(self.port),'-ngl','99','-np','1','-c','2048','-b','256','-ub','128','--no-webui','--reasoning','off','--cache-ram','0','--log-disable','--api-key',self.secret]
  if self.stopped.is_set():return
  self.proc=subprocess.Popen(args,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
  for _ in range(480):
   if self.stopped.wait(.25):self.stop();return
   if self.proc.poll()!=None:raise RuntimeError('模型进程退出，请检查模型和内存')
   try:
    self.request('/health',timeout=.6)
    self.ready=True;return
   except Exception:pass
  self.stop();raise RuntimeError('模型启动超时，请重新打开')
 def plan(self,text,held=None,scene=''):
  if not self.ready:raise RuntimeError('模型尚未就绪')
  schema={'type':'object','properties':{'actions':{'type':'array','minItems':1,'maxItems':10,'items':{'type':'string','enum':ACTIONS}}},'required':['actions'],'additionalProperties':False}
  msg='当前手中物品：'+(ITEMS[held][0] if held else '空手')+'。'+scene+'\n用户指令：'+text
  out=self.request('/v1/chat/completions',{'messages':[{'role':'system','content':INSTRUCTION},{'role':'user','content':msg}],'temperature':0,'max_tokens':160,'response_format':{'type':'json_schema','json_schema':{'name':'arm','strict':True,'schema':schema}}})
  self.last={'usage':out.get('usage',{}),'timings':{k:v for k,v in out.get('timings',{}).items() if k in ['prompt_n','prompt_ms','predicted_n','predicted_ms','cache_n','predicted_per_second']}}
  raw=out['choices'][0]['message']['content']
  commands=json.loads(raw)['actions']
  if not isinstance(commands,list) or not 1<=len(commands)<=10 or any(x not in ACTIONS for x in commands):raise ValueError('动作格式错误')
  if 'clarify' in commands:raise ValueError('请指定桌上的物品和动作，例如“拿起黄色小球”')
  return commands
 def stop(self):
  self.stopped.set();self.ready=False
  if self.proc and self.proc.poll() is None:
   self.proc.terminate()
   try:self.proc.wait(timeout=4)
   except subprocess.TimeoutExpired:self.proc.kill();self.proc.wait()

class Voice:
 def __init__(self):
  self.lib=l=ct.CDLL(str(SHARED/'vosk/libvosk.so'))
  for name,res,args in [('model_new','p','s'),('model_free','v','p'),('recognizer_new','p','pf'),('recognizer_free','v','p'),('recognizer_accept_waveform','i','psi'),('recognizer_final_result','s','p'),('set_log_level','v','i')]:
   fn=getattr(l,'vosk_'+name)
   ty={'s':ct.c_char_p,'i':ct.c_int,'p':ct.c_void_p,'f':ct.c_float,'v':None}
   fn.argtypes=[ty[k] for k in args];fn.restype=ty[res]
  l.vosk_set_log_level(-1)
  self.model=l.vosk_model_new(os.fsencode(SHARED/'vosk-model-small-cn-0.22'))
  if not self.model:raise RuntimeError('未找到中文语音识别模型')
 def recognize(self,pcm):
  l=self.lib;rec=l.vosk_recognizer_new(self.model,16000.)
  if not rec:raise RuntimeError('识别器创建失败')
  try:
   l.vosk_recognizer_accept_waveform(rec,pcm,len(pcm))
   return json.loads(l.vosk_recognizer_final_result(rec))['text'].replace(' ','')
  finally:l.vosk_recognizer_free(rec)
 def __del__(self):
  if getattr(self,'model',None):self.lib.vosk_model_free(self.model)

if __name__=='__main__':
 b=Brain()
 try:
  b.start()
  for line,held in [('把红色方块放到左边',None),('拿起蓝色罐子',None),('把它放到右边','blue'),('把小球放中间，再把紫色瓶子放进右托盘',None),('拿起一支铅笔',None)]:
   t=time.monotonic()
   try:print(line,b.plan(line,held),round(time.monotonic()-t,2),flush=True)
   except Exception as e:print('RESULT',line,str(e),flush=True)
 finally:b.stop()
