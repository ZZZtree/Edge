from pathlib import Path
import json,urllib.request,time,fcntl
root=Path('/dev/shm/ehmini')
def choose(history,memory):
 system="""你控制仿真双手，目标是夹起纸盒并保持。选择一次抓取的纵向补偿。N=按相机读数，F=向前多伸220毫米，B=向后少伸220毫米。没有经验时用N。同工位成功记录优先。最新的失败比旧经验重要，不能重复失败。失败反馈是纸盒中心相对夹持中心的有符号距离，正表示纸盒在手前面。结合上一次补偿量加上距离来选择新的总补偿。只输出一个动作名称，N对应原位，F对应前伸，B对应后移。"""
 if history: history=[dict(上次=h["skill"],偏差=("纸盒在手前方" if h["delta_mm"]>0 else "纸盒在手后方")+str(abs(h["delta_mm"]))+"毫米") for h in history]
 msg=json.dumps(dict(长期成功记录=memory,本次失败=history),ensure_ascii=False)
 data=dict(messages=[dict(role='system',content=system),dict(role='user',content=msg)],grammar='root ::= "原位" | "前伸" | "后移"',temperature=0,max_tokens=6,chat_template_kwargs=dict(enable_thinking=False))
 req=urllib.request.Request('http://127.0.0.1:18754/v1/chat/completions',json.dumps(data).encode(),{'Content-Type':'application/json','Authorization':'Bearer '+(root/'key').read_text().strip()})
 with (root/'studio31.infer.lock').open('a') as lock:
  fcntl.flock(lock,fcntl.LOCK_EX)
  t=time.perf_counter()
  with urllib.request.urlopen(req,timeout=45) as f:r=json.load(f)
  return dict(prompt=msg,raw=r['choices'][0]['message']['content'].strip(),ms=round(1000*(time.perf_counter()-t),2),tokens=r['timings']['predicted_n'])
if __name__=='__main__':
 for h,m in [([],None),([{'skill':'N','delta_mm':220}],None),([],'F'),([{'skill':'F','delta_mm':-220}],'F'),([{'skill':'N','delta_mm':-220}],None)]:print(choose(h,m))
