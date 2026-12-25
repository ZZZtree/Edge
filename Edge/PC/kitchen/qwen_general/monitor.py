"""Shadow mode. Only inspect pre-action telemetry. Never correct the model or drive a robot."""
import json
def monitor(state,answer):
    contacts=state['contacts']
    hand=None
    if state['hands']=='open' and not contacts:hand='empty'
    if state['hands']=='closed' and len(contacts)==1:
        color,n=next(iter(contacts.items()))
        if n==2:hand=color
    flags=[]
    if hand is None:flags.append('uncertain_contact')
    elif answer['holding']!=hand:flags.append('hand_conflict')
    if (answer['next']=='done')!=answer['satisfied']:flags.append('completion_conflict')
    if answer['satisfied'] and hand not in (None,'empty'):flags.append('still_holding')
    return hand,flags
if __name__=='__main__':
    from score import steps,read,write
    rows=[]
    for x in steps:
        msg=read(x['run']+'/'+x['step']+'.json')['input']
        state=json.JSONDecoder().raw_decode(msg.split(' Robot: ')[1])[0]
        h,flags=monitor(state,x)
        rows.append(dict(run=x['run'],step=x['step'],sensor=h,model=x['holding'],flags=' '.join(flags),verified=h==x['true_hand']))
    write('alerts.csv',rows)
    for k in ['case','opt']:
        a=[r for r in rows if r['run'].startswith(k)]
        print(k,len(a),sum(r['verified'] for r in a),sum('hand_conflict' in r['flags'] for r in a))
