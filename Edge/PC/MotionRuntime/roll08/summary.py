from pathlib import Path
import statistics as st,zipfile,json,csv,base64,subprocess
out=Path.home()/'Downloads'
d=Path('results')
def read(k):return list(map(json.loads,(d/(k+'.jsonl')).read_text(encoding='utf8').splitlines()))
P,E,W,B,A=map(read,['pre','eval','wide','budget','asks'])
assert [len(x) for x in [P,E,W,B]]==[72,72,6,108]
assert all(p['idx']==e['idx']==i for i,(p,e) in enumerate(zip(P,E)))
def ok(v):return bool(v and v['status']=='成功')
def metric(pairs):
 b=sum(ok(x) for x,y in pairs);n=sum(ok(y) for x,y in pairs);got=sum(not ok(x) and ok(y) for x,y in pairs);lost=b+got-n
 return [b,n,got,lost,sum(y is None for x,y in pairs),sum(y is not None and y['status'] in ['手碰桌','物压桌'] for x,y in pairs)]
def pairs(pol,es):
 return [(e['vals']['0'],e['vals'].get(str(e['sel'][pol]))) for e in es]
def line(l):return '|'+ '|'.join(map(str,l))+'|'
L=['# MotionRuntime 08 · 闭指前多候选预演','',
'## 固定轨迹与改位对照','',
'Orin MuJoCo 单进程。复用 07 的六件横放物品、三种指组、两档高度共 36 种组合，再对每个物品加一次水平位置扰动，各指组和高度共用扰动。原位结果与 07 搬运通过标记逐项比对。seed 807，X/Y 独立取 −10 至 +10 mm 整数。','',
'在张手下降后复制状态。依次试原位、X ±5、Y ±5、Z ±5、X ±20 mm。改位通过 160 ms 腕部运动完成，不瞬移。闭指 500 ms，稳定 100 ms，模拟 100 mm 抬升的前 250 ms。每 5 ms 检查手碰桌和物品压桌达到 4 mm，闭合后检查拇指与其他手指共同接触。越界或缺少共同接触即终止副本。手与物体穿透只记录。','',
'预演排名优先保持共同接触，其次物品升高接近 50 mm，再看闭指末对向接触次数、水平偏移和编号。千问从排名前 3 中按预演高度、接触和偏移选一个，候选展示按编号排列。无候选时不执行。早停策略按固定顺序取首个仍夹持且升高 40–60 mm 的候选。对照表的早停开销由同批候选实测时间累加，另用 108 组在线验证。','',
'预演和千问选择保存后，从相同状态独立执行原位及每个未淘汰候选。按编号复用同一验证结果。末段 41 个采样高度均需 90–110 mm，至少 39 个对向接触。横移从抬升末态算起，目标 X +100 mm，水平误差不超过 15 mm，途中高度至少 90 mm，末段仍稳定。未验证绝对落点和放置。','',
'|组别|策略|原位成功|策略成功|找回|损失|未执行|执行中桌面违规|','|---|---|---:|---:|---:|---:|---:|---:|']
for e in E:e['sel']['budget']=e['sel']['adaptive'] if e['stopN']<=3 else None
for label,es in [('原始36',E[:36]),('扰动36',E[36:]),('合计72',E)]:
 for pol,title in [('fixed','原位'),('rule','预演排名'),('qwen','预演+千问'),('adaptive','首个合格'),('budget','前三早停')]:
  L.append(line([label,title]+metric(pairs(pol,es))))
full=[sum(v['ms'] for v in p['seq']) for p in P]
early=[sum(v['ms'] for v in p['seq'][:e['stopN']]) for p,e in zip(P,E)]
limited=[sum(v['ms'] for v in p['seq'][:min(3,e['stopN'])]) for p,e in zip(P,E)]
L+=['',f'在相同 72 组上仅搜索前三项，均值 {st.mean(limited):.1f} ms，较九候选节省 {100*(1-sum(limited)/sum(full)):.1f}%。',f'九候选累计预演耗时均值 {st.mean(full):.1f} ms，中位 {st.median(full):.1f} ms。首个合格均值 {st.mean(early):.1f} ms，节省 {100*(1-sum(early)/sum(full)):.1f}%。不含初始定位、模型和正式执行。千问实际调用 {len(A)} 次，首次 {A[0]["ms"]:.1f} ms，其余中位 {st.median(r["ms"] for r in A[1:]):.1f} ms。','',
'## 独立扰动复测','',
'seed 81242，三批新扰动。预演预算上限缩至原位、X +5、X −5 mm，遇首个合格即执行，否则停下。这里不调用千问。每组另跑原位。未执行计入任务未完成，不能算作成功。','',
'|批次|原位成功|策略成功|找回|损失|未执行|执行中桌面违规|','|---|---:|---:|---:|---:|---:|---:|']
for k in ['a','b','c','合计']:
 bb=[r for r in B if k=='合计' or r['split']==k]
 L.append(line([k]+metric([(r['base'],r['live']) for r in bb])))
