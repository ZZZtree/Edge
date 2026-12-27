from vision import *
from dualloop.color_perception import detect as baseline
def split(im,partial=False,columns=2):
    obs=detect(im,True)
    if all(len(obs[k])==(2 if k=='orange' else columns) for k in bounds):
        return obs if partial else pack(obs,columns)
    revised=None
    for k in ('blue','green'):
        if len(obs[k])>columns-2:continue
        strip=im[204:475]
        b=single(cv2.cvtColor(strip,cv2.COLOR_RGB2HSV),k)
        for x,y,w,h,a in cv2.connectedComponentsWithStats(b)[2][1:]:
            if not (52<=h<=85 and 55<w<150 and a>2200):continue
            diff=np.diff(strip[y:y+h,x:x+w].astype(np.float32),axis=0)
            score=np.median(np.linalg.norm(diff,axis=2),axis=1)
            j=int(score.argmax())
            if score[j]<60 or not .36*h<j<.62*h:continue
            if revised is None:revised=im.copy()
            revised[y+j+204,x:x+w]=0
    if revised is not None:
        new=detect(revised,True)
        for k in ('blue','green'):
            if len(obs[k])<len(new[k])==columns:obs[k]=new[k]
    return obs if partial else pack(obs,columns)
def pack(obs,cols):
    out={}
    for k,ls in obs.items():
        if len(ls)!=(2 if k=='orange' else cols):raise ValueError('incomplete '+k)
        for i,o in enumerate(sorted(ls,key=lambda o:o.x)):
            out['t'+str(i) if k=='orange' else 'p'+str(i)+str(int(k=='green'))]=o
    return out
