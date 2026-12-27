from dualloop.rgb_lifecycle import Life,parse_dependencies
from graphlib import CycleError
good='整理。依赖：蓝色短柱甲稳定后再整理蓝色短柱乙'
assert parse_dependencies(good)==('整理。',{'p10':['p00']})
for x in ('依赖：','依赖：蓝色短柱甲稳定后再整理蓝色短柱甲','依赖：未知稳定后再整理蓝色短柱甲'):
 try:parse_dependencies(x);raise AssertionError(x)
 except ValueError:pass
graph={'p00':[],'p10':['p00']}
try:Life(graph.copy(),{},{'p00':['p10']},(),{});raise AssertionError
except CycleError:pass
a=Life(graph,{},parse_dependencies(good)[1],(),{})
def check(t,u,phase):
 a.observe('p00',t,None if u is None else [u,2,3000,10,10])
 assert a.state['p00']['phase']==phase
check(0,0,'SETTLING');check(100,1,'SETTLING');check(100,2,'SETTLING');check(200,1,'STABLE')
a.ticket={'p00':a.state['p00']['rev']}
a.validate(['p00'],200)
for t in (451,):
 try:a.validate(['p00'],t);raise AssertionError
 except ValueError:pass
check(300,4,'MOVING');check(400,None,'UNKNOWN');check(500,5,'SETTLING');check(600,5,'SETTLING');check(700,5,'STABLE')
try:a.validate(['p00'],700);raise AssertionError
except ValueError:pass
a.commit({'p00'},700);assert a.state['p00']['phase']=='RELEASED'
a.commit({'p10'},800);assert all(v['phase']=='INACTIVE' for v in a.state.values())
print('PASS')
