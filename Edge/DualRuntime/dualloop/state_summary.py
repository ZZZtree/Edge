from .state_report import *
def export():
    benchmark()
    facts=lines('facts')
    assert len(facts)==95
    save('fact_results',[{k:x[k] for k in ['kind','held','text','ref','code','answer','ms']} for x in facts])
    rows=[]
    for p in sorted(base.glob('fault_*.json')):
        r=read(p);exp={'unchanged':'A','unrelated':'A','shift':'B','missing':'C','late':'C','lost':'D'}[r['event']]
        if r['gate']!=exp:print('gate mismatch',p.name,r['gate'],exp,r['q']['ms'])
        rows.append(dict(seed=r['seed'],event=r['event'],delta_mm=r['delta'],expected=exp,decision=r['q']['answer'],gate=r['gate'],ms=r['q']['ms'],**r['results']))
    if rows:save('faults',rows)
    print('events',len(rows),Counter((x['event'],x['decision'],x['reuse'],x['manager']) for x in rows))
    print('matches',sum(x['expected']==x['decision'] for x in rows))
    assert len(list(base.glob('live_*.json')))==8
    if 'final' in sys.argv:assert len(rows)==18
if __name__=='__main__':export()
