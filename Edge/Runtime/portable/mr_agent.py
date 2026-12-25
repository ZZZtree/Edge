import os,sys,json
os.environ['REQUEST_LOG']='mr_live_calls.jsonl'
from edgeharness import backend as e
try:
 for line in sys.stdin:
  st=json.loads(line)
  v=e.ask(8+int(bool(st['failure'])),st['idx'],'Marvin抓取并抬升100mm横移100mm。A侧握 B顶部两指捏 R采用经验推荐。根据尺寸、位姿、历史和失败反馈选择，避免重复。仅输出一个字母。',json.dumps(st,ensure_ascii=False,separators=(',',':')),'root ::= [ABR]',None)
  print('RESULT='+v.strip(),flush=True)
finally:e.f.close();e.s.close();e.x.close()




