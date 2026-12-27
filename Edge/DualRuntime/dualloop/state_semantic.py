"""Semantic-only query: unsigned spacing plus language, no signed second target to the policy."""
from .state_brain import *
def semantic(b):
    language={
    '-1':['绿件放在橙件左侧','橙件的左边得给绿件留个位置','收好后，橙件应当在绿件右侧','从左往右依次是绿件、橙件'],
    '1':['绿件放在橙件右侧','橙件的右边得给绿件留个位置','收好后，橙件应当在绿件左侧','从左往右依次是橙件、绿件'],
    '0':['绿件放到远处另一排','绿件单独放进远处的收纳区','二者分开两排，前后相隔很远','绿件的存放区域与橙件不相邻']}
    with (base/'language.jsonl').open('w') as f:
        for i,p in enumerate(sorted((data/'temporal_v1/test').glob('*.json'))):
            row=read(p)
            if not row['visible']:continue
            for side in ['1','0','-1']:
                text='先放橙件，再放绿件。'+language[side][i%4]+'。'
                r=ask(b,'只回复绿件相对于橙件的位置。L为左，R为右，F为远处不相邻。',text,'root ::= [LRF]')
                print(json.dumps(dict(seed=row['seed'],side=side,style=i%4,**r),ensure_ascii=False),file=f,flush=True)
    with (base/'effects.jsonl').open('w') as f:
        for i,name in enumerate(['饼干盒','茶罐','水壶','三角块']):
            for op,effect,needs in [('拿起','H','E'),('放下手里的','T','H'),('把手里的物体交给空闲左手，物品为','L','H'),('把手里物体装进已打开的抽屉，物品为','I','H')]:
                r=ask(b,'右手执行指令。仅两位，第一位是动作之前右手需要的状态，E空闲、H持有目标。第二位是成功后目标的预期位置，H右手、L左手、I抽屉内、T桌面。',op+name,'root ::= [EH] [HLIT]')
                print(json.dumps(dict(ref=needs+effect,**r),ensure_ascii=False),file=f,flush=True)
if __name__=='__main__':
    b=setup('semantic')
    try:semantic(b)
    finally:b.close()
