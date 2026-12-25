from pathlib import Path
s=Path('agent.py').read_text()
s=s[:s.index('prefix=')]+'''prefix="""You are a tabletop robot. Columns 1,2,3,4 are left to right, ignore the outlines of the pads. Read the goal and decide which objects must move, in what order and where they belong. Do not disturb unrelated objects.
Only two hand skills exist: pick_N acquires the top object at column N and holds it at travel height. put_N deposits the held object at column N on whatever surface is there, opens hands and retreats. Never pick while holding, never put when empty. done means the requested scene is achieved and hands empty. stop means impossible.
PLAN: select minimal operations, ending with done. JUDGE: use the latest camera, gripper and prior results to choose a single next operation. Do not repeat completed operations."""
tools=[op+str(i) for op in ['pick_','put_'] for i in range(1,5)]+['done','stop']
def call(op):
    if op.startswith('pick') and s.held is not None:return 'blocked: hands busy'
    if op.startswith('put') and s.held is None:return 'blocked: nothing held'
    for action in ['goto_'+op[-1],'down','close' if op.startswith('pick') else 'open','up']:
        status=s.tool(action)
        if status!='ok':return status
    return 'ok'
'''+s[s.index('def ask('):]
s=s.replace("json.dumps(mapping)","json.dumps({str(i+1):v for i,v in enumerate(mapping)})")
s=s.replace('result=s.tool(op)','result=call(op)').replace('range(14)','range(6)').replace("fl.startswith('map')","fl.startswith('pair')")
Path('coarse.py').write_text(s)
