from task_evaluator import *
from types import SimpleNamespace
from sklearn.neural_network import MLPClassifier
C=Path(os.environ['C'])
def sample(seed,mode):
 d=C/(mode+str(seed));a=json.loads((d/'result.json').read_text())
 ref=SimpleNamespace(**a['obs']['p00'])
 ims=[[cv2.imread(str(d/('p00_'+s+str(j)+'.png')))[:,:,::-1].copy() for j in range(3)] for s in ['lift','carry','done']]
 lab={e['label']:e['truth']['p00'] for e in a['events']}
 y='placed' if np.linalg.norm(np.subtract(lab['p00_done'][:2],[435,545]))<=45 else 'drop' if lab['p00_lift'][2]-lab['initial'][2]>50 else 'miss'
 return ref,ims,y
def dataset(seeds):
 for seed in seeds:
  for mode in ('clean','miss','drop'):
   ref,ims,y=sample(seed,mode)
   x=sum([features(v,ref,435) for v in ims],[])
   yield x,y,seed
if __name__=='__main__':
 data=list(dataset([42,87,204,52]))
 X,y,_=zip(*data)
 net=MLPClassifier(hidden_layer_sizes=(8,),activation='tanh',solver='lbfgs',alpha=.02,max_iter=500,random_state=23).fit(X,y)
 print('train',net.score(X,y),len(X))
 for x,y,s in data[:3]:print(y,np.round(x,2))
 w=dict(a=net.coefs_[0].tolist(),b=net.intercepts_[0].tolist(),c=net.coefs_[1].tolist(),d=net.intercepts_[1].tolist(),classes=net.classes_.tolist())
 (C/'weights.json').write_text(json.dumps(w))
