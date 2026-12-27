from pathlib import Path
import ctypes as C,json,os,time,threading
BASE=Path(__file__).resolve().parent
OPS={'跟随':'跟随','减速':'慢一点','加速':'快一点','停止':'停止','暂停':'暂停','恢复':'继续','靠近':'靠近一点','远离':'远一点','查询':'状态','等动':'杯子移动后再跟随','协作':'协作演示','拒绝':'未知'}
SYS='你是右臂桌面跟随命令分类器。只选一个意图。跟随=开始持续追踪当前目标；等动=等目标先移动再跟；减速/加速修改速度；靠近/远离修改距离；查询=问状态；协作=右手跟随且左手抬起再回位；暂停=暂时不动，恢复=继续此前的动作，停止=结束整个任务。超范围、抓取、否定或有歧义选拒绝。'
class Native:
    def __init__(self):
        L=self.L=C.CDLL(str(BASE/'libtest.so'))
        self.lock=threading.Lock()
        self.flag=None
        self.cb=C.CFUNCTYPE(C.c_int)
        L.create41.restype=C.c_void_p
        L.cancel41.argtypes=L.destroy41.argtypes=[C.c_void_p]
        L.start_eh(str(Path.home()/'models/qwen3.5-9b-q4_k_m.gguf').encode())
        if L.load_eh(0):raise RuntimeError('Qwen load')
        L.reset_eh(2)
        if L.workers42(4):raise RuntimeError('pool')
        L.select44(1+(16<<8))
        os.environ.setdefault('FOLLOW_WORDS',json.dumps(['小 助手 '+x for x in ['开始 跟随','跟随','慢 一点','快 一点','暂停','停止','继续','靠近 一点','远 一点','你 在 做 什么','状态','协作 演示']]+['暂停','停止','[unk]'],ensure_ascii=False))
        here=os.getcwd()
        try:
            os.chdir(os.environ['H'])
            if L.init_speech(1):raise RuntimeError('Vosk')
        except BaseException:
            L.stop_eh()
            raise
        finally:os.chdir(here)
    def audio(self,b):
        out=C.create_string_buffer(8192)
        if self.L.audio_eh(b,len(b),out):raise RuntimeError('audio_eh')
        return json.loads(out.value).get('text','').replace(' ','')
    def track(self,fn):
        res=[]
        def call():
            try:res.append(fn());return 0
            except Exception:return -1
        if self.L.submit_world(1,self.cb(call)) or not res:return None
        return res[0]
    def cancel(self):
        with self.lock:
            if self.flag:self.L.cancel41(self.flag)
    def ask(self,text,state='RUNNING',request=None):
        L=self.L
        if not 0<len(text)<=96 or '<|' in text:return '未知'
        start=time.monotonic()
        head='<|im_start|>system\n'+SYS+'<|im_end|>\n<|im_start|>'
        tail='user\n当前状态：'+state+'。指令：'+text+'<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n'
        gram='root ::= '+' | '.join('"'+k+'"' for k in OPS)
        if request:
            head='<|im_start|>system\n'+request['system']+'<|im_end|>\n<|im_start|>'
            tail='user\n'+request['text']+'<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n'
            gram=request['grammar']
        out=C.create_string_buffer(4096);tr=(C.c_int64*544)()
        with self.lock:
            if self.flag:raise RuntimeError('single language lane')
            self.flag=C.c_void_p(L.create41())
        try:
            rc=L.ask41(self.flag,tr,head.encode(),tail.encode(),gram.encode(),out,(C.c_double*11)())
            answer=out.value.decode().strip() if rc==0 else ''
            print('intent',answer,rc,round(1000*(time.monotonic()-start)),tr[4],flush=True)
            return answer if request else OPS.get(answer,'未知')
        finally:
            with self.lock:L.destroy41(self.flag);self.flag=None
    def stats(self):
        a=(C.c_double*8)();self.L.stats_eh(a);return list(a)
    def close(self):
        self.L.init_speech(0);self.L.stop_eh()
cases=['请一直追踪桌面上的杯子','动作太快，放缓些','把手挪得离杯子近一些','现在正在做什么呢','先别动','接着刚才的动作','结束这个任务','去开冰箱','等杯子开始移动再跟着它','右手跟随同时左手抬起然后回位']
if __name__=='__main__':
    n=Native()
    try:
        for i,x in enumerate(cases):print(x,n.ask(x,'PAUSED' if i==5 else 'RUNNING'))
        print(n.stats())
    finally:n.close()
