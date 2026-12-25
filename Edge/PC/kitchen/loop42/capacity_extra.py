from dag import *
def main():
 log=Record(Path(sys.argv[1]));r=None
 changes=[[190],[],[130,255,400],[370],[],[180,310,455]]
 try:
  r=Rig();r.warm();log.manifest(r,scenario='capacity',timeline=changes,orders=['34','43','34','43','34','43'],jobs=[asdict(j) for j in jobs])
  totals=[]
  with ThreadPoolExecutor(3) as p:
   for i,order in enumerate(['34','43','34','43','34','43']):
    for value in order:
     assert r.x.lib.workers42(int(value))==0
     run(r,log,p,str(i+4)+'w'+value,changes[i],'D')
     stats=r.x.stats()
     assert stats['live']==0 and stats['granted']==stats['returned']
     totals.append(dict(run_id=log.tag,**stats))
     (log.d/'pools.json').write_text(json.dumps(totals,indent=1))
  release(r,log)
 finally:
  if r:r.close()
  log.close()
if __name__=='__main__':main()
