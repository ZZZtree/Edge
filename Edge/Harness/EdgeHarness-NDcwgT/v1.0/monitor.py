"""Convert tegrastats to timestamped samples; no elevated Python process."""
import sys,re,time
from pathlib import Path
root=Path(sys.argv[1])
def pick(pattern,line):
    m=re.search(pattern,line)
    return float(m.group(1)) if m else -1
with (root/'sensors.csv').open('w',buffering=1) as f:
    print('time,emc_pct,gpu_pct,gpu_soc_w,cpu_cv_w,sys_5v_w,tj_c,ram_mb',file=f)
    for line in sys.stdin:
        if (root/'finished').exists():break
        if 'RAM ' not in line: continue
        now=time.monotonic()
        emc=pick(r'EMC_FREQ\s+(\d+)%',line)
        gpu=pick(r'GR3D_FREQ\s+(\d+)%',line)
        tj=pick(r'tj@([\d.]+)C',line)
        ram=pick(r'RAM\s+(\d+)/',line)
        rails=[max(-1,pick(rf'{name}\s+(\d+)mW',line)) for name in ('VDD_GPU_SOC','VDD_CPU_CV','VIN_SYS_5V0')]
        rails=[w/1000 if w>=0 else -1 for w in rails]
        print(now,emc,gpu,*rails,tj,ram,file=f,sep=',')
        tmp=root/'sensor.tmp'
        tmp.write_text(f'{now} {emc} {sum(rails) if min(rails)>=0 else -1} {tj}\n')
        tmp.replace(root/'sensor')
