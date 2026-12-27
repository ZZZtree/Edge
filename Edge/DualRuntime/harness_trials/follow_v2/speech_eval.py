from voice import Synth
from eh import Native
n=Native()
try:
    a=Synth()
    for speed in (125,165,190):
        a.lib.espeak_SetParameter(1,speed,0)
        for text in ['开始跟随','暂停','停止','继续','快一点','慢一点','状态','靠近一点','远一点','协作演示']:
            b=a.pcm('小助手，'+text)
            val=''.join(n.audio(b[k:k+1280]) for k in range(0,len(b),1280))+n.audio(b'')
            print('S',speed,text,val)
finally:n.close()
