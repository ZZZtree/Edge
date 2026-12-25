from pathlib import Path
import csv,json,statistics as st,zipfile,subprocess,base64,math
out=Path.home()/'Downloads';d=Path('results')
def read(k):return [json.loads(l) for l in (d/(k+'.jsonl')).read_text(encoding='utf8').splitlines()]
A=read('general');B=read('random09');R=A+B
assert len(A)==384 and len(B)==128 and len(set(r['idx'] for r in R))==512
assert all(len([r for r in A if r['c']==c])==24 and len([r for r in B if r['c']==c])==8 for c in range(16))
films={r['idx']:r for r in read('films')+read('extra')}
assert all(i*24+2 in films and i*24+14 in films for i in range(16))
def ok(r):return bool(r and r['status']=='成功')
def desk(r):return bool(r and r['status'] in ['手碰桌','物压桌'])
def score(a):
 return [len(a),sum(ok(r['base']) for r in a),sum(ok(r['live']) for r in a),sum(ok(r['live']) and not ok(r['base']) for r in a),sum(ok(r['base']) and not ok(r['live']) for r in a),sum(r['live']==None for r in a),sum(desk(r['base']) for r in a),sum(desk(r['live']) or bool(r['approach']) for r in a)]
def line(a):return '|'+ '|'.join(map(str,a))+'|'
def vals(a,k):return [r for r in a if r['c']==k]
def mm(a):
 return [round(st.mean(v),1) for v in [[r['ms'] for r in a],[r['base']['wall'] for r in a],[r['ms']+(r['live'] or {}).get('wall',0) for r in a]]]
def label(r):return (r or {}).get('status','未执行')
def abs_err(x):return '' if not ok(x) else round(math.hypot(x['xyz'][0]-100,x['xyz'][1]),2)
gains=[r for r in R if ok(r['live']) and not ok(r['base'])]
L=['# MotionRuntime 09 · 跨物品抓取泛化','',
'同一起点，左侧原位直接闭指，右侧按 MotionRuntime 08 的固定规则提前预演。只有选中的轨迹才在主仿真执行。原六件参考姿态的 36 组直接结果逐项复现 08。未执行计入未完成。','',
'|范围|配对数|直接成功|预演成功|挽回|损失|未执行|直接桌面违规|预演后桌面违规|','|---|---:|---:|---:|---:|---:|---:|---:|---:|']
for title,a in [('主测',A),('原六件主测',[r for r in A if r['c']<6]),('新增十件主测',[r for r in A if r['c']>=6]),('随机复测',B),('新增十件随机',[r for r in B if r['c']>=6]),('全部',R)]:
 L.append(line([title]+score(a)))
