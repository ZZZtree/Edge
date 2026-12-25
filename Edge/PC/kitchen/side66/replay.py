from cleanup_view import Room,View,spec,mj,np
from pathlib import Path
import json,cv2,zipfile
p=Path('runs/side66')
cv2.setNumThreads(1)
tracks={}
for key in 'XG':
 data=json.loads((p/f'66-{key}.json').read_text())
 tracks[key]=np.concatenate([np.load(p/(a['trial']+'.npy')) for a in data['steps']])
same=np.array_equal(tracks['X'],tracks['G'])
print('identical:',same,flush=True)
r=Room(spec(66))
v=View(r)
with zipfile.ZipFile(p/'views.zip','w') as z:
 for k in ('X' if same else 'XG'):
  for i,q in enumerate(tracks[k]):
   r.d.qpos[:]=q
   mj.mj_forward(r.m,r.d)
   rgb=v.render()
   ok,img=cv2.imencode('.jpg',cv2.cvtColor(rgb,cv2.COLOR_RGB2BGR),[cv2.IMWRITE_JPEG_QUALITY,93])
   assert ok
   z.writestr(f'{k}{i}.jpg',img.tobytes())
   if i%300==0:print(k,i,flush=True)
v.close()
print('done')
