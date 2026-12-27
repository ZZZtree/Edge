from dualloop.tidy_gui import execute,PROMPT
from dualloop.brain import Brain
import os
from pathlib import Path
b=Brain()
try:
 os.environ['EDGE_TASK_EVALUATOR']='1'
 r=execute(b,PROMPT,42,10,Path(os.environ['C']),lambda e:None,True)
 print('RESULT',r['run'],r['ok'],len(r['evaluations']),r['rules'])
finally:b.close()
