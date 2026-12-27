from models import *
_,x,y=map(np.array,zip(*map(json.loads,open(N+'data'))))
joblib.dump(net(x[:,:8],y[:,2]),N+'headangle.pkl')
