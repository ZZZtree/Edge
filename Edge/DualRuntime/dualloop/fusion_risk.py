"""Shadow reject analysis only. Selection threshold from validation feasible examples."""
import json,sys,numpy as np
from pathlib import Path
from .fusion_features import Ranker
base=Path(__file__).parent/'dual_data'
def risk(path):
    net=Ranker(path)
    splits=json.loads((path/'summary.json').read_text())['splits']
    def features(s):
        r=json.loads((base/'fusion_v1'/f'{s}.json').read_text())
        order,score,fail=net.predict(r['obs'],r['actions'])
        return [r['obs']['diameter'],score.max(),max(a['ok'] for a in r['results'])]
    val=np.array([features(i) for i in splits['val']])
    test=np.array([features(i) for i in splits['test']])
    data={}
    for col,name in enumerate(['diameter','fusion_logit']):
        cut=float(val[val[:,2]>0,col].min())
        rejected=test[:,col]<cut
        pos=test[test[:,2]>0,col];neg=test[test[:,2]==0,col]
        data[name]=dict(threshold=cut,auc=float(((pos[:,None]>neg)+.5*(pos[:,None]==neg)).mean()),
                        no_plan=int(len(neg)),caught=int(np.sum(rejected&(test[:,2]==0))),
                        feasible=int(len(pos)),false_reject=int(np.sum(rejected&(test[:,2]>0))))
    (path/'risk.json').write_text(json.dumps(data,indent=2))
    print(path.name,data)
if __name__=='__main__':
    for p in sys.argv[1:]:risk(base/p)
