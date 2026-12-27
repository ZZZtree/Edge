import json,glob,numpy as np,sys,collections
for mode in ['full','fixed','event','memory']:
 r=sum([json.load(open(f))for f in sorted(glob.glob(sys.argv[1]+'*_'+mode+'.json'))],[])
 if not r:continue
 ms=[x['ms'][-1] for x in r];print(mode,len(r),sum(x['refresh']for x in r),np.mean(ms),np.percentile(ms,[50,95]),collections.Counter(x.get('cause')for x in r))
 print('nodes',collections.Counter(n['source'] for x in r for n in x['nodes']))
