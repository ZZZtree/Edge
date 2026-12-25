from policy import *
ops=['捡起纸盒','搬运纸盒','拉开抽屉','打开冰箱门','关闭抽屉','不支持']
def choose(text):
 if not text.strip():raise ValueError('请先输入指令')
 sysmsg='将用户的中文指令匹配为一项仿真技能。拿起或举高并保持为捡起纸盒。移动或放到右侧为搬运纸盒。仅支持橙色纸盒、抽屉、冰箱门。其他物品、方向或多任务选不支持。只输出技能全名。'
 data=dict(messages=[dict(role='system',content=sysmsg),dict(role='user',content=text)],grammar='root ::= '+' | '.join(json.dumps(x,ensure_ascii=False) for x in ops),temperature=0,max_tokens=24,chat_template_kwargs=dict(enable_thinking=False))
 with (root/'studio31.infer.lock').open('a') as lock:
  fcntl.flock(lock,fcntl.LOCK_EX)
  req=urllib.request.Request('http://127.0.0.1:18754/v1/chat/completions',json.dumps(data).encode(),{'Content-Type':'application/json','Authorization':'Bearer '+(root/'key').read_text().strip()})
  t=time.monotonic()
  with urllib.request.urlopen(req,timeout=45) as f:r=json.load(f)
  return r['choices'][0]['message']['content'].strip(),round(1000*(time.monotonic()-t))
if __name__=='__main__':
 for x in ['捡起橙色纸盒并保持','把纸盒搬到右侧','拉开抽屉','打开冰箱门','把抽屉推回去','帮我洗衣服']:print(x,choose(x))
