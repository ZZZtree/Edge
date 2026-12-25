import json
from pathlib import Path
import statistics as st
ref=['grasp_red','lift','move_above_green','lower','release','done']
for d in sorted(Path('.').iterdir()):
 if not d.is_dir() or not (d/'plan.json').exists():continue
 def read(f):return json.loads(f.read_text(encoding='utf8'))
 def ans(f):return json.loads(read(f)['response']['choices'][0]['message']['content'])
 try:p=ans(d/'plan.json')['plan']
 except ValueError:print(d,'invalid');continue
 j=sorted(d.glob('judge*.json'))
 print(d,'plan',p==ref,'actions',[ans(x)['next'] for x in j],'mean', round(st.mean(read(x)['seconds'] for x in j),3) if j else '-')
