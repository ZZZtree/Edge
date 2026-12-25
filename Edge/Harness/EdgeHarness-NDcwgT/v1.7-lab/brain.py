from pathlib import Path
import os,sys,json,secrets,time,threading,socket,urllib.request,subprocess,ctypes as ct
from world import ITEMS,ZONES
BASE=Path(__file__).resolve().parent
SHARED=BASE.parent/'v1.1'
from scenes import catalog
COMMON=['pick','point','on','left_of','right_of','front_of','behind','home','clarify']
SINGLE=COMMON+['clean','stationery','bottles','misc','open','shut','sort']
DUAL=['carry','clarify']
ADJUST=['side_pick','turn_cw','turn_ccw','tighten','soften']
FREE=COMMON+ADJUST+['place','spread','close_hand']
BASE_PROMPT="""你是机器人任务规划器。只输出给定格式的动作列表，每项包含op和target。只执行明确要求，目标不明确用clarify。没有参数的动作target填none。"""
SPATIAL="""提起用pick(物品ID)，悬停用point(物品ID)。把A放在B上、叠到B上都用pick(A)再on(B)，B是支撑物。以物品B为参照的左右前后用left_of、right_of、front_of、behind(B)。若已抓住则省略pick。回位home。"""
FREE_RULES=SPATIAL+"""若用户要求侧面、侧边夹取或夹起底层，则用side_pick(底层物品ID)，自动保持上方物品，无需先移走。先叠后侧抓时依次用pick(A), on(B), side_pick(B)。例如物品连续操作时只在第一步抓取一次。示例：把绿块叠到红块上，从侧面夹住红块，一起搬到右托盘 → {"actions":[{"op":"pick","target":"green"},{"op":"on","target":"red"},{"op":"side_pick","target":"red"},{"op":"place","target":"right"}]}。放到左托盘、右托盘、桌子中间、原位用place，target分别用left、right、center、origin。张手spread，握拳close_hand。手持物体顺时针、逆时针转90度分别用turn_cw、turn_ccw，握紧用tighten，减轻夹持力用soften，target都是手中物品ID。空手先pick。
物品相对位置必须用两个动作。例子：把球放在瓶子右边 → {"actions":[{"op":"pick","target":"yellow"},{"op":"right_of","target":"purple"}]}。把瓶子放在罐子左边 → {"actions":[{"op":"pick","target":"purple"},{"op":"left_of","target":"blue"}]}。"""
TIDY_RULES="""分类任务优先使用以下批量动作，禁止逐个列举物品。整张桌子用clean，所有文具用stationery，全部瓶罐用bottles，其余杂物用misc。
抽屉打开open、关闭shut。单件收纳用sort(物品ID)，包括抓起和放入，禁止额外pick。抽屉文具为red green ink tape，蓝盘瓶罐为can purple glass，绿盘杂物为pack black pink wood。如果指定的收纳区与该物品类别不符用clarify。
示例：把墨水瓶收进抽屉然后合上 → {"actions":[{"op":"sort","target":"ink"},{"op":"shut","target":"none"}]}。全部收纳 → {"actions":[{"op":"clean","target":"none"}]}。文具全收好 → {"actions":[{"op":"stationery","target":"none"}]}。仅对空间摆放或单独抓取使用以下动作。"""+SPATIAL
DUAL_RULES="""每次执行carry将长件从所在区运至另一区。目标为蓝色区域时target用blue，绿色区域用green。只要指定了一个目的地（包括送回某处）就只生成一次carry。如果明确要求往返，即来回一趟，要生成两次carry，先去另一区再回起点。两个手一起搬仍是一次carry。"""
LID_RULES="""你操作一只机械手和一只有升降夹具的瓶子。橙色盖子ID为lid，未抓住时可直接执行unscrew，控制器自动夹紧。盖子可以握在手里，托盘不是必选项。只按用户请求输出指定动作。
夹紧、夹稳、抓住但不转动 → {"actions":[{"op":"grip","target":"lid"}]}
拧开、取下盖子、打开瓶子、旋开 → {"actions":[{"op":"unscrew","target":"lid"}]}
打开并收在左托盘 → {"actions":[{"op":"unscrew","target":"lid"},{"op":"place","target":"left"}]}
把手中盖子放入右托盘 → {"actions":[{"op":"place","target":"right"}]}
把盖子垫在瓶底、瓶盖放到瓶子下面、抬起瓶身再放在盖子上，都选一个动作 → {"actions":[{"op":"under","target":"bottle"}]}，自动完成开盖、抬瓶、垫盖、放瓶。请求拧紧、缺少物体、无关指令用clarify。"""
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
  dual=scene.startswith('双手');free=scene.startswith('自由')
  actions=DUAL if dual else FREE if free else SINGLE
  targets=['none']+(['blue','green'] if dual else list(ITEMS)+['left','right','center','origin'] if free else list(catalog))
  cap=scene.startswith('力控旋盖')
  if cap:actions=['grip','unscrew','under','place','clarify'];targets=['lid','left','right','bottle']
  step={'type':'object','properties':{'op':{'type':'string','enum':actions},'target':{'type':'string','enum':targets}},'required':['op','target'],'additionalProperties':False}
  schema={'type':'object','properties':{'actions':{'type':'array','minItems':1,'maxItems':2 if dual else 12,'items':step}},'required':['actions'],'additionalProperties':False}
  msg=scene+'\n用户指令：'+text
  out=self.request('/v1/chat/completions',{'messages':[{'role':'system','content':BASE_PROMPT+(LID_RULES if cap else DUAL_RULES if dual else FREE_RULES if free else TIDY_RULES)},{'role':'user','content':msg}],'temperature':0,'max_tokens':360,'response_format':{'type':'json_schema','json_schema':{'name':'arm','strict':True,'schema':schema}}})
  self.last={'usage':out.get('usage',{}),'timings':{k:v for k,v in out.get('timings',{}).items() if k in ['prompt_n','prompt_ms','predicted_n','predicted_ms','cache_n','predicted_per_second']}}
  raw=out['choices'][0]['message']['content']
  self.last['raw']=raw
  commands=json.loads(raw)['actions']
  if not isinstance(commands,list) or not 1<=len(commands)<=12:raise ValueError('无有效计划')
  result=[]
  for c in commands:
   op=c['op'];k=c['target']
   if op not in actions or k not in targets or op=='clarify':raise ValueError('请明确本场景中的物品和动作')
   if cap or op in ADJUST:
    result.append((op,k));continue
   if dual:
    if k not in ('blue','green'):raise ValueError('请指定目标区域')
    result.append('out' if k=='green' else 'back');continue
   if op in ('pick','point','place','on','left_of','right_of','front_of','behind','spread','close_hand'):result.append((op,k))
   elif op=='sort':
    if k not in catalog:raise ValueError('请选择一件待整理物品')
    result.append(k)
   else:result.append(op)
  return result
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

