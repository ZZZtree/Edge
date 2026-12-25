"""Build an offline comparison view from the two recorded Orin runs."""
from pathlib import Path
import csv
import json
base=Path(__file__).resolve().parent
sets={}
for name,p in [('64','run-NlmVQ5Is'),('32','run-0vKvP0Fc')]:
    def rows(file):
        with (base/p/file).open(encoding='utf-8',newline='') as f:
            return list(csv.DictReader(f))
    sets[name]=dict(summary=rows('summary.csv'), series=[
        [int(r['trial']),r['mode'],r['task'],float(r['release_ms']),
         round(float(r['end_ms'])-float(r['release_ms']),3)]
        for r in rows('requests.csv') if r['mode']!='solo'])
html="""<!doctype html><html lang="zh"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>EdgeHarness · Orin 实测</title>
<style>
*{box-sizing:border-box}body{background:#f2f4f6;color:#172637;font:15px/1.6 system-ui,"Microsoft YaHei",sans-serif;margin:auto;padding:30px 5%;max-width:1280px}
header{display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:10px}h1{font-size:clamp(25px,3vw,39px);line-height:1.2;margin:12px 0}h2{font-size:18px;margin:0 0 12px}
small{letter-spacing:1.1px;color:#316674;font-weight:700}section{border:1px solid #d9e0e5;background:white;border-radius:14px;padding:22px;margin-top:18px;overflow:auto}
table{width:100%;border-collapse:collapse;white-space:nowrap;font-variant-numeric:tabular-nums}td,th{text-align:right;padding:12px 9px;border-bottom:1px solid #e4e8ec}th{color:#53657a;font-weight:500;font-size:13px}td:first-child,th:first-child{text-align:left}tr:last-child td{border:0}
select{background:white;padding:8px 12px;border:1px solid #bdcbd5;color:#172637;border-radius:6px;font-size:14px}
p{margin:8px 0;color:#516274}b{font-weight:650}#caption{color:#173944}svg{display:block;width:100%;min-width:600px;font:12px system-ui}.dot{display:inline-block;width:10px;height:10px;background:currentColor;border-radius:50%;margin-right:7px}
footer{font-size:13px;color:#5c6977;margin:22px 0}
</style>
<header><div><small>EDGEHARNESS &nbsp; / &nbsp; JETSON AGX ORIN 64 GB · MAXN</small>
<h1>多模型并发时，谁在等待？</h1></div><label>预填充分块　<select id="chunk"><option>64</option><option>32</option></select> token</label></header>
<p>Qwen3.5-9B Q4_K_M　·　YOLOX-S　·　宇树 G1 速度策略　·　Vosk 中文离线识别</p>
<section><h2>三种执行方式的实机对照</h2><table><thead><tr><th>执行方式</th><th>运动 P99</th><th>运动超时 / 1350</th><th>视觉 P99</th><th>视觉超时 / 819</th><th>平均首 token</th><th>解码 token/s</th><th>平均语音耗时</th></tr></thead><tbody id="tb"></tbody></table>
<p id="caption"></p><p>耗时单位为 ms。各模式合并三轮请求。运动截止时间 20 ms，视觉截止时间 33 ms。直接并发始终整段处理 512 个输入 token。</p></section>
<section><header><h2>逐请求延迟与截止时间</h2><div><select id="task"><option value="vision">YOLOX-S 视觉</option><option value="policy">G1 运动策略</option></select> <select id="rep"><option value="0">第 1 次</option><option value="1">第 2 次</option><option value="2">第 3 次</option></select></div></header>
<div id="plot"></div><p>各行横轴为计划到达时间。纵轴为对数刻度的延迟，红色虚线是截止时间。灰色竖线表示 Qwen 请求到达。悬停数据点可查看单次延迟。</p></section>
<footer>两组独立实测，各 9 轮 × 9 秒。每轮 3 次语音和 3 次语言请求，固定输入回放。未测机器人闭环、传感器采集和检测后处理。页面数据来自 requests.csv 与 summary.csv。</footer>
<script>
const runs=DATA_PLACEHOLDER;
const $=id=>document.getElementById(id);
const labels=['直接并发','只分块','分块 + 让行'],colors=['#b4531a','#2762ae','#007668'],modes=['direct','chunk','harness'];
function draw(){
const run=runs[$('chunk').value], task=$('task').value,rep=+$('rep').value;
function get(i,t){return run.summary.find(x=>x.mode===modes[i]&&x.task===t)}
const fmt=x=>(+x).toFixed(2);
$('tb').innerHTML=modes.map((m,i)=>{
let p=get(i,'policy'),v=get(i,'vision'),l=get(i,'llm'),a=get(i,'asr');
return '<tr><td style="color:'+colors[i]+'"><i class="dot"></i>'+labels[i]+'</td>'+[fmt(p.p99_ms),p.misses,fmt(v.p99_ms),v.misses,fmt(l.ttft_mean_ms),fmt(l.decode_tps),fmt(a.mean_ms)].map(x=>'<td>'+x+'</td>').join('')+'</tr>'
}).join('');
let d=get(2,'llm').ttft_mean_ms-get(0,'llm').ttft_mean_ms;
$('caption').textContent='与直接并发相比，完整 Harness 的运动超时从 '+get(0,'policy').misses+' 次变为 '+get(2,'policy').misses+' 次，视觉超时从 '+get(0,'vision').misses+' 次变为 '+get(2,'vision').misses+' 次，平均首 token 耗时变化 '+(d>=0?'+':'')+fmt(d)+' ms。';
let s='<svg viewBox="0 0 1040 490">',x=t=>100+t/10;
function line(x,y,X,Y,c,d=''){s+='<line x1="'+x+'" y1="'+y+'" x2="'+X+'" y2="'+Y+'" stroke="'+c+'" stroke-dasharray="'+d+'"/>'}
function text(x,y,t,c='#607283'){s+='<text x="'+x+'" y="'+y+'" fill="'+c+'">'+t+'</text>'}
modes.forEach((m,i)=>{
let a=run.series.filter(r=>r[1]===m&&r[2]===task),trial=[...new Set(a.map(r=>r[0]))][rep];a=a.filter(r=>r[0]===trial);
let y=v=>144+i*155-29*Math.log10(Math.max(.1,v)*10);
text(3,21+i*155,labels[i],colors[i]);text(3,39+i*155,'轮次 '+trial);
for(let t of [0.1,1,10,100,1000]){line(100,y(t),1000,y(t),'#e8edef');text(70,y(t)+4,t)}
for(let t of [100,3100,6100])line(x(t),y(.1),x(t),y(1000),'#bcc6d1','3,3');
let dl=task==='vision'?33:20;line(100,y(dl),1000,y(dl),'#c6384b','6,4');text(1005,y(dl)+4,dl,'#c6384b');
s+='<polyline fill="none" stroke="'+colors[i]+'" stroke-width="1.3" points="'+a.map(r=>x(r[3])+','+y(r[4])).join(' ')+'"/>';
for(let r of a)s+='<circle cx="'+x(r[3])+'" cy="'+y(r[4])+'" r="2" fill="'+colors[i]+'"><title>'+r[3]+' ms / 延迟 '+r[4]+' ms</title></circle>';
});
for(let k=0;k<=9;k++)text(96+100*k,479,k+'s');$('plot').innerHTML=s+'</svg>';
}
document.querySelectorAll('select').forEach(el=>el.onchange=draw);draw();
</script></html>"""
(base/'EdgeHarness.html').write_text(html.replace('DATA_PLACEHOLDER',json.dumps(sets,separators=(',',':'))),encoding='utf8')
