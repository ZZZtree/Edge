from pathlib import Path
s=Path('contracts.py').read_text()
s=s.replace("def ask(tag",'''def enabled():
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
def ask(tag''')
s=s.replace("        fields={'next':{'type':'string','enum':tools}}","        fields={'next':{'type':'string','enum':enabled()}}\n        msg+=' Available now: '+json.dumps(enabled())")
s=s.replace("fl.startswith('info')","fl.startswith('safe')")
Path('bounded.py').write_text(s)
