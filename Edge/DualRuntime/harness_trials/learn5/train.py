from run import *
for i in range(1000+int(sys.argv[1]),1060,3):
 y=reset(i);f=features(rig.snap())
 rng=np.random.default_rng(i+700)
 dx,dy=rng.uniform(-1,1,2)*[14,19] if i%3==2 else (0,0)
 act=[y[0]+dx,y[1]+dy,[0,y[2],0][i%3]]
 frames,r=play(*act)
 print(json.dumps([i,y,f,act,frames,r]))
rig.rr.close()
