import re,urllib.request as u,urllib.parse as p,hashlib,time,concurrent.futures as cf,os
from pathlib import Path
d=Path('wheels');d.mkdir(exist_ok=True)
def metadata(nv):
 n,v=nv
 url='https://pypi.tuna.tsinghua.edu.cn/simple/'+n+'/'
 h=u.urlopen(url,timeout=25).read().decode()
 w=re.findall('href="([^"]+/'+re.escape(n.replace('-','_')+'-'+v)+r'-(?:cp310-cp310|py3-none)-manylinux[^"]*x86_64.whl#sha256=[a-f0-9]+)"',h)[0]
 q,sha=w.split('#sha256=')
 a=p.urljoin(url,q)
 r=u.urlopen(u.Request(a,headers={'Range':'bytes=0-1'}),timeout=30)
 l=int(r.headers['Content-Range'].split('/')[-1])
 fn=d/q.split('/')[-1]
 print(n,l,flush=True)
 return a,sha,l,fn
def part(t):
 a,fn,l,h=t
 mark=d/(fn.name+'.'+str(l)+'.ok')
 if mark.exists():return
 for j in range(8):
  try:
   with u.urlopen(u.Request(a,headers={'Range':f'bytes={l}-{h}'}),timeout=22) as r:
    assert r.status==206 and r.headers['Content-Range'].startswith(f'bytes {l}-{h}/')
    b=r.read()
    assert len(b)==h-l+1
    with open(str(fn)+'.part','r+b') as f:f.seek(l);f.write(b)
    mark.touch();return
  except Exception as e:
   print(fn,l,type(e).__name__,flush=True);time.sleep(1+j)
 raise RuntimeError(t)
pkgs=[x.strip().split('==') for x in open('lock.txt') if x.startswith(('torch==','triton==','nvidia-cublas','nvidia-cudnn','nvidia-cufft','nvidia-nccl','nvidia-cusparse','nvidia-cusolver'))]
with cf.ThreadPoolExecutor(16) as pool:
 files=list(pool.map(metadata,pkgs))
 tasks=[]
 for a,sha,l,fn in sorted(files,key=lambda x:-x[2]):
  if fn.exists():continue
  Path(str(fn)+'.part').touch()
  tasks.extend((a,fn,i,min(i+(8<<20),l)-1) for i in range(0,l,8<<20))
 for j,f in enumerate(cf.as_completed([pool.submit(part,t) for t in tasks])):
  f.result()
  if j%16==0:print(j,len(tasks),flush=True)
for a,sha,l,fn in files:
 if fn.exists():continue
 h=hashlib.sha256()
 with open(str(fn)+'.part','rb') as f:
  for b in iter(lambda:f.read(1048576),b''):h.update(b)
 assert h.hexdigest()==sha
 os.rename(str(fn)+'.part',fn)
print('verified',flush=True)
