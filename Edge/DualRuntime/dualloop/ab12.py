"""Paired, interleaved, fixed 12 scenes from a new 27-scene seed block."""
from dualloop.demo import *
from dualloop.skills import registry
from dataclasses import replace
from shutil import copyfile
if __name__=='__main__':
    guard()
    cases=[order(n) for n in range(1080,1107) if sample(n)[3] in ('抬升','右移')]
    assert len(cases)==12
    if (P/'planning.jsonl').exists():copyfile(P/'planning.jsonl',P/'before_ab12.jsonl')
    b=Brain()
    try:
        print('warm',b(registry().prompt('停止',19)))
        for k in range(4):
            group=[replace(o,timeout=300) for o in cases[3*k:3*k+3]]
            for serial in (k%2==0,k%2!=0):
                tag='ab12_'+str(k)+('_serial' if serial else '_async')
                run(b,group,serial,tag)
                print('thermal',Path('/sys/class/thermal/thermal_zone0/temp').read_text().strip())
    finally:
        b.close()
        copyfile(P/'planning.jsonl',P/'ab12_model.jsonl')

