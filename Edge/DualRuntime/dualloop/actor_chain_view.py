"""RGB-only reacquisition near the previous commanded waypoint. No simulated poses."""
from .color_perception import F,Detection,mask,cv2,np
def recover(im,prior,dst):
    hue=prior['hue']
    n,labels,stats,_=cv2.connectedComponentsWithStats(mask(im,hue))
    choices=[]
    for i in range(1,n):
        if stats[i,4]<550:continue
        v,u=np.where(labels==i)
        r=np.clip(prior['diameter']/2,15,24)
        h=527.04-r
        t=(v-300)/F
        x=25.43+h*(1-t)/(1+t)
        y=(480-u)*np.sqrt(2)*h/(F*(1+t))-.1
        (a,b),dims,_=cv2.minAreaRect(np.column_stack([x,y]).astype('float32'))
        if np.hypot(a-dst[0],b-dst[1])>75 or not 55<max(dims)<215:continue
        choices.append(Detection(hue,a,b,prior['length'],prior['diameter'],float(v.mean())))
    return choices
