from .rod_ik import *
import sys
def mirror(q):
    return q*np.array([-1,1,-1,1,-1,1,-1])
def build(w,x,y,roll,top=150):
    q=np.array([-.87,-1.55,1.22,-1.79,.27,.01,.57])
    rows=[]
    for z in range(0,top+1,10):
        e,q=fit(w,target(w,1570,x,y,-210.55+z,roll),q)
        if e>.45:raise RuntimeError(('ik',z,round(e,2)))
        rows.append(q)
    return np.array(rows)
def travel(w,j,Z,start,end,duration):
    for s in np.linspace(0,1,duration):
        z=(start+(end-start)*s*s*(3-2*s))/10
        k=min(int(z),len(Z)-2)
        q=Z[k]+(z-k)*(Z[k+1]-Z[k])
        w.cmd[j,:7]=mirror(q) if j else q
        w.step()

def fingers(w,j,close=True):
    for t in (range(1570,2170) if close else range(2169,1569,-1)):
        w.cmd[j,7:]=w.path[j,t,7:]
        w.step()

def test(w,x,y,roll):
    Z=build(w,x,y,roll)
    w.home[:,7:]=w.path[:,1570,7:]
    w.home[0,:7]=Z[15];w.home[1,:7]=mirror(Z[15])
    w.reset((x-435,0))
    travel(w,0,Z,150,0,900)
    print('down',info(w),end=' ')
    fingers(w,0)
    print('close',info(w),end=' ')
    travel(w,0,Z,0,100,700)
    print('up',info(w),end=' ')
    for _ in range(250):w.step()
    print('hold',info(w))
if __name__=='__main__':
    for roll in map(int,sys.argv[1:]):
        w=scene(390)
        print(roll,end=' ')
        try:test(w,435,145,roll)
        except RuntimeError as e:print(e)
