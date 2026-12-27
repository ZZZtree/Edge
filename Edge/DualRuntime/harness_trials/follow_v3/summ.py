import json,sys,numpy as np,collections
groups=collections.defaultdict(list)
for f in sys.argv[1:]:
 for l in open(f):
    r=json.loads(l)
    groups[tuple(r['cfg'])].append(r)
print('config, rounds, visual P95 / ontime, audio P95, Q mean P95, step P95, err P95, misses, count, correct')
for k,rows in groups.items():
 def x(name):return np.array([v for r in rows for v in r[name]])
 def p(name):return round(np.percentile(x(name),95),2)
 print(k,len(rows),p('vis'),round(100*np.mean(x('vis')<=100),1),p('audio'),round(x('q').mean(),2),p('q'),p('cmd'),p('err'),sum(r['stats'][4] for r in rows),sum(r['stats'][0] for r in rows),sum(r['answers']==['状态','慢一点','靠近一点'] and r['asr']==['小助手开始跟随'] for r in rows))

