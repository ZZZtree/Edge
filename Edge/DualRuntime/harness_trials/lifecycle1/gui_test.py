from dualloop.tidy_gui import execute,PROMPT
from pathlib import Path
import os
answers=iter('左右换')
r=execute(lambda request: next(answers),PROMPT+'依赖：蓝色短柱甲稳定后再整理蓝色短柱乙',8200,10,Path(os.environ['E']),lambda e:None,True)
print(r['run'],r['ok'],len(r['points']))
