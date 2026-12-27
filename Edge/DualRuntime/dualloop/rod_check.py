"""Check the stored state transitions independently of the controller."""
import json,sys
from pathlib import Path
def audit(path):
    r=json.loads((path/'result.json').read_text())
    events=r['events']
    labels=[e['event'] for e in events if 'event' in e]
    if 'begin_release' in labels:
        assert labels.index('both_verified')<labels.index('begin_release')
    if r['miss']:
        assert not r['ok'] and r['error']=='both_verified' and 'begin_release' not in labels
        assert r['pose'][2][0]==3 and r['pose'][1]>55
    if r['ok']:
        sequence=['left_only','presented','both_verified','begin_release','right_only','carried']
        assert [e for e in labels if e in sequence]==sequence
        pos={e['event']:e['pose'] for e in events if 'pose' in e}
        assert pos['lift_pose'][2]==[3,0]
        assert pos['receive_pose'][2]==[3,3]
        assert pos['release_pose'][2]==pos['carry_pose'][2]==[0,3]
        assert pos['release_pose'][0][1]-pos['carry_pose'][0][1]>40
    print(path.name,'blocked' if r['miss'] else r.get('error','pass'),r['sim_s'],r['pose'])
if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    for s in sys.argv[1:]:audit(Path(s))
