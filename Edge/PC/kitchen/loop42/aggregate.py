from verify42 import *
base=Path(__file__).resolve().parents[2]/'runs'
def main():
 for exp,fn in [('chunk42a',chunk),('vision42',vision),('dag42a',dag),('lite42',media),('cap42',lambda d:dag(d,True))]:
  fn(base/('20261220-'+exp))
 x,y=[base/('20261220-'+e) for e in ['cap42','extra42']]
 check(y)
 rows=load(x)+load(y);pools=get(x,'pools.json')+get(y,'pools.json')
 assert len(rows)==len(pools)==20
 assert all(p['granted']==p['returned'] and p['live']==0 for p in pools)
 assert len({r['run_id'] for r in rows})==20
 ev=load(y,'events.jsonl')
 for r in load(y):
  e=[a for a in ev if a['run_id']==r['run_id'] and a['task_id']=='dag']
  changes=[a for a in e if a['event']=='replace']
  commits=[a for a in e if a['event']=='commit']
  assert len(changes)==len(r['changes']) and len(commits)==3 and all(not changes or a['revision']==changes[-1]['revision'] for a in commits)
  assert [a['result'] for a in commits]==['一号包裹→收纳槽','三号包裹→二号包裹顶面','一号包裹→三号包裹顶面']
 totals=[];pairs=[]
 for w in ['3','4']:
  a=[r for r in rows if 'w'+w in r['run_id']]
  b=[r for r in pools if 'w'+w in r['run_id']]
  assert len(a)==len(b)==10
  totals.append(dict(workers=w,n=len(a),success=sum(r['ok'] for r in a),voice_match=sum(r['match'] for r in a),wall_ms=avg([r['wall'] for r in a]),replan_avg=avg([r['replan'] for r in a if r['changes']]),audio99=q([v for r in a for v in r['audio_ms']]),**coverage(a),**ctrl(a),native_misses=sum(r['deadline_misses'] for r in b),lease=sum(r['granted'] for r in b)))
 for i in range(10):
  a,b=[next(r for r in rows if r['run_id']==f'dag-{i}w{w}-D') for w in [3,4]]
  assert a['changes']==b['changes']
  pairs.append(dict(pair=i,changes=len(a['changes']),old=a['wall'],new=b['wall'],old_age=q([f[2] for f in a['frames']]),new_age=q([f[2] for f in b['frames']]),old_skip=a['skipped'],new_skip=b['skipped'],old_ctrl=q(a['lag']),new_ctrl=q(b['lag'])))
 save(base,'capacity10',totals);save(base,'capacity_pairs',pairs)
 print('10 pairs',totals)
if __name__=='__main__':main()

