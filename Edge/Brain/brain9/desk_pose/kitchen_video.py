import numpy as np, mujoco as mj
def decor(s):
 def shape(x,y,z,a,b,c,color,typ=6):
  g=s.geoms[s.ngeom];s.ngeom+=1
  mj.mjv_initGeom(g,typ,np.array([a,b,c],float),np.array([x,y,z],float),np.eye(3).flatten(),np.array([*color,1],np.float32))
 def cyl(x,y,h,r,col,base=-.235):
  shape(x,y,base+h/2,r,h/2,0,col,5)
 grey=(.42,.51,.55);tile=(.76,.83,.81);oak=(.58,.36,.18);green=(.08,.33,.31);milk=(.9,.88,.8)
 shape(.55,.66,.05,3,.02,.54,grey)
 for j in range(25):
  for k in range(12):
   shape(-2.3+j*.2+k%2*.1,.634,-.225+.082*k,.099,.007,.04,tile)
 shape(.6,.3,-.213,.37,.14,.022,oak)
 for j in range(4):
  x=.26+j*.23
  shape(x,.54,.32,.113,.11,.16,green)
  shape(x,.416,.194,.052,.008,.004,oak)
 for j in range(3):
  x=.47+.10*j
  cyl(x,.245,.15-.026*j,.043,milk,-.191)
  cyl(x,.245,.014,.045,oak,-.041-.026*j)
  cyl(x,.245,.023,.012,oak,-.037-.026*j)
 shape(.6,.3,-.44,.37,.14,.205,green)
 for k in range(4):
  cyl(.82,-.165,.012,.087,milk,-.235+.013*k)
  cyl(.82,-.165,.003,.088,green,-.225+.013*k)
 cyl(.90,-.255,.107,.046,green)
 cyl(.90,-.255,.001,.041,(.14,.085,.045),-.128)
 shape(.90,-.255,-.182,.063,.008,.025,green)
 for j in range(0):
  shape(.89,.26,-.106,.012,.032,.085,(.18,.35,.19),2)