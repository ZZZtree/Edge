import cv2,sys,json,os
from pathlib import Path
from dualloop.color_perception import mask
for path in map(Path,sys.argv[1:]):
 if not (path/'result.json').exists():continue
 x=json.load(open(path/'result.json'))
 print(path.name,x['obs']['p00'],x['events'][-1]['truth']['p00'])
 for s in ['recheck','approach','lift','carry','done']:
  a=[]
  for j in range(3):
   m=mask(cv2.imread(str(path/('p00_'+s+str(j)+'.png')))[:,:,::-1],'blue')
   boxes=cv2.connectedComponentsWithStats(m)[2][1:]
   a.append([b.tolist() for b in boxes if b[-1]>380][:4])
  print(s,a)
