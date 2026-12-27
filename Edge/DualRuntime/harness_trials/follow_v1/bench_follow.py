from cup_sim import *
from follow_policy import Follow
import json,csv,sys
from pathlib import Path
out=Path(__file__).parent
def test():
    s=Sim()
    rows=[]
    video=cv2.VideoWriter(str(out/'demo.avi'),cv2.VideoWriter_fourcc(*'MJPG'),15,(960,664))
    p=Follow()
    try:
        for i in range(155):
            a=i*.056
            pos=np.array([445+41*np.sin(a),-315+35*np.cos(a)])
            start=time.monotonic()
            images=s.snap(pos)
            im=images[0].copy()
            if 86<=i<95:im[:]=0
            xy=observe(im)
            cmd={0:'让你的右手跟着我的杯子移动',40:'你现在在做什么',51:'慢一点',65:'暂停',76:'继续',110:'靠近一点',145:'停止'}.get(i)
            if cmd:print(i,cmd,p.command(cmd))
            q=s.w.cmd.copy()
            xyz=p.tick(xy)
            if not s.move(xyz,p.speed):p.state='BLOCKED'
            actual=s.actual()
            ms=1000*(time.monotonic()-start)
            rows.append([i,p.state,p.version,round(ms,2),None if xy is None else round(np.linalg.norm(xy-pos),3),round(np.linalg.norm(actual[:2]-pos+[0,p.gap]),3),float(abs(q-s.w.cmd).max()),*pos,*actual])
            frame=cv2.copyMakeBorder(im[:,:,::-1],0,64,0,0,cv2.BORDER_CONSTANT,value=(36,29,19))
            cv2.putText(frame, f'{i:03d}    {p.state}    gap {p.gap} mm    velocity cap x{p.speed:.2f}    revision {p.version}', (30,641),0,.8,(245,215,135),2)
            video.write(frame)
            if i in (0,40,72,89,100,120,142):
                cv2.imwrite(str(out/f'view{i}.jpg'),images[0][:,:,::-1])
        with (out/'trace.csv').open('w') as f:
            w=csv.writer(f);w.writerow('frame state revision wall_ms vision_mm tracking_xy_mm max_cmd_delta cup_x cup_y tcp_x tcp_y tcp_z'.split());w.writerows(rows)
        from collections import Counter
        print(Counter(r[1] for r in rows))
        for c in [3,4,5]:
            vals=[r[c] for r in rows if r[c]!=None and (c!=5 or (r[1]=='RUNNING' and r[0]>=20))]
            if vals:print(c,np.percentile(vals,[50,95,100]))
        for lo,hi,state in [(65,76,'PAUSED'),(86,95,'LOST'),(145,155,'STOPPED')]:
            assert all(r[1]==state and r[6]==0 for r in rows[lo:hi])
        assert all(rows[i][1]=='RUNNING' for i in [39,40,64,78,97,144])
        assert not any(r[1]=='BLOCKED' for r in rows)
    finally:video.release();s.close()
if __name__=='__main__':test()
