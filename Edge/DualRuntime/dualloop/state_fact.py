"""Second prompt experiment. Ask about a fact, then translate it deterministically."""
from .state_brain import *
def test(b):
    with (base/'facts.jsonl').open('w') as f:
        def query(text,ref,kind,held):
            if kind=='spatial':
                res=ask(b,'从左到右排列橙件和绿件。仅输出左边那件的颜色，橙或绿；若相距很远且不相邻输出远。',text,'root ::= "橙" | "绿" | "远"')
                code={'橙':'R','绿':'L','远':'F'}.get(res['answer'],'?')
            else:
                res=ask(b,'检查下一动作的前提事实，输出一个词。缺失、过期、看不见为未知；已确认无法满足前置条件为不符；仅坐标超差为偏移；完全符合为满足。',text,'root ::= "未知" | "不符" | "偏移" | "满足"')
                code={'未知':'C','不符':'D','偏移':'B','满足':'A'}.get(res['answer'],'?')
            print(json.dumps(dict(ref=ref,kind=kind,held=held,code=code,**res),ensure_ascii=False),file=f,flush=True)
        for text,ref in probes():query(text,ref,'event',False)
        for x in map(json.loads,(base/'language.jsonl').open()):
            query(x['text'],{'-1':'L','1':'R','0':'F'}[x['side']],'spatial',False)
        for obj in ['玻璃瓶','牙刷','饼干筒']:
            for fact,label in [('滑落到地面了','D'),('相机画面中断','C'),('新位置偏差1毫米','A'),('新位置偏差15毫米','B')]:
                query(f'须在盒内夹取{obj}，位置容差3毫米。目前反馈：'+fact,label,'event',True)
        for phrase,ref in [('绿件左手边紧挨着橙件','R'),('橙件放在绿件的左边','R'),('橙件的左邻是绿件','L'),('绿件在橙件左方','L'),('绿件在另一张台面','F'),('橙件右边才是绿件','R'),('从右至左排橙件、绿件','L'),('橙件和绿件相隔两米','F')]:
            query(phrase,ref,'spatial',True)
if __name__=='__main__':
    b=setup('fact')
    try:test(b)
    finally:b.close()
