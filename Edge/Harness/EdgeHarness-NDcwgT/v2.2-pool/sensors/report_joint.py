from pathlib import Path
import sys, csv,numpy as np,json
d=Path(sys.argv[1])
def read(p):return list(csv.DictReader(p.open(encoding="utf8")))
data=read(d/'profile.csv')
names=list(dict.fromkeys(r['mode'] for r in data))
labels=dict(solo='无额外负载',copy='逐份复制',share='共享',pin='共享分核',cache='分核加前缀复用',aligned='共享对齐',paced='分核对齐',repeat='共享复测')
out=['# Orin 多模型与传感器并发实测','', '固定厨房仿真种子 23。每组两段各 12 秒，段内同时执行 200 Hz 控制、25 FPS 厨房渲染与 YOLOX 推理、Qwen 9B 决策和 Vosk 固定录音识别。每组独立启动和预热。除首组外，另有 4 路 800×540 RGB 60 FPS 和 44 路 1 kHz 合成六维数据，各有三个读者。相机读者抽查每页，未对四路额外图像运行模型。', '','## 调度与模型','', '|组|视觉 P99 ms|超过 40 ms 帧数 / 600|决策均值 ms|语音均值 ms|控制间隔 P99 ms|启动滞后 P99 ms|滞后超 5 ms 步数 / 4800|','|---|---:|---:|---:|---:|---:|---:|---:|']
def rows(n):return [x for x in data if x['mode']==n]
def vals(n,k):return [float(x[k]) for x in rows(n)]
def avg(n,k):return np.mean(vals(n,k))
def mx(n,k):return max(vals(n,k))
def sm(n,k):return int(sum(vals(n,k)))
for n in names:
 q=d/n
 vis=np.array([(float(r['end'])-float(r['due']))*1000 for r in read(q/'frames.csv')])
 t=np.stack([np.loadtxt(q/(x+'.timing'))*1000 for x in ['230-G','231-G']])
 out.append(f"|{labels[n]}|{np.percentile(vis,99):.2f}|{sm(n,'over40')}|{avg(n,'decision'):.1f}|{avg(n,'speech'):.1f}|{np.percentile(np.diff(t),99):.3f}|{np.percentile(t-np.arange(2400)*5,99):.3f}|{sm(n,'late5')}|")
out+=['','## 数据分发','', '|组|数据进程 CPU 核数|图像额外复制 MB/s|相机 P99 ms|六维数据 P99 ms|六维数据最慢 ms|六维数据超 1 ms 次数 / 72000|未及时配对 / 5760|缺交数|','|---|---:|---:|---:|---:|---:|---:|---:|---:|']
for n in names[1:]:
 out.append(f"|{labels[n]}|{avg(n,'stream_cores'):.3f}|{avg(n,'copy_mb_s'):.1f}|{mx(n,'camera99'):.3f}|{mx(n,'sensor99'):.3f}|{mx(n,'sensor_max'):.3f}|{round(avg(n,'sensor_over1_pct')*720)}|{sm(n,'unmatched')}|{sm(n,'missing')}|")
out+=['','上表 P99 取各动作段及各相机中较大的分位数。超预算次数由原始比例反算。每个六维包含同一毫秒产生的 44 个样本。配对仅在各相机第一读者检查，目标为不晚于计划曝光时刻的最近毫秒样本。未及时配对与最终缺交分别计数。复制量为显式结构体复制，未测总线实际流量。','', '## 资源与一致性','', '|组|仿真 CPU 核数|推理 CPU 核数|GPU 平均 %|GPU+SoC 电源轨均值 W|整机 RAM 峰值 MB|推理 RSS 峰值 MiB|仿真 RSS 峰值 MiB|视觉标签与首组一致数 / 600|','|---|---:|---:|---:|---:|---:|---:|---:|---:|']
for n in names:
 out.append(f"|{labels[n]}|{avg(n,'sim_cores'):.2f}|{avg(n,'worker_cores'):.2f}|{avg(n,'gpu_pct'):.1f}|{avg(n,'gpu_soc_mw')/1000:.2f}|{mx(n,'ram_mb_max'):.0f}|{mx(n,'worker_rss_mib'):.0f}|{mx(n,'sim_rss_mib'):.0f}|{sm(n,'camera_labels_equal')}|")
out+=['','GPU 与 RAM 使用 tegrastats 每 250 ms 采样。功率为电源轨读数，不能直接当作整机功耗。进程 RSS 不可与统一内存相加。原始 load 的 system 行记录 getrusage 峰值，受父进程历史峰值影响，不作为独立数据进程内存。仅后续组补采 statm。','', '每组只运行一次。模型选择、逐帧物理状态、资源池借还由 profile_joint.py 检查。各组顺序固定，频率变化、调度抖动和运行顺序可能影响横向结果。上表是模拟压力测试，不能据此保证硬实时性能。']
(d/'REPORT.md').write_text('\n'.join(out)+'\n',encoding='utf8')
