from summarize import *
import shutil
dest=Path.home()/'Downloads'
html="""<!doctype html><html lang=zh-CN><meta charset=utf-8><meta name=viewport content="width=device-width, initial-scale=1"><title>EdgeHarness · Orin 调度实验</title>
<style>body{font:16px/1.7 "Segoe UI","Microsoft YaHei",sans-serif;background:#f1f5f8;color:#143247;max-width:1140px;margin:auto;padding:30px}article{background:white;padding:20px;border-radius:12px;margin:12px 0;overflow:auto}section{display:grid;grid-template-columns:1fr 1fr;gap:12px}h1,h2,h3{margin:5px 0}small{color:#526777}b{color:#087767}i{display:block;background:#137b77;height:9px;border-radius:10px;margin-bottom:8px}td,th{padding:9px;border-bottom:1px solid #ccc;text-align:left}table{width:100%;white-space:nowrap}button{padding:9px 18px;border-radius:8px;border:1px solid #bbb;cursor:pointer;background:white}button.on{background:#155571;color:white}@media(max-width:760px){section{display:block}body{padding:10px}}</style>
<small>EDGEHARNESS　 /　 ORIN · CUDA　 /　 18 轮主实验</small><h1>三路视觉与连续改令</h1>
<p>3 × 640×360 RGB　·　1 kHz IMU　·　前后台混合计算　·　合成输入与 CUDA 计算，非真实模型推理</p>
<button onclick="update(0)">30 Hz</button> <button onclick="update(1)">90 Hz</button>
<section id=charts></section><article id=table></article>
<article><h3>如何读这些数据</h3>按时率覆盖全部输入，丢弃帧不算成功。帧龄分位数只包含已处理帧。每个模式累计 15 次改令，P95 接近最大值。控制超期以唤醒延迟超过 1 ms 计，每组共 15000 次。三组后台均完成 2700 个块。<p>基础策略引入共享帧、推理合并、工作区复用和前缀缓存。完整策略再加入提前规划、块间取消、最新帧优先、资源预算变化和控制探针分核。各项策略同时改变，不能拆分归因。</p></article>"""
import json
html+='<script>const data='+json.dumps(rows)+""";
function update(i){
document.querySelectorAll('button').forEach((b,j)=>b.className=j==i?'on':'');
let r=data.slice(i*3,i*3+3),names=['直连','基础','完整'];
document.getElementById('charts').innerHTML=[['on_time','视觉按时率','%'],['age99','帧龄 P99','ms'],['change95','改令至新计划 P95','ms'],['chain95','任务链 P95','ms']].map(([k,title,u])=>'<article><h3>'+title+'</h3>'+r.map((x,j)=>names[j]+'　<b>'+x[k]+' '+u+'</b><i style="width:'+100*x[k]/(k=='on_time'?100:Math.max(...r.map(y=>y[k])))+'%;background:'+['#8da0aa','#3a75ae','#137b77'][j]+'"></i>').join('')+'</article>').join('');
document.getElementById('table').innerHTML='<table><tr><th>策略</th><th>丢弃 / 总组</th><th>工作区分配</th><th>协作取消</th><th>峰值 RSS 均值</th><th>控制超期</th></tr>'+r.map((x,j)=>'<tr><td>'+names[j]+'</td><td>'+x.drop+' / '+x.frames+'</td><td>'+x.alloc+'</td><td>'+x.cancel+'</td><td>'+x.rss+' MiB</td><td>'+x.miss+'</td></tr>').join('')+'</table>'}
update(1)</script>"""
wake=[]
for j in range(2):
 g=[json.loads((base/f'wake_{i}_{j}.json').read_text()) for i in range(3)]
 wake.append([sum(r['miss'] for r in g),avg([r['tick_cpu'] for r in g]),avg([r['on_time'] for r in g]),avg([r['jitter99'] for r in g])])
print(wake)
msg=f"90 Hz 补测，每组 15000 次。普通唤醒与提前 150 微秒唤醒后忙等相比，超期次数 {wake[0][0]} → {wake[1][0]}，P99 均值 {wake[0][3]} → {wake[1][3]} ms，探针 CPU 占单核比例 {wake[0][1]}% → {wake[1][1]}%，视觉按时率 {wake[0][2]}% → {wake[1][2]}%。独立批次，运行 bash wake.sh 复现。"
with (base/'report.md').open('a',encoding='utf8') as f:f.write('\n\n## 控制探针补测\n\n'+msg)
(dest/'EdgeHarness-Orin.html').write_text(html+'<article><h3>控制探针补测</h3>'+msg+'</article>',encoding='utf8')
shutil.copy(base/'report.md',dest/'EdgeHarness-Orin.md')

