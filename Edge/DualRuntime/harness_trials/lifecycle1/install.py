from pathlib import Path
p=Path('dualloop/rgb_scheduler.py')
s=Path(__file__).with_name('original.py').read_text()
def sub(a,b):
 global s
 assert s.count(a)==1
 s=s.replace(a,b)
sub('    initial=player.q.copy()',"""    life=None
    if kw.get('object_life',False):
        from .rgb_lifecycle import Life
        life=Life(record['graph'],obs,kw.get('object_reads',{}),getattr(player.robot,'stations',(435,575)),record)
        if kw.get('object_reads') or kw.get('two_chains'):
            sorter=TopologicalSorter(record['graph']);sorter.prepare();levels=[]
            while sorter.is_active():
                layer=tuple(sorted(sorter.get_ready()));levels.append(layer);sorter.done(*layer)
    initial=player.q.copy()""")
sub('    if kw.get(\'two_chains\'):dag.resources=resources',"""    if kw.get('two_chains') or life:dag.resources=resources
    if life and kw.get('two_chains'):prefetch=False""")
sub('            current=views[0]',"""            if life:
                views=life.gate(c,dag,player,snap,views)
                if views is None:return dict(ok=True,deferred=True)
                if any(im.std()<2 for im in views):raise ValueError('missing RGB after gate')
            current=views[0]""")
sub('            dag.complete(c.batch)',"""            dag.complete(c.batch)
            if life:life.commit(set(c.batch)&done,player.n)""")
sub('            if o.hue==\'orange\':player.transfer',"""            if life:
                c.check()
                for key in c.batch:life.set(key,'EXECUTING',player.n)
            if o.hue=='orange':player.transfer""")
sub('            entry=dict(node=k,stage=stage)',"""            if life and stage in ('lift','alone'):
                for key in c.batch:life.set(key,'HOLD_EXPECTED',player.n)
            entry=dict(node=k,stage=stage)""")
assert p.read_text()==Path(__file__).with_name('original.py').read_text() or p.read_text()==s
p.write_text(s)
