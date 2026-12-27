import requests,concurrent.futures,hashlib,time
url='https://openaipublic.azureedge.net/clip/models/40d365715913c9da98579312b702a82c18be219cc2a73407c4526f58eba950af/ViT-B-32.pt'
N=353976522
def part(i):
 end=min(N,i+8000000)-1
 for k in range(6):
  try:
   r=requests.get(url,headers={'Range':f'bytes={i}-{end}'},timeout=30)
   assert r.status_code==206 and len(r.content)==end-i+1,(r.status_code,len(r.content))
   print(i,flush=True);return r.content
  except Exception as e:print(e,flush=True);time.sleep(1)
 raise ValueError(i)
with concurrent.futures.ThreadPoolExecutor(5) as pool:
 data=b''.join(pool.map(part,range(0,N,8000000)))
assert hashlib.sha256(data).hexdigest()==url.split('/')[-2]
open('text.pt','wb').write(data)
