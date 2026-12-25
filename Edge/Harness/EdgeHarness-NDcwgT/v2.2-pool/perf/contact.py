from cleanup import Room,np
def fast_touch(self,i):
    if not hasattr(self,'_side'):
        names=[self.m.body(int(b)).name for b in self.m.geom_bodyid]
        self._side=np.array([1 if n.startswith('l_') else 2 if n.startswith('r_') else 0 for n in names],dtype=np.uint8)
    g=self.d.contact.geom
    target=self.cargo[i]
    values=self._side[g[(g==target).any(axis=1)]]
    return {s for k,s in ((1,'l'),(2,'r')) if (values==k).any()}
Room.touch=fast_touch
