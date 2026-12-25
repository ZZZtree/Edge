import time,sys,urllib.request,json,base64
from pathlib import Path
from skills import Robot,names
prefix="""Operate a real-time simulator. Consider what needs to change and what should stay fixed. Read columns from left to right 1 to 4, ignore pad border colors. Follow the skill contracts. Select the required actions yourself. No composite skills exist.
* open: LOW and gripping only, releases at the CURRENT column. Remains low.
* goto_N: requires HIGH, translates horizontally only to column N, preserving height and grip.
* close: LOW and open with an object between palms only. Grasps it without lifting.
* up: LOW to HIGH vertically, does not open or close hands.
* down: HIGH to LOW at the current column, keeps hands unchanged. When carrying, descend to the support surface.
* done: only when goal met and hands HIGH and open. No extra work. stop if unsafe.
PLAN: identify the block to manipulate and the intended destination. Describe column numbers first. Then generate a minimal list including done. JUDGE: choose a single valid next action based on current telemetry, photo and previous results."""
tools=['open','goto_3','down','goto_1','up','goto_4','close','goto_2','done','stop']
def enabled():
    # Pure hardware preconditions. No task, plan, target or correct label access.
    state=s.status()
    safe=['stop','done']
    if state['height']=='high':
        safe += ['goto_'+str(i) for i in range(1,5) if i!=state['column']]
        if state['column']:safe+=['down']
    else:
        safe+=['up']
        if state['hands']=='closed':safe+=['open']
        else:safe+=['close']
    return safe
def ask(tag,img,plan=None,history=None):
    mode='PLAN' if plan is None else 'JUDGE'
    msg=mode+' Goal: '+goal+' Robot: '+json.dumps(s.status())
    if assist:
        msg+=' Object locations (column, bottom to top): '+json.dumps({str(i+1):v for i,v in enumerate(mapping)})
    if plan is None:fields={'intent':{'type':'string'},'plan':{'type':'array','items':{'type':'string','enum':tools},'minItems':1,'maxItems':18}}
    else:
        fields={'next':{'type':'string','enum':enabled()}}
        msg+=' Available now: '+json.dumps(enabled())
        msg+=' Draft: '+json.dumps(plan)+' Actual attempts: '+json.dumps(history)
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
def execute(folder,layout,text,extra):
    global root,goal,s,assist,mapping
    root=Path('mini/free1')/folder
    root.mkdir()
    goal=text
    assist=extra
    s=Robot(layout)
    mapping=[[names[i]] if i!=None else [] for i in layout]
    history=[]
    try:
        s.frame(root/'0.jpg')
        plan=ask('plan',root/'0.jpg')
        for i in range(12):
            op=ask('j'+str(i),root/f'{i}.jpg',plan,history)['next']
            if op in ['done','stop']:break
            before=s.held
            if (op=='close' and not s.low) or (op=='open' and not s.pose) or (op=='up' and not s.low):
                result='blocked: height or hand state incompatible'
            else:result=s.tool(op)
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
if __name__=='__main__':
    goals=['\u628a\u7ea2\u8272\u65b9\u5757\u653e\u5230\u7eff\u8272\u65b9\u5757\u4e0a\u9762\u3002','\u8ba9\u84dd\u5757\u843d\u5728\u7ea2\u5757\u9876\u4e0a\u3002','\u628a\u7eff\u8272\u65b9\u5757\u79fb\u5230\u6700\u5de6\u4fa7\u7684\u7a7a\u4f4d\u3002']
    for fl in sys.argv[1:]:
        i=int(fl[-1])
        execute(fl,[(None,2,0,1),(2,1,0,None),(None,0,2,1)][i],goals[i],fl.startswith('safe'))
