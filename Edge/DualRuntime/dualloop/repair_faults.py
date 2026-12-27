from .rgb_table import run
from .tidy import DATA
import sys,json
base=DATA/sys.argv[1]
base.mkdir()
for mode,fault in [('off','skip_one'),('full','skip_one'),('full','black')]:
    r=run(base/(mode+fault),8204,15,'full',fault=fault,recovery=mode)
    labels=[e['label'] for e in r['events']]
    if fault=='black':
        assert 'missing RGB' in r['error'] and 't0_alone' not in labels
    elif mode=='off':
        assert 'missing at destination' in r['error'] and 'p10_approach' not in labels
    else:
        assert labels.index('p00_done')<labels.index('p00_fixdone')<labels.index('p10_approach')
        assert r['scores']['p00'][1] and r['scores']['p01'][1]
    print('PASS',mode,fault,r['repairs'],flush=True)
