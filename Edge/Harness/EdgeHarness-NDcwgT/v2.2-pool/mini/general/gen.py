from pathlib import Path
s=Path('mini/free1/eyes.py').read_text().split("if __name__")[0]
s=s.replace('mini/free1','mini/general').replace('JUDGE: use','JUDGE: classify current hand state (empty or color held) and whether the goal is already achieved, then use')
s=s.replace("fields={'next':","fields={'holding':{'type':'string','enum':['empty','blue','green','red']},'satisfied':{'type':'boolean'},'next':")
s=s.replace("def execute(folder,layout,text,extra):","def execute(folder,layout,text,extra,drop):")
s=s.replace("        for i in range(6):", """        for i in range(5):
            actual=[s.r.xyz(k).tolist() for k in range(3)]
            (root/f'truth{i}.json').write_text(json.dumps(dict(xyz=actual,contact=[len(s.r.touch(k)) for k in range(3)],pose=s.pose)))""")
s=s.replace('            result=call(op)',"""            if drop and op.startswith('pick_'):
                result='no motion: controller did not acknowledge command'
                drop=False
            else:result=call(op)""")
s=s.replace("            if result.startswith('fault')", "            if result.startswith('fault')")
Path('mini/general/agent.py').write_text(s)
