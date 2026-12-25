from frozen_eval import *
live=read('live')
calls=read('liveasks')
assert len(live)==24 and len(calls)==36
print('live',Counter((r['baseline'],r['res']['ok']) for r in live))
print('orient',Counter((r['pose'][1],r['res']['ok']) for r in live))
print('live rejects',sum(not r['res']['key'] for r in live))
print('live changed',sum(len(r['res']['trace'])==2 for r in live))
print('ms model,preview,direct,after',mean(r['ms'] for r in calls if r['level']==4),mean(sum(a[2] for a in r['res']['trace']) for r in live),mean(r['direct']['ms'] for r in live),mean((r['res']['result'] or {}).get('ms',0) for r in live))
plans=[]
for a in calls:
 if a['level']!=5:continue
 s=json.loads(a['user'])
 opened=s['drawer']=='开'
 close=s['task'].endswith('关上')
 reverse=a['raw'].strip()=='B'
 dag=graph(opened,reverse,close)
 proposal=schedule(dag,'')
 state={'drawer':opened,'stored':[]}
 def tool(n):
  if n=='O':state['drawer']=True
  elif n=='C':state['drawer']=False
  elif state['drawer']:state['stored'].append(s[n])
  else:return False
  return True
 k='drawer:'+str(a['case'])
 for n in proposal:assert step(mem,k,1,'',dag,tool)==n
 ok=(state['drawer']==(not close) and len(state['stored'])==2 and s['task'].startswith('先放'+state['stored'][0]+'再放'+state['stored'][1]+'到抽屉'))
 plans.append(dict(case=a['case'],proposal=proposal,ok=ok,state=state))
print('factored',sum(t['ok'] for t in plans),[t['case'] for t in plans if not t['ok']])
(out/'drawer.json').write_text(json.dumps(plans,ensure_ascii=False,indent=2),encoding='utf8')
print('preview time switch vs one',score(test,policy))
print('poses paired',Counter((r['pose'][1],d['hybrid']['ok']) for r,d in zip(rows,details)))
print('details',[(r['name'],r['p'],r['res']['key']) for r in live if r['res']['ok']])

