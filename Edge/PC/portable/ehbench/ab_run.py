import subprocess,random,pathlib,sys,json
out=pathlib.Path('abl');out.mkdir(exist_ok=True)
for r in range(3):
 for hz in (90,30):
  modes='full direct lean mini'.split()
  if hz==90:modes+='share merge pool ahead cancel slice priority latest bg pin prefix budget'.split()
  random.Random(802+r+hz).shuffle(modes)
  for m in modes:
   path=out/f'{hz}_{r}_{m}.json'
   if path.exists():continue
   data=subprocess.check_output([sys.executable,'ablate.py',m,str(hz),'3'])
   d=json.loads(data);assert d['bg']==540 and len(d['chains'])==3
   path.write_bytes(data)
   print(hz,r,m,d['on_time'],d['change95'],flush=True)
print('DONE')