L+=['',f'累计预演 {sum(len(r["seq"]) for r in B)} 条。预演决策均值 {st.mean(r["ms"] for r in B):.1f} ms，中位 {st.median(r["ms"] for r in B):.1f} ms。固定策略中 {sum(r["base"]["status"] in ["手碰桌","物压桌"] for r in B)} 次发生桌面违规。','',
'## 扩大搜索','',
'六物品原高度五指，X、Y 各按 −40、−20、0、20、40 mm 全交叉，共 150 条。以原位为起点执行同一段改位动作。下表列出实际搬运通过的相对改位。','']
for r in W:L.append(f"- {r['item']}　{r['good'] or '无'}")
L+=['','副本与验证均使用同一物理引擎、同一初态与参数。受测物品多为简化几何，扰动是定位误差，不是新物品。未对照真机。复跑依赖原 Orin 工程及资产，备份 results 后依次 bash watch.sh 加 rol、select08、verify、wide、budget、movie。']
L+=['','## 时延与结论','',
'新扰动 108 组从闭指前计，原位尝试平均计算 103.5 ms，三项方案含预演及获准执行平均 294.6 ms。两者都不含定位、视觉或实际硬件时延，原位有大量提前失败。节省 71.1% 仅相对九项预演。编号 0、1、2 分别是原位、X +5、X −5 mm。','',
'回放是原高度棉花糖二指。原位未抬起，向 X 负向调整 5 mm 后，物品抬升并相对抬升末态横移，误差 3.09 mm。相对最初位置加 100 mm 的目标仍偏约 18.1 mm。新增扰动没有复现净收益。建议保留三项策略做仿真筛查，不能推断千问贡献或跨物体泛化。']
(out/'MotionRuntime-08.md').write_text('\n'.join(L),encoding='utf8')

def name(v):return v['status'] if v else '未执行'
with (out/'MotionRuntime-08.csv').open('w',encoding='utf-8-sig',newline='') as f:
 w=csv.writer(f)
 w.writerow(['批次','物品','手型','高度mm','初始偏移mm','原位','九项排名','千问选择','九项早停','三项早停','三项编号','三项预演ms'])
 for e,v in zip(E,limited):
  w.writerow([e['split'],e['item'],e['grip'],e['dz'],e['noise']]+[name(e['vals'].get(str(e['sel'][k]))) for k in ['fixed','rule','qwen','adaptive','budget']]+[e['sel']['budget'],round(v,2)])
 for r in B:
  w.writerow([r['split'],r['item'],r['grip'],r['dz'],r['noise'],name(r['base']),'','','',name(r['live']),r['selected'],r['ms']])

frames=json.loads((d/'frames.json').read_text())
images=b''.join((d/f[-1]).read_bytes() for f in frames+[frames[-1]]*8)
subprocess.run(['ffmpeg','-loglevel','error','-y','-f','image2pipe','-framerate','6','-vcodec','mjpeg','-i','-','-c:v','libx264','-pix_fmt','yuv420p','-movflags','+faststart',str(out/'MotionRuntime-08.mp4')],input=images,check=True)
for f in frames:f[-1]='data:image/jpeg;base64,'+base64.b64encode((d/f[-1]).read_bytes()).decode()
page="""<!doctype html><html lang=zh><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>MotionRuntime 08 · 预演改位</title>
<style>body{margin:4vh auto;padding:0 3%;max-width:1000px;background:#101920;color:#edf6ff;font:16px/1.7 system-ui}small,p{color:#adbac7}div{display:flex;gap:14px;align-items:center}b{flex:1;text-align:center}b+ b{color:#64dfc8}button{font:inherit;background:#244357;color:white;padding:6px 14px;border:0;border-radius:7px;cursor:pointer}img,input{width:100%;accent-color:#67dec2;margin:10px 0}h2{margin:7px 0}</style>
<small>ORIN　/　MUJOCO　/　MOTIONRUNTIME 08</small>
<h2>同一起点 · 棉花糖二指抓取</h2>
<div><b>原位闭指</b><b>预演后沿 X 轴移动 −5 mm</b></div>
<img id="pic"><div><b id="left"></b><b id="right"></b></div>
<input id="bar" type="range" min="0" value="0">
<div><button id="play">慢放</button><button id="back">上一帧</button><button id="next">下一帧</button><button id="end">末帧</button><span id="clock"></span></div>
<p>为对齐闭指时刻，左图开始时停留 160 ms，抬升失败后停在末帧。右图在仿真中实际执行了改位。时间轴不含预演计算。此次横移从抬升后计，误差 3.09 mm，未测试放置。</p>
<script>
const frames=DATA,el=id=>document.getElementById(id);let n=0,t=null;
function pause(){clearInterval(t);t=null;el('play').textContent='慢放'}
function show(i){n=Math.min(frames.length-1,Math.max(0,i));let [ms,l,r,pic]=frames[n];el('pic').src=pic;el('left').textContent='升高 '+l.toFixed(1)+' mm';el('right').textContent='升高 '+r.toFixed(1)+' mm';el('bar').value=n;el('clock').textContent=ms+' ms';if(n===frames.length-1)pause()}
el('bar').max=frames.length-1;el('bar').oninput=()=>{pause();show(+el('bar').value)};el('back').onclick=()=>{pause();show(n-1)};el('next').onclick=()=>{pause();show(n+1)};el('end').onclick=()=>show(frames.length-1);el('play').onclick=()=>{if(t)return pause();if(n===frames.length-1)show(0);el('play').textContent='暂停';t=setInterval(()=>show(n+1),165)};show(frames.length-1)
</script></html>""".replace('DATA',json.dumps(frames))
(out/'MotionRuntime-08.html').write_text(page,encoding='utf8')
Path('check.js').write_text(page.split('<script>')[1].split('</script>')[0],encoding='utf8')
subprocess.run(['node','--check','check.js'],check=True)
z=out/'MotionRuntime-08.zip'
with zipfile.ZipFile(z,'w',8) as pack:
 for k in ['*.py','*.sh','results/*.*']:
  for v in Path('.').glob(k):pack.write(v)
 for suf in ['csv','md','html','mp4']:
  p=out/('MotionRuntime-08.'+suf);pack.write(p,p.name)
assert zipfile.ZipFile(z).testzip() is None

