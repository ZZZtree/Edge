from optimized import execute
from pathlib import Path
import json,traceback
for c in json.loads(Path('mini/general/cases.json').read_text()):
 try:execute(c['id'].replace('case','opt'),c['layout'],c['text'],True,c['drop'])
 except Exception:traceback.print_exc()
