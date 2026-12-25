from pathlib import Path
s=Path('coarse.py').read_text()
s=s.replace("    mapping=[[names[i]] if i!=None else [] for i in layout]","    mapping=[]")
s=s.replace("        plan=ask('plan'", """        from PIL import Image
        import numpy as np
        frame=np.asarray(Image.open(root/'0.jpg')).astype(float)
        for x in [178,326,474,622]:
            a,b,c=frame[316:413,x-40:x+40].transpose(2,0,1)
            votes=[np.sum((v>70)&(v>1.75*w)&(v>1.55*u)) for v,w,u in [(a,b,c),(c,b,a),(b,a,c)]]
            mapping.append([names[int(np.argmax(votes))]] if max(votes)>800 else [])
        (root/'colors.json').write_text(json.dumps(mapping))
        plan=ask('plan'""")
s=s.replace("fl.startswith('pair')","True")
s=s[:s.index('    for fl in sys.argv')]+"""    for fl,i,layout in [('eye0',0,(None,2,0,1)),('eye1',1,(2,1,0,None)),('eye2',2,(None,0,2,1)),('flip',1,(2,0,1,None)),('slide',1,(None,2,1,0))]:
        execute(fl,layout,goals[i],True)
"""
Path('eyes.py').write_text(s)
