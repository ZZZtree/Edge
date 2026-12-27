"""No physics imports or feedback. Input: stage and three RGBD frames."""
from .sight import Sight
class VisualGate:
    def __init__(self,strict=False,stationary_only=False):
        self.strict=strict
        self.stationary_only=stationary_only
        self.camera=Sight()
        self.hist={}
    def observe(self,stage,views):
        eye=self.camera
        if stage=='open':eye.open=views
        a=eye.read(views)
        self.hist[stage]=a
        if 'top' not in a:return 'UNKNOWN'
        z=a['top']
        if stage=='table':return 'READY'
        if 'top' not in self.hist.get('table',{}):return 'UNKNOWN'
        if self.strict and not (self.stationary_only and stage=='carry') and stage in ('alone','precarry','carry') and z<self.hist.get('back',{}).get('top',float('inf'))-9:return 'UNVERIFIED'
        if stage in ('placed','settled'):
            if abs(z-self.hist['table']['top'])>14 or abs(a['xyz'][1][1]+60)>40:return 'UNVERIFIED'
            if stage=='settled' and abs(a['xyz'][1][1]-self.hist['placed']['xyz'][1][1])>5:return 'UNVERIFIED'
            return 'TRACKED'
        if stage=='lower':
            return 'TRACKED' if 10<z-self.hist['table']['top']<95 else 'UNVERIFIED'
        if z-self.hist['table']['top']<48:return 'LOST'
        if stage=='grip' and any(not v[1].any() for v in views[1:]):return 'UNKNOWN'
        if stage=='back':
            if any('top' not in self.hist.get(k,{}) for k in ('open','grip','probe')):return 'UNKNOWN'
            g=self.hist['grip'];p=self.hist['probe']
            # Reversible motion at the middle of the rod plus optical change at receiver.
            if g['rw']<(6000 if self.strict else 3000) or p['top']-g['top']<2 or p['top']-z<2 or abs(g['top']-z)>5:return 'UNVERIFIED'
            return 'TRANSFER_CANDIDATE'
        if stage=='carry':
            if 'xyz' not in self.hist.get('alone',{}):return 'UNKNOWN'
            if self.hist['alone']['xyz'][1][1]-a['xyz'][1][1]<20:return 'UNVERIFIED'
        return 'TRACKED'
