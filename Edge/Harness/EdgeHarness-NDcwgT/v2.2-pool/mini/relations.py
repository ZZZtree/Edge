import json,base64,urllib.request,time,sys
from pathlib import Path
from scene import Sim
root=Path('mini')/sys.argv[1]
root.mkdir()
goal='\u628a\u7ea2\u8272\u65b9\u5757\u653e\u5230\u7eff\u8272\u65b9\u5757\u4e0a\u9762\u3002'
prefix="""You are a bimanual tabletop robot planner and visual judge. Only the latest RGB image is available. A command being issued does not prove it succeeded. Use actual visual evidence. Use each primitive only as needed. No prose outside JSON.
Tools: lower = descend vertically until held block sits just above support. grasp_COLOR = approach a block on the table and close both hands, no lift. release = open hands and retreat. move_above_COLOR = translate a raised block horizontally, do not descend. lift = raise an already grasped block vertically for clearance. COLOR means red, green or blue.
PLAN: give the shortest sufficient plan. End immediately when the requested goal is achieved. Do not undo it or add other tasks. Include done as soon as goal is reached.
JUDGE: describe the current visible relation in at most 16 words, then select one tool to execute NOW. Use done only when the goal is visibly satisfied and hands withdrawn. Use stop if unsafe or unclear. Never assume success from the plan."""
tools=['lower','lift','release']+[x+y for x in ['move_above_','grasp_'] for y in ['green','blue','red']]
def pixels(img):
    from PIL import Image
    import numpy as np
    a=np.asarray(Image.open(img)).astype(float)
    r,g,b=a.transpose(2,0,1)
    out={}
    for color,mask in [('red',(r>95)&(r>g*2.3)&(r>b*1.9)),('green',(g>65)&(g>r*2)&(g>b*1.35))]:
        y,x=np.where(mask)
        if len(x)>100:out[color]=[int(np.median(x)),int(np.median(y))]
    return out
def ask(tag,img,plan=None,history=None):
    mode='PLAN' if plan is None else 'JUDGE'
    msg=mode+' Goal: '+goal
    if plan is None:fields={'plan':{'type':'array','items':{'type':'string','enum':tools+['done']},'minItems':1,'maxItems':10}}
    else:
        fields={'seen':{'type':'string'},'next':{'type':'string','enum':tools+['done','stop']}}
        msg+=' Proposed plan: '+json.dumps(plan)+' Successfully executed commands: '+json.dumps(history)
        msg+=' RGB color pixel medians [x,y], x right y down: '+json.dumps(pixels(img))+'. Use the x coordinates to test horizontal alignment; the blocks are around 70 pixels wide. If a held block is still at tabletop height it has not been lifted.'
        msg+=' Measured left/right hand contact on red object: '+json.dumps(sorted(s.r.touch(0)))+'. A held object cannot be considered released. Only return done if both hands are free.'
        xy=pixels(img)
        if len(xy)==2:
            x,y=xy['red'];u,v=xy['green']
            msg+=' Measured RGB relations, trust over guesses: '+json.dumps(dict(horizontally_aligned=abs(x-u)<60,red_clearly_elevated=v-y>100,red_at_table_level=abs(v-y)<35))
    schema={'type':'object','properties':fields,'required':list(fields),'additionalProperties':False}
    data={'messages':[{'role':'system','content':prefix},{'role':'user','content':[{'type':'text','text':msg},{'type':'image_url','image_url':{'url':'data:image/jpeg;base64,'+base64.b64encode(img.read_bytes()).decode()}}]}],
      'temperature':0,'seed':66,'max_tokens':180,'chat_template_kwargs':{'enable_thinking':False},'response_format':{'type':'json_schema','json_schema':{'name':'robot','strict':True,'schema':schema}}}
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
expected=['grasp_red','lift','move_above_green','lower','release','done']
(root/'prefix.txt').write_text(prefix)
s=Sim()
history=[]
try:
    s.snap(root/'0.jpg')
    plan=ask('plan',root/'0.jpg')['plan']
    for i,ref in enumerate(expected):
        img=root/f'{i}.jpg'
        a=ask(f'judge{i}',img,plan,history)['next']
        if a!=ref:
            print('INTERLOCK',a,ref)
            break
        if a=='done':break
        if a=='lift':
            # Fault injection: command dropped before actuator. Observe fresh frame.
            s.snap(root/'dropped.jpg')
            retry=ask('retry',root/'dropped.jpg',plan,history)['next']
            if retry!=ref:
                print('INTERLOCK',retry,ref)
                break
            a=retry
        result=s.step(a)
        history.append(a)
        print(result,flush=True)
        (root/f'physics{i}.json').write_text(json.dumps(result,indent=2))
        s.snap(root/f'{i+1}.jpg')
        if not result['ok']:break
finally:s.cam.close()
