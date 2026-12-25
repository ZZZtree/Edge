from free import *
cfg=c.spec(1)
cfg.update(novel=True,polygon=json.loads(Path('v23/custom.json').read_text()))
r=Free(cfg)
for xy in ((.8,0),(.54,-.43),(.55,-.84),(math.nan,.03)):
    try:Transfer(r,2,0,xy)
    except ValueError:pass
    else:raise AssertionError(xy)
print('4 forbidden placements rejected')
with tempfile.TemporaryDirectory() as d,socket.socket(socket.AF_UNIX,socket.SOCK_DGRAM) as rx,socket.socket(socket.AF_UNIX,socket.SOCK_DGRAM) as tx:
    r.feed=rx
    rx.setblocking(False)
    path=d+'/hazard.sock'
    rx.bind(path)
    a=Transfer(r,2,0)
    for tick in range(1,2401):
        if tick==1140:tx.sendto(b'.59 -.72',path)
        if tick==1180:tx.sendto(b'1.50 -.72',path)
        a.tick()
    print(a.result())
    assert a.result()['ok'] and a.wait==40 and a.hits==0
    tx.sendto(b'.59 -.72',path)
    a.i=1080
    r.goal[0]=a.src  # rewind the corridor origin along with the test clock
    a.wait=90
    try:a.tick()
    except RuntimeError as err:assert 'blocked corridor' in str(err)
    else:raise AssertionError('timeout not enforced')
    print('persistent blockage stopped')
