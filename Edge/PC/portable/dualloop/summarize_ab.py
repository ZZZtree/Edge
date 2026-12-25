"""Stand-alone analysis of PC ablation and Orin pairs. No MuJoCo dependency."""
from pathlib import Path
from collections import Counter
from statistics import mean
import json,csv
p=Path(__file__).resolve().parent
def load(n):
    return [json.loads(x) for x in (p/(n+'.jsonl')).read_text('utf8').splitlines()]
def dump(name,rows):
    with (p/(name+'.csv')).open('w',newline='',encoding='utf-8-sig') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
def count(r):
    return len(r['trace'])+len(r.get('previous',{}).get('trace',[]))
def pc():
    pairs=list(zip(load('probe24'),load('equal24')))
    assert len(pairs)==24
    if (p/'validate24.jsonl').exists():
        pairs+=[(v['one'],v['compare']) for v in load('validate24')]
    rows=[]
    for x,y in pairs:
        assert x['seed']==y['seed'] and x['plan']==y['plan']
        r,s=x['result'],y['result']
        assert r['head_forward']==s['head_forward']==[.7071,0,-.7071]
        base=r.get('previous',r)
        assert len(base['trace'])<=7 and count(s)<=7
        rows.append(dict(seed=x['seed'],task=x['order'],goal=x['goal'],hand=x['plan'][2],
              first=int(base['ok'] and len(base['trace'])==1),original=int(base['ok']),
              early=int(s['ok']),extended=int(r['ok']),swapped=int('previous' in r),
              n_original=len(base['trace']),n_early=count(s),n_extended=count(r),
              head_pixels=base.get('obs',{}).get('pixels',[None]*3)[2],
              failures='|'.join(t['reason'] for t in base['trace'])))
    assert len(set(r['seed'] for r in rows))==len(rows)
    if (p/'vertical48.jsonl').exists():
        vert=load('vertical48')
        if len(vert)==len(rows):
            for row,v in zip(rows,vert):
                assert row['seed']==v['seed'] and row['task']==v['order']
                row['vertical']=int(v['result']['ok'])
                row['vertical_pixels']=v['result'].get('obs',{}).get('pixels',[None]*3)[2]
            print('vertical vs forward',sum(x['vertical'] for x in rows),Counter(x['vertical']-x['original'] for x in rows),sum(bool(x['vertical_pixels']) for x in rows))
    dump('pc_results',rows)
    for group in [rows[:24],rows[24:],rows]+[[r for r in rows if r['goal']==goal] for goal in '持右盒盘']:
        if group:print(len(group),group[0]['goal'],{k:sum(r[k] for r in group) for k in ('first','original','early','extended','swapped','n_original','n_early','n_extended')})
    print('early gains/losses',Counter(r['early']-r['original'] for r in rows))
    print('recovered',[r['seed'] for r in rows if r['extended']>r['original']])
    print('head zero',sum(r['head_pixels']==0 for r in rows))
def orin():
    rows=[]
    pairs=[]
    for k in range(4):
        files=[p/f'ab12_{k}_{mode}.json' for mode in ('serial','async')]
        if not all(f.exists() for f in files):break
        pair=dict(batch=k)
        for f,mode in zip(files,('serial','async')):
            d=json.loads(f.read_text('utf8'))
            assert d['model'] and d['head']=='forward45' and d['serial']==(mode=='serial')
            pair[mode]=d['seconds']
            prev=None
            wait=0
            for r in d['rows']:
                events=[e for e in d['events'] if e['id']==r['id']]
                def selected(key):return [e for e in events if e['event']==key]
                order=events[0]['order']
                plans=[e['raw'] for e in selected('plan')]
                ready=selected('ready')
                if prev is not None and ready:wait+=max(0,ready[0]['ms']-prev)
                prev=events[-1]['ms']
                result=r.get('result',{})
                if result:assert result['head_forward']==[.7071,0,-.7071]
                rows.append(dict(batch=k,mode=mode,seed=order['seed'],task=order['text'],first=plans[0] if plans else '',first_valid=int(bool(ready) and len(plans)==1),valid=int(bool(ready)),code=plans[-1] if ready else '',reconsider='|'.join(t['raw'] for t in selected('reconsider')),replaced=len(selected('replace_grip')),status=r['status'],stage=result.get('stage'),trials=count(result) if result else 0,head_pixels=result.get('obs',{}).get('pixels',[None]*3)[2],reasons='|'.join('audit_failed' if t['reason']=='ok' and not t['audit'] else t['reason'] for t in result.get('trace',[]))))
            pair[mode+'_wait_ms']=round(wait,2)
        pair['reduction_pct']=round(100*(1-pair['async']/pair['serial']),2)
        pairs.append(pair)
    if not rows:return
    for mode in ('serial','async'):
        group=[r for r in rows if r['mode']==mode]
        print(mode,round(sum(b[mode] for b in pairs),3),sum(b[mode+'_wait_ms'] for b in pairs),Counter(r['status'] for r in group),{key:sum(r[key] for r in group) for key in ('first_valid','valid','replaced','trials')},Counter(r['reconsider'] for r in group),[r['seed'] for r in group if r['status']=='done'])
    for seed in set(r['seed'] for r in rows):
        a,b=[r for r in rows if r['seed']==seed]
        assert a['task']==b['task']
        if (a['code'],a['status'])!=(b['code'],b['status']):print('changed',seed)
    print('head zero',sum(r['head_pixels']==0 for r in rows))
    print(pairs)
    dump('orin_results',rows)
    dump('timing',pairs)
if __name__=='__main__':
    pc()
    orin()
