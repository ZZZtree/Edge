"""Validated streaming input for the standalone simulation runtime."""
import numpy as np
from motion.runtime import Reject

def execute_chunks(rt,source,revision,side='r',limits=(1.6,5.,40.)):
    """Finite 7-joint target series. Entire sequence preflight before first command."""
    if side not in ('l','r'):raise Reject('unknown arm')
    index=rt.ix(side)
    last=rt.command[index].copy()
    points=[last]
    for i,packet in enumerate(source):
        if packet.get('seq')!=i or packet.get('revision')!=revision or revision!=rt.revision:
            raise Reject('stale packet')
        if packet.get('dt')!=rt.dt:raise Reject('sample period')
        q=np.asarray(packet['q'],float)
        if q.ndim!=2 or q.shape[1]!=7 or len(q)<2 or not np.isfinite(q).all():raise Reject('invalid series')
        if np.max(abs(q[0]-last))>1e-8:raise Reject('discontinuity')
        points.extend(q[1:]);last=q[-1]
    if len(points)<2:raise Reject('empty stream')
    diff=np.vstack([points[0],points[0],points,points[-1],points[-1]])
    for lim in limits:
        diff=np.diff(diff,axis=0)/rt.dt
        if np.max(abs(diff))>lim+1e-6:raise Reject('derivative limit')
    path=np.tile(rt.command,(len(points)-1,1));path[:,index]=points[1:]
    if rt.a.check(path):raise Reject('invalid path')
    path=np.vstack([path,np.tile(path[-1],(250,1))])
    rt.preview(path)
    if revision!=rt.revision:raise Reject('version changed')
    rt.playback(path)
    if rt.tracking_error()>.03:raise Reject('tracking')
    return dict(samples=len(points)-1,sim_s=len(path)*rt.dt,tracking_rad=float(rt.tracking_error()))

