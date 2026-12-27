from relation_rsi import *
mem=Memory()
for x in map(json.loads,open(ROOT/'ambiguity.jsonl')):
 a=mem.lookup('locate_hidden',x['order'],[(1,'球','covered_by',x['seen'])],'球',not x['reject'])
 assert (a is None)==(x['steps']==2)
 if a:assert x['order'].index(a[1])+1==x['correct']
print('36 gate replays OK')
