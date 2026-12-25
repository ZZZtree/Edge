from skill_runtime import expand,validate,compile_move
from pathlib import Path
from statistics import median
import csv
def load(name):
 with Path(__file__).with_name(name+'.csv').open(encoding='utf-8-sig') as f:return list(csv.DictReader(f))
a,b=load('observed'),load('finger')
for row in a:
 print(row['case'],validate(row['plan']),compile_move(row['move']),row['move']==row['expected'])
print('move',sum(x['move']==x['expected'] for x in a))
for col in ('dense','sparse','control'):
 print(col,sum((x[col] if col=='dense' else expand(x[col]))==expand(x['expected']) for x in b),median(float(x[col+'_ms']) for x in b))
for col in ('move','plan','posture','fingers','joints'):
 print(col,median(float(x[col+'_ms']) for x in a))

