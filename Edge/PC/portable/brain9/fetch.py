import requests,time,os,hashlib,concurrent.futures as cf
from pathlib import Path
a=requests.get('https://www.modelscope.cn/api/v1/models/Qwen/Qwen3.5-9B/repo/files?Revision=master&Recursive=true',timeout=30).json()['Data']['Files']
d=Path('../base')
files={x['Name']:x for x in a if x['Name'].endswith('.safetensors')}
assert len(files)==4
def part(args):
 n,l,h=args
 p=d/(n+'.part')
 for trial in range(7):
  try:
   with requests.get('https://www.modelscope.cn/models/Qwen/Qwen3.5-9B/resolve/master/'+n,headers={'Range':f'bytes={l}-{h}'},timeout=50,stream=True) as r:
    assert r.status_code==206 and r.headers['Content-Range'].startswith(f'bytes {l}-{h}/'),r.status_code
    with p.open('r+b') as f:
     f.seek(l)
     for b in r.iter_content(1048576):f.write(b)
     assert f.tell()==h+1
    return
  except Exception as e:
   print(type(e),l,trial,flush=True);time.sleep(2+trial)
 raise RuntimeError(args)
tasks=[]
for n,x in files.items():
 size=x['Size']
 (d/(n+'.part')).touch()
 for l in range(0,size,32<<20):tasks.append((n,l,min(l+(32<<20),size)-1))
with cf.ThreadPoolExecutor(24) as pool:
 for i,q in enumerate(cf.as_completed([pool.submit(part,t) for t in tasks])):
  q.result()
  if i%8==0:print(i,len(tasks),flush=True)
for n,x in files.items():
 p=d/(n+'.part')
 with p.open('rb') as f:sha=hashlib.file_digest(f,'sha256').hexdigest()
 assert sha==x['Sha256']
 print(n,sha,flush=True);p.rename(d/n)
Path('verified').touch()
