from pathlib import Path
import os
C=Path(os.environ['C'])
p=Path('dualloop/rgb_scheduler.py')
src=(C/'orig.py').read_text()
def change(old,new):
 global src
 assert src.count(old)==1,old
 src=src.replace(old,new)
change("    done=dag.done;", """    judge=kw.get('evaluator')
    if judge is not None:
        record['expectations']=judge.bind(record['graph'],obs)
        record['evaluations']=judge.log
        if tuple(getattr(player.robot,'stations',(435,575)))!=(435,575):
            raise ValueError('evaluator requires calibrated six-object layout')
    done=dag.done;""")
change("        def watch(stage):","""        def evaluate(name,stage,views):
            item=obs[name]
            gx=(435,575)[int(name[1])]
            def assess(label,v):
                c.check()
                return judge.observe(name,label,v,item,gx,dag.version,record['graph'][name],player.n)
            event=assess(stage,views)
            if stage=='done' and event['status']!='FAILED':
                for _ in range(2):
                    player.wait(120)
                    event=assess('verify',snap(name+'_verify'))
                    if event['status'] in ('SUCCESS','FAILED'):break
            if stage=='done' and event['status'] not in ('SUCCESS','FAILED'):
                raise ValueError('evaluator withheld '+name+' '+event['reason'])
            return event['status']
        def watch(stage):""")
change("            if any(im.std()<2 for im in ims):raise ValueError('missing RGB '+stage)","""            if judge and o.hue!='orange' and stage!='done':
                for key in c.batch:
                    if evaluate(key,stage,ims)=='UNKNOWN':raise ValueError('missing or stale RGB '+stage)
            if any(im.std()<2 for im in ims):
                if judge and stage=='done' and o.hue!='orange':
                    for key in c.batch:evaluate(key,stage,ims)
                raise ValueError('missing RGB '+stage)""")
change("                    if count<500:", """                    evaluation=evaluate(name,stage,ims) if judge else None
                    if count<500 or evaluation=='FAILED':""")
change("                                if phase=='done':","""                                if judge:
                                    result=evaluate(name,phase,views)
                                    if phase=='done' and result!='SUCCESS':raise ValueError('repair unverified '+name)
                                if phase=='done':""")
change("        finally:lease.release('rgb',confirm=True)","""        except Exception as exc:
            if judge:judge.escalate(c.batch,dag.version,str(exc))
            raise
        finally:lease.release('rgb',confirm=True)""")
compile(src,str(p),'exec')
if p.read_text() not in ((C/'orig.py').read_text(),src):raise RuntimeError('source changed')
tmp=p.with_suffix('.evaluate4.tmp');tmp.write_text(src);tmp.replace(p)
