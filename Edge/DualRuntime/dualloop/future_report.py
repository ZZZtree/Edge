from .future_audit import *
def validate():
    report()
    p=base/'future_zone_v1'
    data=list(csv.DictReader((p/'paired.csv').open()))
    assert len(data)==16*3*8
    solo={int(f.stem):json.loads(f.read_text()) for f in (base/'future_solo_v1').glob('17*.json')}
    assert len(solo)==16 and len(read('future_grip_v1'))==12
    zones={d['seed']:d for d in read('future_zone_v1')}
    for r in data:
        seed=int(r['seed']);side=int(r['side']);z=zones[seed]
        r['solo_green']='|'.join(solo[seed][str(side)])
        r['solo_center']=int(z['visible'] and z['first']['0']['ok'])
        r['eligible']=int(r['solo_center'] and 'ok' in solo[seed][str(side)])
        r['orange_shape']='rod' if seed%2 else 'box'
        if z['visible']:
            r['green_target']=str(z['plans'][str(side)]['nodes'][1]['dst'])
            r['orange_center']=str(z['plans'][str(side)]['nodes'][0]['dst'])
            r['preferred_dx']=30*z['plans'][str(side)]['order'][0]
        else:r.update(green_target='',orange_center='',preferred_dx='')
        if r['policy'] in ('plain_safe','back_safe','wrong_safe'):
            assert int(r['first'])==int(z['visible'] and any(x['ok'] for x in z['first'].values()))
    save('future_zone_v1',data)
    for title,keep in [('solo pass',lambda r:r['eligible']),('orange rod',lambda r:r['orange_shape']=='rod'),('orange box',lambda r:r['orange_shape']=='box'),('second half',lambda r:int(r['seed'])>=17108)]:
        v=[r for r in data if keep(r) and int(r['side'])]
        print(title,len(v)//8,[sum(int(r['success']) for r in v if r['policy']==m) for m in ['plain_safe','back_safe','wrong_safe']])
    for m in ['plain_safe','back_safe','wrong_safe']:
        v=[r for r in data if r['policy']==m and int(r['side'])]
        print(m,Counter(r['reason'] for r in v))
    print('direction changes',sum(d['visible'] and d['plans']['1']['order'][0]!=d['plans']['-1']['order'][0] for d in zones.values()))
    print('executed changes',sum(len(set(r['offset'] for r in data if r['policy']=='back_safe' and int(r['seed'])==s and int(r['side']) and int(r['first'])))==2 for s in zones))
    print('grip visibility',sum(d['visible'] for d in read('future_grip_v1')))
if __name__=='__main__':validate()
