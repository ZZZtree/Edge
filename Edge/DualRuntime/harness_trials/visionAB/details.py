import numpy as np,json
r=[json.loads(l) for l in open('answers.jsonl') if json.loads(l)['i']]
d=json.load(open('metrics.json'))
for mode in d:
 a=[x for x in r if x['mode']==mode]
 print(mode,'mean preprocess, prefill, decode, cached_tokens:',np.round(np.mean([[x['prep'],x['timings']['prompt_ms'],x['timings']['predicted_ms'],x['timings']['cache_n']]for x in a],0),2))
 print('wrong side/absent',[x['i'] for x in d[mode] if not x['correct']])
 print('distance in pixels (positive only)',[(x['i'],round(x['err'],1) if x['err']!=None else '-') for x in d[mode] if x['truth']!='N'])
 if mode in ('box','seg','geo'):
  no=wrong=ok=0
  for x,y in zip(a,d[mode]):
   opts=[o for o in x['info'] if o[0]=='橙']
   if y['truth']=='N':
    if opts:wrong+=1
   elif not opts:no+=1
   else:ok+=int(any(np.linalg.norm(np.array(q[1:3])*[.96,.6]-y['pt'])<15 for q in opts))
  print('upstream missing, false alarm scenes, hits',no,wrong,ok)
