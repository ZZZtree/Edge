import requests,concurrent.futures as cf,os,time,hashlib
from pathlib import Path
d=Path('sft/Qwen2B');d.mkdir(exist_ok=True)
repo='Qwen/Qwen3.5-2B'
api=requests.get('https://huggingface.co/api/models/'+repo+'?blobs=true',timeout=20).json()
u='https://huggingface.co/'+repo+'/resolve/'+api['sha']+'/'
name='model.safetensors-00001-of-00001.safetensors'
item=next(a for a in api['siblings'] if a['rfilename']==name)
print(item,flush=True)
size=item['size'];part=8<<20
def get(i):
 p=d/(str(i)+'.part' if type(i)==int else i)
 if p.exists():return
 for j in range(12):
  try:
   url='https://huggingface.co/'+repo+'/resolve/main/'
   if type(i)==int:
    start=i*part;end=min(start+part,size)-1
    r=requests.get(url+name,headers={'Range':f'bytes={start}-{end}'},timeout=20)
    assert r.status_code==206 and r.headers['Content-Range'].startswith(f'bytes {start}-{end}/') and len(r.content)==end-start+1,(r.status_code,len(r.content))
   else:
    r=requests.get(url+i,timeout=40);r.raise_for_status()
   p.write_bytes(r.content);return
  except Exception as e:
   if j in (0,3):print(i,str(e)[:120],flush=True)
   time.sleep(1+j)
 raise ValueError(i)
N=(size+part-1)//part
with cf.ThreadPoolExecutor(16) as pool:
 list(pool.map(get,['config.json','tokenizer.json','tokenizer_config.json','chat_template.jinja']+list(range(N))))
h=hashlib.sha256()
with (d/'tmp').open('wb') as f:
 for i in range(N):
  b=(d/f'{i}.part').read_bytes();h.update(b);f.write(b)
assert h.hexdigest()==item['lfs']['sha256']
(d/'tmp').replace(d/'model.safetensors')
for i in range(N):(d/f'{i}.part').unlink()
print('OK')

