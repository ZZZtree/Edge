from .dual_offset import DATA
import sys,json,csv,numpy as np,collections
base=DATA/sys.argv[1]
rows=list(map(json.loads,(base/'rows.jsonl').open()))
other=DATA/sys.argv[2]/'rows.jsonl'
iso={r['run']:r for r in map(json.loads,other.open())} if other.exists() else {}
centers={}
for r in rows:
    d=json.loads((base/r['run']/'result.json').read_text())
    if 'objects' in d:
        xy=np.array([o['center'] for o in d['objects']])
        if r['dx']==0:centers[r['seed']]=xy
        if r['seed'] in centers:
            r['vision_dx']=(xy-centers[r['seed']])[:,0].round(2).tolist()
    if r['run'] in iso:
        a=iso[r['run']]
        r['isolate']=a.get('error','ok')
    r['attempts']=[e.get('error','ok') for e in d.get('attempts',[])]
    r['heights']=[h[1] for h in r['status']]
with (base/'summary.csv').open('w') as f:
    w=csv.DictWriter(f,fieldnames=sorted(set().union(*(r.keys() for r in rows))));w.writeheader();w.writerows(rows)
print(len(rows),'seen',sum(r['seen'] for r in rows),'correct',sum(r['raw']==r['exp'] for r in rows),'ok',sum(r['ok'] for r in rows),collections.Counter(r['error'] for r in rows))
for dx in (0,60,120):
    sub=[r for r in rows if r['dx']==dx]
    print(dx,[(k,sum(r['ok'] for r in sub if r['exp']==k)) for k in '左右双'],[r.get('vision_dx') for r in sub if r['exp']=='双'])
for seed in sorted(set(r['seed'] for r in rows)):
    print(seed,[(r['dx'],r['error'] or r['heights'],r.get('isolate','')) for r in rows if r['seed']==seed])
print('isolation',len(iso),collections.Counter(a.get('error','ok') for a in iso.values()))
if len(rows)==36:
    lines=['# 三摄桌面抓取，不交接','',
    'Orin，MuJoCo，Qwen3.5-9B + LoRA。调用 Qt 未知物体模式的 run_shape，测试进程单独替换场景初始偏移。头部 45° 与两个腕部 RGB-D。四组程序生成的双物体，种子 7620–7623，左右分别随机横偏 ±30 mm，每组保持尺寸、朝向与横偏不变。X 表示相对原始抓取模板向前的偏移，不代表距基座的绝对距离。',
    '三条指令分别为提起左边的物体、提起右边的物体、两件都拿起来。评分要求每个目标抬高 90–110 mm、离桌，末次与最近 42 个采样点至少 40 点有对指接触。抓点来自视觉，预演与持物判断依赖仿真接触状态。无交接、无跨桌搬运或放置。','',
    '|种子|前移 mm|左手|右手|双手|三摄估计位移 mm（左、右）|','|---|---:|---|---|---|---|']
    for k in range(7620,7624):
        for dx in [0,60,120]:
            group=[r for r in rows if r['seed']==k and r['dx']==dx]
            assert [r['exp'] for r in group]==list('左右双')
            lines.append('|'+ '|'.join([str(k),str(dx)]+['通过' if r['ok'] else r['error'] for r in group]+[str(group[-1].get('vision_dx','未定位'))])+'|')
    lines.extend(['','## 单手失败复核','','以同样的视觉特征和模型选择，保留执行手轨迹与限位，另一侧不再重定位。只复核原来因运动学检查失败的单手任务。',''])
    for r in rows:
        if 'isolate' in r: lines.append(f"- {r['seed']} +{r['dx']} mm {r['exp']}手 {r['error']} → {r['isolate']}")
    lines.extend(['','summary.csv 为原始逐项数据，limits.json 记录双手任务首候选首次受限手臂的最大超限量。子目录 result.json、replay.npz 与预演分支分开保存，未执行的回放只包含扫描动作。复核目录与原始运行 ID 对齐。','',
    '复现时使用与 dualloop/open_dual.sh 相同的环境，依次执行以下命令，目录名须为未使用的名称。','',
    '    python3 -Bu -m dualloop.noexchange_eval new_a 7620 7624',
    '    python3 -Bu -m dualloop.noexchange_isolate new_a new_b',
    '    python3 -B -m dualloop.noexchange_limits new_a',
    '    python3 -B -m dualloop.noexchange_report new_a new_b'])
    (base/'REPORT.md').write_text('\n'.join(lines))
