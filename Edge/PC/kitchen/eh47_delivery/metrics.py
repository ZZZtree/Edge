from pathlib import Path
import re,json,statistics,sys
from collections import Counter
d=Path(__file__).parent/'runs/20261220-skill47'
def rows(name):
 return [json.loads(x) for x in (d/(name+'.jsonl')).read_text().splitlines()]
for file in sorted(d.glob('*.stats')):
 samples=[]
 for line in file.read_text().splitlines():
  def num(pattern):return float(re.search(pattern,line)[1])
  try:
   cpu=list(map(int,re.findall(r'(\d+)%@',line)))
   samples.append([num(r'RAM (\d+)/'),num(r'tj@([\d.]+)C'),num(r'GR3D_FREQ (\d+)%'),sum(cpu)/len(cpu),sum(num(p+r' (\d+)mW') for p in ['VDD_GPU_SOC','VDD_CPU_CV','VIN_SYS_5V0'])/1000])
  except (AttributeError,TypeError,ZeroDivisionError):pass
 print(file.stem,len(samples),'RAM,Tj,GPU,CPU,rails(mean/max)',[(round(statistics.mean(a),2),round(max(a),2)) for a in zip(*samples)])
sys.path.insert(0,str(d.parents[1]/'rc365/skill47'))
from skill_runtime import expand,validate
def correct(r):
 raw=r['raw']
 try:
  if r['level'] in [9,11,12,13,14,16,17,18]:return expand(raw)==r['expected']
  if r['level']==1:return raw=='搬'+r['expected']
  if r['level']==2:return validate(raw)=='通过' and raw[2]+raw.split()[3][2]==r['expected']
  return raw==r['expected']
 except (IndexError,ValueError):return False
for name in ['named','ref','stage','compact','ab','cache','livehand']:
 if not (d/(name+'.jsonl')).exists():continue
 data=rows(name)
 for l,kind in sorted({(a['level'],a.get('kind','')) for a in data}):
  group=[a for a in data if a['level']==l and a.get('kind','')==kind]
  print(name,l,kind,sum(map(correct,group)),len(group),round(statistics.median(a['ms'] for a in group),2),[a['raw'] for a in group][:10])
a=rows('batch')
print('finger',len(a),sum(r['ok'] for r in a if r['exact']),max(r['maxerr_rad'] for r in a if r['exact']))
a=rows('resume')
for r in sorted(a,key=lambda r:(r['level'],r['case'])):print(r['level'],r['case'],r['ok'],r.get('delta_mm'),r.get('stable_samples'),r.get('error'))
if (d/'hands.jsonl').exists():
 for kind in ['model','literal']:
  h=[r for r in rows('hands') if r['kind']==kind]
  print(kind,len(h),sum(a['ok'] for a in h),max([a['maxerr_rad'] for a in h if a['ok']] or [0]))
for name in ['stage','livehand']:
 if (d/(name+'.log')).exists():
  for line in (d/(name+'.log')).read_text(errors='replace').splitlines():
   if line.startswith(('SWITCH','REJECT','EPISODE')):print(line)

for level in (16,17,18):
 warm=[r for r in rows('cache') if r['level']==level][1:]
 print('warm',level,'saved,ttft,ms',*[statistics.median(r[k] for r in warm) for k in ('saved','ttft','ms')])
