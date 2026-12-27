import numpy as np,json,os,joblib
from sklearn.neural_network import MLPClassifier,MLPRegressor
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline
from sklearn.compose import TransformedTargetRegressor
N=os.environ['N']+'/'
def net(x,y,cls=False):
 cfg=dict(hidden_layer_sizes=(24,12),activation='tanh',solver='lbfgs',max_iter=650,random_state=17,alpha=.35 if cls else .015)
 model=MLPClassifier(**cfg) if cls else TransformedTargetRegressor(regressor=MLPRegressor(**cfg),transformer=StandardScaler())
 return make_pipeline(StandardScaler(),model).fit(x,y)
def row(x,y,a,u,v,t):
 return [x,y,a,abs(a),u-x,v-y,abs(u-x),abs(v-y),t,abs(t),abs(t-a)]
def pair(f,frames,k):return f+frames[k-1][1]+frames[k][1]+[k]
if __name__=='__main__':
 import sys
 if sys.argv[1]=='vision':
  _,x,y=map(np.array,zip(*map(json.loads,open(N+'data'))))
  assert len(x)==400
  joblib.dump([net(x[:,:8],y[:,:2]),net(x,y[:,:2]),net(x,y[:,2])],N+'vis.pkl')
 else:
  samples=sum([list(map(json.loads,open(N+'train'+str(i)))) for i in range(3)],[])
  assert len(samples)==60
  samples+=sum([list(map(json.loads,open(N+"fault"+str(i)))) for i in range(3)],[])
  assert len(samples)==72
  score=[];success=[];track=[];xyz=[];lost=[]
  for i,y,f,act,frames,r in samples:
   score.append(row(*y,*act));success.append(int(r=='ok'))
   for k in (1,2):
    if k>=len(frames):continue
    track.append(pair(f,frames,k));xyz.append(frames[k][2]);lost.append(int(xyz[-1][2]<-160))
  print(len(samples),sum(success),len(track),sum(lost))
  joblib.dump([net(score,success,True),net(track,xyz),net(track,lost,True)],N+'aux.pkl')
