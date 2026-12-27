from cup_sim import *
from follow_policy import Follow
s=Sim()
p=Follow()
try:
    p.command('杯子移动后再跟随')
    for i in range(50):
        if i==20:p.command('跟随1秒')
        xy=observe(s.snap([445 if i<10 else 465,-320])[0])
        goal=p.tick(xy)
        assert s.move(goal,p.speed)
        if i in (0,9,12,19,20,46,47,49):print(i,p.state)
        if i<10:assert p.state=='WAIT'
        if i in (12,19,46):assert p.state=='RUNNING'
        if i>=47:assert p.state=='DONE' and goal is None
finally:s.close()
