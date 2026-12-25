"""Offline symbolic audit of the draft. Never loaded on Orin by inference."""
def audit(r,target):
 cols=[[] if x is None else [x] for x in r['initial']]
 hand=None
 pos=None
 low=False
 plan=r['draft']
 if isinstance(plan,dict):plan=plan['plan']
 if target==cols and plan!=['done']:return 'unnecessary_actions'
 for i,a in enumerate(plan):
    if a=='done':
        if i+1!=len(plan):return 'continued_after_done'
        break
    if a=='stop':return 'stopped'
    if a.startswith(('pick_','put_')):
        pos=int(a[-1])-1
        if a.startswith('pick_'):
            if hand!=None or not cols[pos]:return 'invalid_pick'
            hand=cols[pos].pop()
        else:
            if hand==None:return 'empty_put'
            cols[pos].append(hand)
            hand=None
    elif a.startswith('goto_'):
        if low:return 'low_horizontal'
        pos=int(a[-1])-1
    elif a=='up':
        if not low:return 'already_high'
        low=False
    elif a=='down':
        if low or pos is None:return 'bad_height'
        low=True
    elif a=='close':
        if not low:return 'close_in_air'
        if hand!=None or not cols[pos]:return 'invalid_close'
        hand=cols[pos].pop()
    elif a=='open':
        if not low or hand is None:return 'bad_release'
        cols[pos].append(hand)
        hand=None
    else:return 'unknown'
 if hand is not None:return 'still_holding'
 if cols!=target:return 'wrong_scene'
 if low:return 'no_retreat'
 return 'goal_and_done' if plan[-1]=='done' else 'goal_only'
