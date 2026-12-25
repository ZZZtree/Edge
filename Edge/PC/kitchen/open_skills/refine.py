from pathlib import Path
s=Path('agent.py').read_text()
s=s[:s.index('prefix=')]+'''prefix="""Operate a real-time simulator. Consider what needs to change and what should stay fixed. Read columns from left to right 1 to 4, ignore pad border colors. Follow the skill contracts. Select the required actions yourself. No composite skills exist.
* open: LOW and gripping only, releases at the CURRENT column. Remains low.
* goto_N: requires HIGH, translates horizontally only to column N, preserving height and grip.
* close: LOW and open with an object between palms only. Grasps it without lifting.
* up: LOW to HIGH vertically, does not open or close hands.
* down: HIGH to LOW at the current column, keeps hands unchanged. When carrying, descend to the support surface.
* done: only when goal met and hands HIGH and open. No extra work. stop if unsafe.
PLAN: identify the block to manipulate and the intended destination. Describe column numbers first. Then generate a minimal list including done. JUDGE: choose a single valid next action based on current telemetry, photo and previous results."""
'''+s[s.index('tools='):]
s=s.replace("json.dumps(mapping)","json.dumps({str(i+1):v for i,v in enumerate(mapping)})")
s=s.replace("fields={'plan':","fields={'intent':{'type':'string'},'plan':")
s=s.replace("plan=ask('plan',root/'0.jpg')['plan']","plan=ask('plan',root/'0.jpg')")
s=s.replace('        for i in range(14):','        for i in range(12):')
s=s.replace("            result=s.tool(op)", """            if (op=='close' and not s.low) or (op=='open' and not s.pose) or (op=='up' and not s.low):
                result='blocked: height or hand state incompatible'
            else:result=s.tool(op)""")
s=s.replace("fl.startswith('map')","fl.startswith('info')")
Path('contracts.py').write_text(s)
