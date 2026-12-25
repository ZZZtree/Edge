from itertools import permutations
from time import perf_counter_ns
from goals import plan,apply,goal
import csv
from pathlib import Path
rows=[]
for order in permutations(range(3)):
    for layout in permutations([(),(0,),(1,),(2,)]):
        t=perf_counter_ns()
        path,seen=plan(layout,order)
        us=(perf_counter_ns()-t)/1000
        cur=layout
        for item,a,b in path:
            assert cur[a][-1]==item
            cur=apply(cur,a,b)
        assert goal(cur,order)
        rev,extra=plan(cur,())
        for item,a,b in rev:
            assert cur[a][-1]==item
            cur=apply(cur,a,b)
        assert goal(cur,())
        rows.append([layout,order,len(path),len(rev),seen,us])
with Path(__file__).with_name('symbolic.csv').open('w',newline='') as f:
    w=csv.writer(f)
    w.writerow(['layout','order','moves','unstack_moves','states_seen','search_us'])
    w.writerows(rows)
print(len(rows),'plans',min(x[2] for x in rows),max(x[2] for x in rows),'moves')
