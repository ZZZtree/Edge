import sqlite3,json
from collections import deque
class Session:
    def __init__(self,path):
        self.short=deque(maxlen=8)
        self.db=sqlite3.connect(path)
        self.db.execute('create table if not exists trials(run text,scene integer,log text)')
        self.graph={}
        self.version=0
    def add(self,tool,parents=()):
        if not all(p in self.graph for p in parents):raise ValueError('dependency')
        k=len(self.graph)
        self.graph[k]=dict(tool=tool,parents=parents,version=self.version)
        return k
    def valid(self,k):
        return self.graph[k]['version']==self.version
    def remember(self,scene,record):
        self.short.append(record)
        with self.db:
            self.db.execute('insert into trials values(?,?,?)',('v1',scene,json.dumps(record)))
def choose(ask,idx,name,h,feedback=''):
    sys='你是右手抓取规划器。目标是把物品抬升100毫米，向右移动100毫米并保持。手掌可竖直侧握或掌向下两指捏。选最合适的下一次预演工具，A侧握，B两指捏。'
    return ask(1+int(bool(feedback)),idx,sys,f'{name}，观测高度{h:.0f}毫米。{feedback}','root ::= "A" | "B"',None)

