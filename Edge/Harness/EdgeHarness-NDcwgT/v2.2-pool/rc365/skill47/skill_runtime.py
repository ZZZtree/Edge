"""Pure simulation planning and admission. No actuator I/O."""
from dataclasses import dataclass
import re

def expand(text):
    match = re.fullmatch(r'(拇指|食指|中指|无名指|小指)(0|10|20|30|40)度?',text)
    if not match:
        raise ValueError('手指或角度无效')
    fingers = ['0000']*5
    fingers['拇指 食指 中指 无名指 小指'.split().index(match[1])] = '0'+str(int(match[2])//10)*3
    return ''.join(fingers)

def compile_move(pair):
    if not re.fullmatch('[ABCD]{2}',pair) or pair[0]==pair[1]:
        raise ValueError('源和目标必须不同且存在')
    return ['接近'+pair[0],'夹紧','抬起','移至'+pair[1]+'上方','下降','松开','撤离']

def validate(raw):
    steps=raw.removesuffix(' 结束').split()
    if not steps or not re.fullmatch('接近[ABCD]',steps[0]):
        return '未接近'
    if len(steps)<2 or steps[1]!='夹紧':
        return '未夹紧'
    if len(steps)!=7 or not re.fullmatch('移至[ABCD]上方',steps[3]):
        return '计划不完整'
    try:
        expected=compile_move(steps[0][-1]+steps[3][2])
    except ValueError:
        return '目标冲突'
    return '通过' if expected==steps else '顺序错误'

@dataclass(frozen=True)
class Job:
    key:str
    resources:frozenset
    deps:tuple=()
    revision:int=0

class Gate:
    def __init__(self):
        self.rev=0
        self.running={}
        self.done=set()
    def change(self):
        self.rev+=1
        self.done.clear()
        # Active jobs retain ownership until the controller confirms a safe stop.
        return tuple(self.running)
    def admit(self,job):
        if job.revision!=self.rev:return 'stale'
        if job.key in self.running or job.key in self.done:return 'duplicate'
        if not self.done.issuperset(job.deps):return 'wait'
        if any(j.resources & job.resources for j in self.running.values()):return 'busy'
        self.running[job.key]=job
        return 'start'
    def finish(self,job,verified):
        if self.running.get(job.key)!=job:return False
        del self.running[job.key]
        if job.revision==self.rev and verified:
            self.done.add(job.key)
            return True
        return False



