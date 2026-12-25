from goals import *
s=((),(2,),(0,),(1,))
assert parse('把咖啡盒放在茶叶盒上面')==(2,0)
assert parse('从下到上茶叶、咖啡、麦片')==(2,0,1)
assert parse('把三个盒子堆起来') is None
for bad in ['把咖啡放在咖啡上','杯子放在茶叶上','任意移动','从下到上咖啡、茶叶、茶叶']:
    try:parse(bad)
    except ValueError:continue
    raise AssertionError(bad)
for order in permutations(range(3)):
    path,n=plan(s,order)
    cur=s
    for obj,a,b in path:
        assert cur[a][-1]==obj
        cur=apply(cur,a,b)
    assert goal(cur,order)
    print(order,path)
    for obj,a,b in plan(cur,())[0]:cur=apply(cur,a,b)
    assert goal(cur,())
