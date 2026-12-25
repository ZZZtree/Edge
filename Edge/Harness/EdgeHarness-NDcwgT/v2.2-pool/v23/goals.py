"""Symbolic support planner. Stacks are tuples from bottom to top."""
import re
from collections import deque
from itertools import permutations
NAMES=("咖啡","麦片","茶叶")
def layout(state):
    if len(state)!=4 or sorted(v for s in state for v in s)!=[0,1,2]:
        raise ValueError("invalid scene")
    return state

def parse(text):
    t=re.sub(r"[ ，。、、,盒子把将的]","",text)
    if t in ("平铺","拆垛","全部平铺","重新平铺"):return ()
    if t in ("三个堆起来","堆起来","全部堆起来","三个堆叠起来"):return None
    names="("+"|".join(NAMES)+")"
    m=re.fullmatch(names+"(?:放到|放在|放|堆到|堆在|叠在|叠到)"+names+"上(?:面|方)?",t)
    if m and m[1]!=m[2]:return (NAMES.index(m[2]),NAMES.index(m[1]))
    m=re.fullmatch("(?:从下到上|自下而上|从下往上)(?:是|为|依次为)?"+names*3,t)
    if m and len(set(m.groups()))==3:return tuple(NAMES.index(n) for n in m.groups())
    raise ValueError("unsupported or ambiguous goal: "+text)

def goal(state,order):
    if order is None:return any(len(s)==3 for s in state)
    if not order:return max(map(len,state))==1
    return any(s[:len(order)]==order for s in state)

def apply(s,a,b):
    if not s[a] or a==b or len(s[b])>=3:raise ValueError("invalid pick")
    res=list(s);res[b]+=s[a][-1:];res[a]=s[a][:-1]
    return layout(tuple(res))

def plan(s,order):
    layout(s)
    q=deque([(s,[])]);seen={s}
    while q:
        cur,path=q.popleft()
        if goal(cur,order):return path,len(seen)
        for a,b in permutations(range(4),2):
            if not cur[a] or len(cur[b])>=3:continue
            # Descending beside a taller column sweeps the elbow through it.
            if any(abs(i-a)==1 and len(c)>len(cur[a]) for i,c in enumerate(cur)):continue
            if any(abs(i-b)==1 and len(c)-(i==a)>len(cur[b])+1 for i,c in enumerate(cur)):continue
            nxt=apply(cur,a,b)
            if nxt in seen:continue
            if order==() and cur[b]:continue
            seen.add(nxt);q.append((nxt,path+[(cur[a][-1],a,b)]))
    raise ValueError("unreachable with current clearance rules")


