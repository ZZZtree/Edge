"""Summarize paired perception and execution separately."""
from pathlib import Path
import json,csv,numpy as np
base=Path(__file__).parent/'dual_data'
def report():
    with (base/'shape.csv').open('w') as f:
        out=csv.writer(f)
        out.writerow('batch seed camera_count pitch side size_length_error size_width_error height_error axis_error mean_section_error perception_ms center_ok first_ok final_ok failure'.split())
        for batch in ('shape2','shape3'):
            rows=list(map(json.loads,(base/batch/'rows.jsonl').read_text().splitlines()))
            print(batch,len(rows))
            for count in ('1','2','3'):
                samples=[];ms=[]
                for r in rows:
                    m=r['metrics'][count]
                    e=r['execution']
                    trial=e.get('profile',{})
                    first=trial.get('attempts',[trial])[0].get('ok')
                    if 'errors' not in m:continue
                    ms.append(m['ms'])
                    for side,obj in zip('lr',m['errors']):
                        a=obj['absolute']+[obj['angle'],np.mean(obj['local'])]
                        samples.append(a)
                        out.writerow([batch,r['seed'],count,r['angle'],side,*a,m['ms'],e.get('center',{}).get('ok') if count=='3' else '',first if count=='3' else '',trial.get('ok') if count=='3' else '',trial.get('reason','') if count=='3' else ''])
                print(count,len(samples),np.mean(samples,axis=0).round(2),np.round(np.median(ms),1))
            for r in rows:
                trial=r['execution'].get('profile',{})
                print(r['seed'],r['execution'].get('center',{}).get('ok'),trial.get('ok'),[a.get('error','ok') for a in trial.get('attempts',[])])
if __name__=='__main__':report()
