"""Read saved records without the robot or inference environment."""
from pathlib import Path
import json
P=Path(__file__).parent
def read(n):
    return json.loads((P/(n+'.json')).read_text('utf8'))
def summarize(d):
    events=d["events"]
    prev=None
    wait=0
    accepted=[]
    orders=[]
    for r in d["rows"]:
        e=[x for x in events if x["id"]==r["id"]]
        orders.append(e[0]["order"])
        ready=next(x['ms'] for x in e if x["event"]=="ready")
        if prev is not None:wait+=max(0,ready-prev)
        prev=e[-1]['ms']
        accepted.append([x["code"] for x in e if x["event"]=="plan"][-1])
    return dict(orders=orders,accepted=accepted,seconds=d['seconds'],exposed_plan_ms=round(wait,2),
                statuses=[x['status'] for x in d['rows']])
def paired(name):
    s,a=[summarize(read(name+k)) for k in ('_serial','')]
    assert s['orders']==a['orders']
    return dict(serial=s,overlap=a,matching_plans=s['accepted']==a['accepted'],
                reduction_pct=round(100*(1-a['seconds']/s['seconds']),2))
if __name__=='__main__':
    results={k:paired(k) for k in ('orin','tilt','reverse') if (P/(k+'_serial.json')).exists()}
    for n,r in results.items():
        print(n,r['reduction_pct'],r['matching_plans'],[(r[k]['seconds'],r[k]['exposed_plan_ms'],r[k]['statuses']) for k in ('serial','overlap')])
    (P/'summary.json').write_text(json.dumps(results,indent=2,ensure_ascii=False),'utf8')
