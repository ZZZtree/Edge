"""Rigid shape sorting on a calibrated table. No visual class prediction."""
from pantry import setup, Kitchen, ET, vec, mj, np, SLOTS
from contact import fast_touch
from collections import deque
import os
# A cylinder, a carton, and an asymmetric clipped-corner package.
POLY=[(.095,.038),(.052,.08),(-.074,.08),(-.095,.059),(-.095,-.05),(-.065,-.08),(.061,-.08),(.095,-.046)]
def build(xml,w,table,template,layout):
    setup(xml,w,table,template,layout)
    for i in (0,2):
        body=w.find(f"body[@name='box{i}']")
        g=body.find('geom')
        for extra in body.findall('geom')[1:]:body.remove(extra)
        if i==0:g.attrib.update(type='cylinder',condim='4',friction='1 .004 .0001',size='.081 .080')
        else:
            ET.SubElement(xml.find('asset'),'mesh',name='clipped',vertex=vec([a for z in (-.08,.08) for x,y in POLY for a in (x,y,z)]))
            del g.attrib['size']
            g.attrib.update(type='mesh',mesh='clipped')
class Mixed(Kitchen):
    touch=fast_touch
    def __init__(self,layout):
        super().__init__(layout,build=build)
        kinds={int(mj.mjtGeom.mjGEOM_CYLINDER):0,int(mj.mjtGeom.mjGEOM_BOX):1,int(mj.mjtGeom.mjGEOM_MESH):2}
        self.dest=tuple(kinds[int(self.m.geom_type[g])] for g in self.cargo)
        if sorted(self.dest)!=[0,1,2]:raise ValueError("need exactly one item per supported class")
def sortplan(state,dest):
    # No stacking for shapes. Search through moves into the single free area.
    target=tuple((dest.index(i),) for i in range(3))+((),)
    q=deque([(state,[])]);seen={state}
    while q:
        cur,path=q.popleft()
        if cur==target:return path,len(seen)
        b=cur.index(())
        for a,s in enumerate(cur):
            if len(s)!=1:continue
            nxt=list(cur);nxt[a],nxt[b]=(),s
            nxt=tuple(nxt)
            if nxt not in seen:
                seen.add(nxt);q.append((nxt,path+[(s[0],a,b)]))
    raise ValueError('no sort plan')

