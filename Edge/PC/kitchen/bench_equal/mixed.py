from pathlib import Path
from equal_process import Process
import tempfile,os,numpy as np,time,cv2,zipfile,hashlib
clock=time.monotonic
root=Path("bench_equal/pair")
root.mkdir()
os.environ.update(BASE="0",ACTION_HEAD="1")
cv2.setNumThreads(1)
with zipfile.ZipFile("runs/side66/views.zip") as z:
 frames=np.stack([cv2.cvtColor(cv2.imdecode(np.frombuffer(z.read('X%d.jpg'%i),np.uint8),1),cv2.COLOR_BGR2RGB) for i in range(300,600)])
(root/'input.sha256').write_text(hashlib.sha256(frames).hexdigest())
with tempfile.TemporaryDirectory(dir='/dev/shm') as tmp:
 path=Path(tmp)/'ring'
 ring=np.memmap(path,mode='w+',dtype=np.uint8,shape=(16,540,800,3))
 ring[:]=0
 p=Process(root,path)
 p.send('map')
 assert p.recv()=='mapped 8'
 for rep,k in enumerate('XFFX'):
    name=str(rep)+'-'+k
    p.send('begin '+name+' '+k)
    start=clock()+.15
    if k=='F':p.send('calendar '+str(start)+' '+' '.join(str(i*40) for i in range(300)))
    for i,f in enumerate(frames):
        due=start+.04*i
        time.sleep(max(0,due-clock()))
        if i==1:p.send('prime')
        if i in [5,10,15]:
            p.send('ask %d %s'%(i//5-1,clock()))
        if i>=8:assert p.acks.get(timeout=6)==i-8
        cap=clock()
        ring[2*(i%8)]=f
        p.send(f'frame {i} {due} {cap} {clock()}')
    p.send('end')
    for i in range(3):
        response=p.recv()
        assert response.startswith('choice '+str(i)+' '),response
    assert p.recv()==('end 0' if k=='X' else 'end 307')
    for i in range(292,300):assert p.acks.get(timeout=6)==i
    print(name,clock()-start,flush=True)
 p.close()
