python3 - <<'PY'
import glob,json,numpy as np
print('seed,tick8,tick696,tick864,tick1080,tick1560,tick1792,tick2072,tick2400,max_pair_diff')
for f in sorted(glob.glob('runs/cl0*/*-G.json')):
 for s in json.load(open(f))['steps']:
  if s.get('item')!=2:continue
  p=f.rsplit('/',1)[0]+'/'+s['trial']
  a=np.load(p+'.npy');b=np.load(p[:-1]+'X.npy')
  assert abs(a[-1,72]-s['xyz'][0])<0.0001
  print(f.split('/')[-1][:-7],*np.round((a[[0,86,107,134,194,223,258,299],72]-.594)*1000,2),np.max(abs(a-b)),sep=',')
PY
