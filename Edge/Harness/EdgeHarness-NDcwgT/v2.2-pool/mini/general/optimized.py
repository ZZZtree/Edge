import time,sys,urllib.request,json,base64
from pathlib import Path
from skills import Robot,names
prefix="""You are a tabletop robot. Columns 1,2,3,4 are left to right, ignore the outlines of the pads. Read the goal and decide which objects must move, in what order and where they belong. Do not disturb unrelated objects.
Only two hand skills exist: pick_N acquires the top object at column N and holds it at travel height. put_N deposits the held object at column N on whatever surface is there, opens hands and retreats. Never pick while holding, never put when empty. done means the requested scene is achieved and hands empty. stop means impossible.
PLAN: select minimal operations, ending with done. JUDGE: classify current hand state (empty or color held) and whether the goal is already achieved, then use the latest camera, gripper and prior results to choose a single next operation. Do not repeat completed operations."""
tools=[op+str(i) for op in ['pick_','put_'] for i in range(1,5)]+['done','stop']
def call(op):
    if op.startswith('pick') and s.held is not None:return 'blocked: hands busy'
    if op.startswith('put') and s.held is None:return 'blocked: nothing held'
    for action in ['goto_'+op[-1],'down','close' if op.startswith('pick') else 'open','up']:
        status=s.tool(action)
        if status!='ok':return status
    return 'ok'
def ask(tag,img,plan=None,history=None):
    mode='PLAN' if plan is None else 'JUDGE'
    msg=mode+' Goal: '+goal+' Robot: '+json.dumps(s.status())
    if assist:
        msg+=' Object locations (column, bottom to top): '+json.dumps({str(i+1):v for i,v in enumerate(mapping)})
    if plan is None:fields={'plan':{'type':'array','items':{'type':'string','enum':tools},'minItems':1,'maxItems':18}}
    else:
        fields={'holding':{'type':'string','enum':['empty','blue','green','red']},'satisfied':{'type':'boolean'},'next':{'type':'string','enum':tools}}
        msg+=' Draft: '+json.dumps(plan)+' Actual attempts: '+json.dumps(history)
    schema={'type':'object','properties':fields,'required':list(fields),'additionalProperties':False}
    data={'messages':[{'role':'system','content':prefix},{'role':'user','content':[{'type':'text','text':msg},{'type':'image_url','image_url':{'url':'data:image/jpeg;base64,'+base64.b64encode(img.read_bytes()).decode()}}]}],
      'temperature':0,'seed':66,'max_tokens':180,'chat_template_kwargs':{'enable_thinking':False},'response_format':{'type':'json_schema','json_schema':{'name':'robot','strict':True,'schema':schema}}}
    if plan is not None:
        from fast import infer
        src=root/(tag+'.json')
        info=dict(input=msg,image=img.name,schema=schema)
        src.write_text(json.dumps(info,ensure_ascii=False))
        result=infer(src,prefix,guard=s.status())
        info.update(result)
        src.write_text(json.dumps(info,indent=2,ensure_ascii=False))
        print(tag,result['seconds'],result['answer'],flush=True)
        return result['answer']
    req=urllib.request.Request('http://127.0.0.1:18754/v1/chat/completions',data=json.dumps(data).encode(),headers={'Content-Type':'application/json','Authorization':'Bearer '+Path('/dev/shm/ehmini/key').read_text().strip()})
    start=time.monotonic()
    try:
        with urllib.request.urlopen(req,timeout=100) as f:raw=json.load(f)
    except urllib.error.HTTPError as e:print(e.read()[:500]);raise
    elapsed=round(time.monotonic()-start,3)
    (root/(tag+'.json')).write_text(json.dumps(dict(seconds=elapsed,image=img.name,input=msg,schema=schema,response=raw),ensure_ascii=False,indent=2))
    answer=json.loads(raw['choices'][0]['message']['content'])
    print(tag,elapsed,answer,flush=True)
    return answer
def execute(folder,layout,text,extra,drop):
    global root,goal,s,assist,mapping
    root=Path('mini/general')/folder
    root.mkdir()
    goal=text
    assist=extra
    s=Robot(layout)
    mapping=[]
    history=[]
    try:
        s.frame(root/'0.jpg')
        from PIL import Image
        import numpy as np
        frame=np.asarray(Image.open(root/'0.jpg')).astype(float)
        for x in [178,326,474,622]:
            a,b,c=frame[316:413,x-40:x+40].transpose(2,0,1)
            votes=[np.sum((v>70)&(v>1.75*w)&(v>1.55*u)) for v,w,u in [(a,b,c),(c,b,a),(b,a,c)]]
            mapping.append([names[int(np.argmax(votes))]] if max(votes)>800 else [])
        (root/'colors.json').write_text(json.dumps(mapping))
        plan=ask('plan',root/'0.jpg')['plan']
        for i in range(5):
            actual=[s.r.xyz(k).tolist() for k in range(3)]
            (root/f'truth{i}.json').write_text(json.dumps(dict(xyz=actual,contact=[len(s.r.touch(k)) for k in range(3)],pose=s.pose)))
            op=ask('j'+str(i),root/f'{i}.jpg',plan,history)['next']
            if op in ['done','stop']:break
            before=s.held
            if drop and op.startswith('pick_'):
                result='no motion: controller did not acknowledge command'
                drop=False
            else:result=call(op)
            history.append([op,result])
            if before!=s.held and result=='ok':
                if before is None:mapping[s.col-1].remove(names[s.held])
                else:mapping[s.col-1].append(names[before])
            s.frame(root/f'{i+1}.jpg')
            if result.startswith('fault') or history[-3:]==[[op,result]]*3:break
        obs=s.observe_end()
        s.frame(root/'final.jpg')
        record=dict(goal=text,initial=layout,assist=extra,draft=plan,actions=history,last=op,end=obs,status=s.status())
        print(folder,record,flush=True)
        (root/'result.json').write_text(json.dumps(record,indent=2,ensure_ascii=False))
    finally:s.cam.close()
