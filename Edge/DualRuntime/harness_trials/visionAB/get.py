import requests,concurrent.futures as cf,hashlib,os,time
N=918166080
def get(i):
 j=min(N,i+8000000)-1
 for k in range(6):
  try:
   h=['huggingface.co','hf-mirror.com'][k%2]
   r=requests.get('https://'+h+'/unsloth/Qwen3.5-9B-GGUF/resolve/main/mmproj-F16.gguf',headers={'Range':f'bytes={i}-{j}'},timeout=25)
   assert len(r.content)==j-i+1 and r.status_code==206,(r.status_code,len(r.content))
   os.pwrite(fd,r.content,i);print(i,flush=True);return
  except Exception as e:print(str(e)[:50],flush=True)
 raise RuntimeError(i)
fd=os.open('part',os.O_CREAT|os.O_RDWR,0o600)
with cf.ThreadPoolExecutor(7) as p:list(p.map(get,range(0,N,8000000)))
os.close(fd)
assert hashlib.sha256(open('part','rb').read()).hexdigest()=='f70dc3509053962b0d0d3ee8a7eacebf5d60aa560cad78254ae8698516ae029f'
os.rename('part','vision.gguf')
