from pathlib import Path
import json,statistics as st,zipfile,subprocess,csv,collections as co,base64
dest=Path.home()/'Downloads'
d=Path('results')
def read(k):return [json.loads(l) for l in (d/(k+'.jsonl')).read_text(encoding='utf8').splitlines()]
A=read('runs')
assert len(A)==len({v['idx'] for v in A})==132
assert all(len([v for v in A if v['i']==i])==6 for i in range(22))
assert max(r['gap'] for r in A)<.01
B=[v for v in A if v['i']<16];C=[v for v in A if v['i']>=16]
def ok(r):return bool(r and r['status']=='成功')
def strict(r):return ok(r) and r['goal']<=15
def desk(r):return bool(r and r['status'] in ['手碰桌','物压桌'])
def label(r):return (r or {}).get('status','未放行')
def line(a):return '|'+ '|'.join(map(str,a))+'|'
def options(r):
 q,rev=r['modes'];rr=r['rr']
 return [rr[0]['direct'],rr[1]['direct'],rr[q]['direct'],rr[rev]['direct'],rr[q]['live'],rr[q]['live'] or rr[1-q]['live']]
def title(r):return ['两指捏','侧握'][r]
def score(a):
 return [sum(ok(v) for v in col) for col in zip(*map(options,a))]
def isup(r):
 if r['c'] not in (0,1,3,4,5,6,13,14,15):return '常规'
 return '直立' if r['pose'][1] else '横放'
def timecost(r,j):
 rr=r['rr'];q=r['modes'][int(j==3)]
 if j<=3:return options(r)[j]['ms']
 sel=rr[q];cost=sum(p['ms'] for p in sel['pre'])
 if j==5 and not sel['live']:
  cost+=sum(p['ms'] for p in rr[1-q]['pre'])
 return cost+(options(r)[j] or {}).get('ms',0)
L=['# MotionRuntime 13 · 侧握与两指捏的配对抓取','',
'每个起点分别从同一物体状态执行两种手势。主选择为新一轮 Qwen3.5-9B Q4_K_M 的名称输入，A 为侧握、B 为两指捏。反转选项仅作敏感性检查。对照圆柱只输入尺寸。未按执行结果修改千问答案。每件物品用同一选择覆盖六种摆放，不能当作六次独立语义判断。','',
'## 主要发现','','16 件主测中，直立的饮料罐与口红各 3 组均按首选手势成功，横放时各 3 组两种手势均未通过。直立胶棒和细颈瓶有 6 组仅侧握能直接完成，千问均选两指捏。直接执行时只有 5 类物品至少一种手势成功。','',
'只预演首选没有增加主测成功总数。它多抓起一次细颈瓶，但误改了一个本可直接成功的糖浆瓶起点。若首选无可行方案时再换另一手势，主测从 9 增至 14 组，其中 13 组的终点相对初始目标误差不超过 15 mm。首选直接达到该精度的为 7 组。换手策略没有放行的 78 组均算作未完成。','',
'同一个直立的圆柱绕轴转动不会改变轮廓，所以多次通过主要验证平移和视觉离散误差下的稳定性。物体有意分组选择，数据不能当作任意商品的成功概率。','',
'## 结果总表','','|范围|组数|固定两指|固定侧握|千问首选直接|交换选项直接|首选加预演|预演未放行时换手势|','|---|---:|---:|---:|---:|---:|---:|---:|']
for name,a in [('16 件',B),('6 种圆柱',C),('合计',A)]+[(t,[r for r in B if isup(r)==t]) for t in ['直立','横放','常规']]:
 L.append(line([name,len(a)]+score(a)))
L+=['','以下每件 6 组，前 16 件与额外测试圆柱分开。首次命中率的分母只包含恰好一种手势直接成功的起点。','',
'|物品|首选|交换选项|两指|侧握|首选直接|换序直接|预演|预演换手|','|---|---|---|---:|---:|---:|---:|---:|---:|']
for i in range(22):
 a=[v for v in A if v['i']==i];L.append(line([a[0]['name']]+[title(q) for q in a[0]['modes']]+score(a)))
L+=['','## 分开看选型和执行','']
for name,a in [('主测',B),('新圆柱',C)]:
 one=[r for r in a if ok(options(r)[0])!=ok(options(r)[1])]
 both=sum(ok(options(r)[0]) and ok(options(r)[1]) for r in a)
 L.append(f"- {name}仅一种手势直接成功 {len(one)} 组，千问选对 {sum(ok(options(r)[2]) for r in one)} 组。两种均通过 {both} 组，两种均失败 {len(a)-both-len(one)} 组。")
L+=['','## 16 件物品的完整代价','','时间为从视觉确定目标之后的配对轨迹计算时间均值，按已记录分支相加，排除相机、渲染和千问推理。未放行计未成功。','',
'|策略|搬运通过|再要求绝对误差≤15 mm|未执行|正式轨迹桌面违规|估算均值 ms|','|---|---:|---:|---:|---:|---:|']
for j,k in enumerate(['两指捏','侧握','千问首选直接','千问换序直接','首选加预演','无合格预演再换手']):
 z=[options(v)[j] for v in B]
 L.append(line([k,sum(map(ok,z)),sum(map(strict,z)),z.count(None),sum(map(desk,z)),round(st.mean(timecost(r,j) for r in B),1)]))