L+=['','## 关键结论','','预演合计挽回 9 次，未损失原有成功。方块、棉花糖和糖浆瓶共 3 类完成过搬运，另外 13 类两组均未成功，物品覆盖面未扩大。主测和随机复测组成不同，不宜把两者合并为真实场景成功率。','', '## 物品明细','','每件主测 24 组，复测 8 组。尺寸为名义宽和长，模型质量从 MuJoCo 读取。糖浆瓶横放时底面至顶面约 150 mm。','',
'|物品|资产|宽×长 mm|质量 g|主测直接|主测预演|随机直接|随机预演|总挽回|总损失|总未执行|','|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
for c in range(16):
 a=vals(A,c);b=vals(B,c);v=a[0]
 L.append(line([v['item'],'厨房网格' if c in (2,6,7) else '简化几何',f"{v['width']}×{v['length']}",v['mass']]+score(a)[1:3]+score(b)[1:3]+score(a+b)[3:6]))
L+=['','## 执行代价','','均值单位 ms，从闭指前开始，不含降腕、初始定位与渲染。按所有组计，直接抓取包括提前违规中断。未执行组只计预演时间。','',
'|范围|预演决策|直接执行|预演含获准动作|','|---|---:|---:|---:|',line(['主测']+mm(A)),line(['独立复测']+mm(B)),'',
'## 预演挽回的案例','','最后一列把抓取过程中的滑移也计入。若额外要求相对初始位置加 100 mm 的偏差不超过 15 mm，全部 512 组中直接通过 2 组，预演后通过 3 组。该附加指标没有纳入原搬运验收。','',
'|编号|物品|偏航|指组|原位失败原因|改位 mm|横移误差 mm|相对初始位置+100 mm偏差 mm|','|---|---|---:|---|---|---:|---:|---:|']
for r in gains:L.append(line([r['idx'],r['item'],r['yaw'],r['grip'],label(r['base']),[0,5,-5][r['selected']],r['live']['err'],abs_err(r['live'])]))
L+=['','## 测试口径','',
'1. Orin 单进程 MuJoCo。主测为 16 件 × 4 种姿态 × 3 种手型 × 2 档腕高。原六件首种姿态复用上一轮到位状态，新增物品居中。其余姿态为 (偏航°, X mm, Y mm) 分别 (−30,6,−7)、(30,−8,4)、(60,4,8)，均为初始化值。高度相对原模板加 0 或 10 mm。使用二指、三指、五指预设角度。',
'2. 随机复测为另 8 种姿态，所有物品使用相同抽样便于配对。NumPy 种子 9617，偏航在 ±75°、平移在 ±10 mm 内取整数。固定五指和原高度，与主测不同，单独汇报。方块等物体具有旋转对称性。重复姿态和手型不代表独立物品样本。',
'3. 预演使用当前仿真状态副本，顺序试原位、X +5、X −5 mm。腕部用 160 ms 完成改位。闭指 500 ms，稳定 100 ms，再试抬 250 ms。若物品升高 40–60 mm 且拇指和其他指仍接触，立即采用。没有合格候选则终止。规则固定，无千问、视觉识别、腕旋转或按商品名称选动作。已知尺寸用于预备高度。',
'4. 每 5 ms 检查手碰桌和物品压桌达到 4 mm，触发即停。手物穿透不判失败。正式抬升和横移结束均检查末段 41 个采样升高 90–110 mm、至少 39 次共同接触。横移距离相对抬升末态测量，目标 X +100 mm，水平误差不超过 15 mm，途中升高至少 90 mm。没有放下或绝对位置验收。',
'5. 预演和正式执行共享物理参数，发生过的接触失败很容易被副本提前发现。相同状态重放不等同实机预测。简化几何统一使用轻质量，厨房网格保留模型原质量，不能将质量与形状的影响完全分离。','',
f'主测与随机并排回放 {len(films)} 组，含每件五指 0° 和 30° 两个样本，以及部分主测成功和失败案例、全部随机复测挽回案例。视频每件选一个代表，优先展示挽回。左右从同一初态开始，时间轴按仿真时间显示，未加入计算等待。CSV 含全部 512 组。复跑依赖 Orin 上的 EdgeHarness 仿真工程和原始资产，备份 results 后依次 bash watch.sh general、render、random09、extra。Windows 本地运行 video.py 再运行 report.py。']
print('\n'.join(L[:33]))
(out/'MotionRuntime-09.md').write_text('\n'.join(L),encoding='utf8')
with (out/'MotionRuntime-09.csv').open('w',encoding='utf-8-sig',newline='') as f:
 w=csv.writer(f)
 w.writerow('编号 批次 物品 质量g 指组 偏航度 X初始化mm Y初始化mm 腕高偏移mm 直接结果 预演选择 预演后结果 预演数 预演耗时ms 直接横移误差mm 预演后横移误差mm 直接绝对目标误差mm 预演后绝对目标误差mm 含回放'.split())
 for r in R:
  x=r['base'];y=r['live']
  w.writerow([r['idx'],'主测' if r['idx']<400 else '复测',r['item'],r['mass'],r['grip'],r['yaw'],r['dx'] if r['g'] or r['c']>=6 else '原轨迹',r['dy'] if r['g'] or r['c']>=6 else '原轨迹',r['dz'],label(x),'未放行' if not y else ['原位','X +5','X -5'][r['selected']],label(y),len(r['seq']),r['ms'],x.get('err',''),(y or {}).get('err',''),abs_err(x),abs_err(y),r['idx'] in films])
for v in films.values():
 for frame in v['frames']:
  frame[3]='data:image/jpeg;base64,'+base64.b64encode((d/frame[3]).read_bytes()).decode()
page=Path('template.html').read_text(encoding='utf-8-sig').replace('__DATA__',json.dumps(R,ensure_ascii=False)).replace('__FILMS__',json.dumps(films,ensure_ascii=False))
(out/'MotionRuntime-09.html').write_text(page,encoding='utf8')
Path('check.js').write_text(page.split('<script>')[1].split('</script>')[0],encoding='utf8')
subprocess.run(['node','--check','check.js'],check=True)
z=out/'MotionRuntime-09.zip'
with zipfile.ZipFile(z,'w',8) as pack:
 for key in ['*.py','*.sh','template.html','results/*.*']:
  for p in Path('.').glob(key):pack.write(p)
 for suffix in ['md','mp4','html','csv']:
  p=out/('MotionRuntime-09.'+suffix);pack.write(p,p.name)
assert zipfile.ZipFile(z).testzip() is None
print('frames',len(films),'candidates',sum(len(r['seq']) for r in R),'first',mm(A),'repeat',mm(B))


