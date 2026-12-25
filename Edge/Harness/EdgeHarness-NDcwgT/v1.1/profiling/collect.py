"""Correlate tegrastats, process counters and driver samples on CLOCK_MONOTONIC."""
from pathlib import Path
import os, csv, re, sys, time, threading, subprocess

def value(rx, line, scale=1):
    m = re.search(rx, line)
    return float(m.group(1)) / scale if m else -1

def cpu_sample(proc):
    fields = (proc / 'stat').read_text().rsplit(')',1)[1].split()
    ticks = int(fields[11])+int(fields[12])
    values = list(map(int, Path('/proc/stat').read_text().splitlines()[0].split()[1:9]))
    return time.monotonic(), ticks, sum(values), values[3]+values[4]

def nvmap(root, pid, stop):
    # Only the driver counter file requires read privileges. Discard all other PIDs.
    with (root/'nvmap.csv').open('w',buffering=1) as stream:
        w = csv.writer(stream)
        w.writerow(['time','nvmap_mib','records'])
        while not stop.is_set():
            try:
                result = subprocess.run(['sudo','-n','/usr/bin/cat','/sys/kernel/debug/nvmap/iovmm/clients'],
                                        capture_output=True,timeout=1,check=True)
            except (OSError,subprocess.SubprocessError):
                break
            sizes = []
            for line in result.stdout.decode(errors='replace').splitlines():
                cols=line.split()
                if len(cols)>=4 and cols[-2]==pid and re.fullmatch(r'\d+K',cols[-1]):
                    sizes.append(int(cols[-1][:-1])/1024)
            w.writerow([time.monotonic(),sum(sizes) if sizes else -1,len(sizes)])
            stop.wait(.5)

def collect(root, pid):
    proc = Path('/proc')/pid
    tick = os.sysconf('SC_CLK_TCK')
    last = cpu_sample(proc)
    stop = threading.Event()
    worker = threading.Thread(target=nvmap,args=(root,pid,stop),daemon=True)
    worker.start()
    with (root/'sensors.csv').open('w',buffering=1) as file:
        w=csv.writer(file)
        w.writerow('time,emc_pct,gpu_pct,gpu_soc_w,cpu_cv_w,sys_5v_w,tj_c,ram_mb,system_cpu_pct,process_cores,online,hot_cpu_pct,rss_mib,available_mib,swap_mb,gpu_mhz,emc_mhz,dt_s,ram_total_mb'.split(','))
        for line in sys.stdin:
            if (root/'finished').exists():break
            if 'RAM ' not in line:continue
            try:
                status=(proc/'status').read_text()
                new=cpu_sample(proc)
            except (FileNotFoundError, ProcessLookupError):
                break
            now=new[0]
            dt=now-last[0]
            total=new[2]-last[2]
            if dt<.02 or total<=0:continue
            cpu=100*(1-(new[3]-last[3])/total)
            cores=(new[1]-last[1])/(tick*dt)
            last=new
            online=[int(v) for v in re.findall(r'(\d+)%@',line.partition('CPU [')[2].partition(']')[0])]
            mem=Path('/proc/meminfo').read_text()
            emc=value(r'EMC_FREQ\s+(\d+)%',line)
            gpu=value(r'GR3D_FREQ\s+(\d+)%',line)
            tj=value(r'tj@([\d.]+)C',line)
            rails=[value(rf'{name}\s+(\d+)mW',line,1000) for name in ('VDD_GPU_SOC','VDD_CPU_CV','VIN_SYS_5V0')]
            w.writerow([now,emc,gpu,*rails,tj,value(r'RAM (\d+)/',line),cpu,cores,len(online),
                        max(online,default=-1),value(r'VmRSS:\s+(\d+)',status,1024),
                        value(r'MemAvailable:\s+(\d+)',mem,1024),value(r'SWAP (\d+)/',line),
                        value(r'GR3D_FREQ\s+\d+%@\[?(\d+)',line),value(r'EMC_FREQ\s+\d+%@(\d+)',line),
                        dt,value(r'RAM \d+/(\d+)',line)])
            tmp=root/'sensor.tmp'
            tmp.write_text(f'{now} {emc} {sum(rails) if min(rails)>=0 else -1} {tj}\n')
            tmp.replace(root/'sensor')
    stop.set()
    worker.join(timeout=1.5)

if __name__=='__main__':
    collect(Path(sys.argv[1]),sys.argv[2])
