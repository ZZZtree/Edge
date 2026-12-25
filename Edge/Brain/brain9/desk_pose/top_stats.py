import json,numpy as np,sys
r=list(map(json.loads,open(sys.argv[1])))
for k in ['original','top','priority','adaptive']:
 a=[x[k] for x in r if x[k]]
 print(k,len(a),sum(z[0]<15 and z[1]<10 for z in a),np.mean([z[0] for z in a]),sum(bool(z[2]) for z in a))
