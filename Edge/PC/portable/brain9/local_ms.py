import requests,hashlib,time,concurrent.futures as cf
from pathlib import Path
d=Path('base');d.mkdir(exist_ok=True)
u='https://www.modelscope.cn/models/Qwen/Qwen3.5-9B/resolve/master/'
fs=requests.get('https://www.modelscope.cn/api/v1/models/Qwen/Qwen3.5-9B/repo/files?Revision=master&Recursive=true',timeout=30).json()['Data']['Files']
m={'siblings':[dict(rfilename=f['Name'],size=f['Size'],lfs={'sha256':f['Sha256']}) for f in fs if f['Name'].endswith('.safetensors')]}
assert len(m['siblings'])==4
url=u
def get(t):
 n,l,h=t
 for j in range(6):
  try:
   a=url+n if j%2==0 else url.replace('huggingface.co','hf-mirror.com')+n
   r=requests.get(a,headers={'Range':f'bytes={l}-{h}'} if l>=0 else {},timeout=25)
   r.raise_for_status()
   if l<0:(d/n).write_bytes(r.content)
   else:
    assert r.status_code==206 and r.headers['Content-Range'].startswith(f'bytes {l}-{h}/') and len(r.content)==h-l+1
    with (d/(n+'.part')).open('r+b') as f:f.seek(l);f.write(r.content)
    (d/(n+'.'+str(l)+'.ok')).touch()
   return
  except Exception as e:
   time.sleep(j+1)
 raise RuntimeError(t)
with cf.ThreadPoolExecutor(8) as pool:
 list(pool.map(get,[(x['rfilename'],-1,-1) for x in m['siblings'] if x['rfilename'].endswith(('.json','.jinja','.txt')) and '/' not in x['rfilename']]))
 print('tokenizer ready',flush=True)
 for x in m['siblings']:
  n=x['rfilename']
  if not n.endswith('.safetensors') or (d/n).exists():continue
  p=d/(n+'.part');p.touch()
  tasks=[(n,l,min(l+16777216,x['size'])-1) for l in range(0,x['size'],16777216) if not (d/(n+'.'+str(l)+'.ok')).exists()]
  for i,v in enumerate(pool.map(get,tasks)):
   if i%30==0:print(n,i,len(tasks),flush=True)
  with p.open('rb') as f:assert hashlib.file_digest(f,'sha256').hexdigest()==x['lfs']['sha256']
  p.rename(d/n)
  for q in d.glob(n+'.*.ok'):q.unlink()
 print('verified',flush=True)
