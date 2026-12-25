from storage import *
from cup_trial import trial
def test(i):
 b=World(*layout(0,i==105),i)
 try:
  o=detect(b.capture(b.d),b.seed,.255,True);k=configure(b,o,2)
  for v in ([[0]*6,[0,0,0,0,0,-2],[0,0,0,0,0,-1],[-30,0,0,0,0,0],[0,0,0,0,3,-2],[0,0,0,0,-3,-2]] if i==101 else list(candidates(b,o,k,False,10))):
   orig=b.d;b.elbow_search=bool(v[0])
   r=attempt(b,o,v,True,carry=False)
   print(v,r['reason'],r['audit_ok'],flush=True)
   if r['accept'] and r['audit_ok']:
    if i==101:
     for off in [-35,-20,0,25]:
      s,d=transfer(b,'盒',off,release=32)
      print(off,s,np.round((d.xpos[b.obj]-T)*1000,1),flush=True)
    else:
     for sign in [-1,1]:
      for spin in [0,-20,20,-45,45]:
       s=trial(b,sign,spin,.075,None,0)
       if isinstance(s,tuple):
        print(sign,spin,s[0],(s[1].xpos[b.obj]-T)*1000,s[1].xmat[b.obj,6],flush=True)
        if s[0]=='ok':return
       else:print(sign,spin,s,flush=True)
   b.d=orig
 finally:b.close()
if __name__=='__main__':test(int(sys.argv[1]))