L+=['','## 如何复核','',
'1. 固定单指张握模板。侧握绕手部纵轴将掌面转为竖直，拇指在上，四指在侧，五指包覆。两指捏掌面向下，只闭合拇指与食指。两组均从上方靠近目标，侧握指最终掌面与包覆方向，并非水平插入。试验前用直径 60 和 18 mm 的独立校准圆柱固定两套参数。未按正式物品逐件调参。',
'2. 作为摆放条件，部分物体以直立和横放两种姿态各测 3 组，其余保持常规姿态测 6 组。16 件中 3 件使用厨房网格，其余为简化几何。圆柱高度 100 mm。使用相同随机种子 131307 和毫米级位置扰动，各物品共享偏移便于比较。',
'3. 两台正交相机的 MuJoCo 分割框估计物体中心和高度，俯视图仅作参考。抓取前采一次，共享给两组；没有在闭指途中重测。最大配对初始坐标差小于 0.01 mm。同一物品按名称选型，未给千问当前姿态。'+f"主测视觉中心误差中位数 {st.median(v['v']['err'] for v in B):.2f} mm。",
'4. 预演沿用第 08 轮逻辑，原位、X +5、X −5 mm 顺序试，抬升 250 ms 后保留对向接触且上升 40–60 mm 则放行。额外策略仅在三次均未放行时切换另一手势。利用配对分支离线计算，未让模型事后看答案。两种手势的腕姿在不同仿真副本初始化，未测真实腕部切换。',
'5. 手碰桌或物品压桌达到 4 mm 即中止。记录手物穿透但不限幅。两指捏要求拇指和食指接触，侧握要求拇指和其他至少一指接触。稳定窗口 41 次采样高度均为 90–110 mm，至少 39 次对向接触。抬升后还要求横移 X +100 mm 误差≤15 mm，途中高度≥90 mm，终点保持。另核对相对于抓取前物体位置 X +100 mm 的偏差，未执行释放。轻量替身与实物不同。',
'6. 配对视频均为物理重放，左两指右侧握。默认展示未经预演改位的两种实际执行。带微调的回放仅对有合格改位的一侧使用改位，其余保持直接执行。放行标记与直接轨迹应分开看。']
print('\n'.join(L[:11]+L[38:54]))
films=read('film')
assert set(r['idx']//6 for r in films)==set(range(22))
L+=['',f'包含 {len(films)} 段配对回放、{sum(len(t["pre"]) for v in A for t in v["rr"])} 次预演。复跑需要 Orin 上原 EdgeHarness 模型和仿真资产。备份 results 后依次 bash watch.sh predict、sim、render，Windows 运行 video.py 和 report.py。']
(dest/'MotionRuntime-13.md').write_text('\n'.join(L),encoding='utf8')
with (dest/'MotionRuntime-13.csv').open('w',encoding='utf-8-sig',newline='') as f:
 w=csv.writer(f)
 w.writerow(['编号','物品','宽mm','长mm','质量g','姿态','偏航','X偏移','Y偏移','视觉误差mm','千问','反序','两指直接','侧握直接','千问直接','反序直接','预演','预演后换手','两指预演改位mm','侧握预演改位mm','两指直接终点误差mm','侧握直接终点误差mm','换手策略终点误差mm'])
 for r in sorted(A,key=lambda r:r['idx']):
  v=options(r)
  w.writerow([r['idx'],r['name'],r['width'],r['length'],r['mass'],isup(r),*r['pose'][2:],r['v']['err'],*map(title,r['modes']),*map(label,v),*[z['shift'] for z in r['rr']],*[z['goal'] if ok(z) else '' for z in [v[0],v[1],v[5]]]])
for v in films:
 for frame in v['frames']:
  frame[-1]='data:image/jpeg;base64,'+base64.b64encode((d/frame[-1]).read_bytes()).decode()
page=Path('template.html').read_text(encoding='utf-8-sig').replace('__DATA__',json.dumps(A,ensure_ascii=False)).replace('__FILMS__',json.dumps(films,ensure_ascii=False))
(dest/'MotionRuntime-13.html').write_text(page,encoding='utf8')
Path('check.js').write_text(page.split('<script>')[1].split('</script>')[0],encoding='utf8')
subprocess.run(['node','--check','check.js'],check=True)
z=dest/'MotionRuntime-13.zip'
with zipfile.ZipFile(z,'w',8) as pack:
 for key in ['*.py','*.sh','template.html','results/*.*']:
  for p in Path('.').glob(key):pack.write(p)
 for suf in ['md','mp4','html','csv']:
  p=dest/('MotionRuntime-13.'+suf);pack.write(p,p.name)
assert zipfile.ZipFile(z).testzip() is None
print(len(films),z.stat().st_size)
