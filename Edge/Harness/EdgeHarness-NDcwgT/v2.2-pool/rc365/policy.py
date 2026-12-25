from pathlib import Path
import time,base64,fcntl,json,urllib.request,sys
root=Path('/dev/shm/ehmini')
def ask(images,goal,extra):
 msg=goal+'。图像来自同一机器人左右两台相机。判定指定的最上层抽屉当前状态及下一动作。完全打开才算开到位，完全推回才算关闭，未到位继续操作，已到位则结束。'+extra
 parts=[dict(type="image_url",image_url=dict(url='data:image/jpeg;base64,'+base64.b64encode(im.read_bytes()).decode())) for im in images]+[dict(type='text',text=msg)]
 data=dict(messages=[dict(role='user',content=parts)],grammar='root ::= ("打开" | "关闭" | "部分打开") "|" ("拉开" | "推回" | "结束")',temperature=0,max_tokens=36,chat_template_kwargs=dict(enable_thinking=False))
 with (root/'studio31.infer.lock').open('a') as lock:
  fcntl.flock(lock,fcntl.LOCK_EX)
  req=urllib.request.Request('http://127.0.0.1:18754/v1/chat/completions',json.dumps(data).encode(),{'Content-Type':'application/json','Authorization':'Bearer '+(root/'key').read_text().strip()})
  t=time.monotonic()
  with urllib.request.urlopen(req,timeout=90) as f:r=json.load(f)
  return dict(raw=r['choices'][0]['message']['content'],ms=round(1000*(time.monotonic()-t)),timings=r['timings'])
