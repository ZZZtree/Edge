"""Build the offline, interactive report next to the three measured runs."""
from pathlib import Path
import csv, json
from analysis import analyze,read
data={}
for folder in ['compare','ablation','pressure']:
    root=Path(folder)
    metrics=analyze(root)
    rows=read(root/'requests.csv')
    for code,m in metrics.items():
        m['late']=m['g1_miss']+m['yolox_miss']
        m['n']=m['g1_n']+m['yolox_n']
        m['lines']=[]
        for t in read(root/'ledger.csv'):
            if t['mode']!=code:continue
            points=[(r['task'],int(r['release']),round(float(r['end'])-float(r['release']),2))
                    for r in rows if r['trial']==t['trial'] and r['task'] in ['g1','yolox']]
            m['lines'].append(points)
    data[folder]=metrics
page=r'''<!doctype html>
<html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>EdgeHarness ｜ Orin 多模型实测</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#f4f6f6;color:#152f38;font:15px/1.6 system-ui,"Microsoft YaHei",sans-serif;font-variant-numeric:tabular-nums}
main{max-width:1160px;margin:auto;padding:32px 24px 52px}
header,section{padding:25px 30px;border:1px solid #dce4e6;background:white;border-radius:17px;margin:16px 0}
header{background:#103440;color:white;border:none;padding:32px}p{margin:8px 0}header p{color:#c4dadc}small{font:600 12px monospace;letter-spacing:1.5px;color:#70e5c0}
h1{font-size:clamp(24px,4vw,36px);line-height:1.36;margin:12px 0}h2{font-size:19px;margin:0}
.flex,nav,.legend{display:flex;align-items:center;flex-wrap:wrap;gap:12px;justify-content:space-between}
nav,.legend{justify-content:start}button,select{padding:9px 15px;background:white;border:1px solid #ccd8da;border-radius:8px;font:inherit;color:inherit;cursor:pointer}
button[aria-pressed=true]{background:#126c65;color:white;border-color:#126c65}
#cards{display:grid;grid-template-columns:repeat(3,1fr);gap:14px;margin:16px 0}
article{border-radius:14px;border:1px solid #dee6e6;background:white;padding:16px 22px}
strong{display:block;font-size:27px;letter-spacing:-.5px;margin:4px 0;color:#126c65}
.dim,article,.legend{color:#4d6871;font-size:14px}.bar{display:grid;grid-template-columns:145px 1fr 86px;gap:14px;align-items:center;margin:13px 0}
.track{background:#eff4f5;border-radius:4px;overflow:hidden}.fill{background:#248e83;height:16px}.bar:first-child .fill{background:#758b99}
b{font-weight:600}.bar b{text-align:right}
table{border-collapse:collapse;width:100%;white-space:nowrap;font-size:14px;text-align:right}
td,th{padding:12px 10px;border-bottom:1px solid #e0e8e9}td:first-child,th:first-child{text-align:left}
th{background:#f0f6f5}tr:hover{background:#f7fafb}.scroll{overflow:auto;margin:14px 0}
.alert{color:#b44927}svg{width:100%;display:block;margin-top:12px;min-width:640px}
.note{padding:12px 18px;border-left:3px solid #1f9083;background:#edf7f3;margin-top:18px}
@media(max-width:700px){main{padding:10px}#cards{grid-template-columns:1fr;gap:8px}section,header,article{padding:16px}.bar{grid-template-columns:120px 1fr 68px;gap:5px;font-size:13px}strong{font-size:21px;display:inline;margin-left:10px}button,select{font-size:13px;padding:8px}}
</style>
<main><header><div class="flex"><small>EDGEHARNESS &nbsp; / &nbsp; 1.0</small><small>JETSON AGX ORIN · 64 GB</small></div>
<h1>四个模型并发，控制和视觉能否按时完成？</h1>
<p>Unitree G1 每 20 ms 运行一次，YOLOX-S 每 33 ms 运行一次。Vosk 中文转写和 Qwen3.5-9B 每 3 秒各运行一次。</p>
<p>实机离线回放 · 512 个输入 token · 贪心生成 16 个 token · MAXN</p></header>
<nav><button data-run="compare">有无 Harness</button><button data-run="ablation">分项优化</button><button data-run="pressure">缓存压力</button></nav>
<div id="cards"></div>
<section><div class="flex"><h2 id="title"></h2><select id="metric" aria-label="切换指标"></select></div>
<p class="dim" id="desc"></p><div id="bars"></div><div id="note" class="note"></div></section>
<section><div class="flex"><h2>周期任务响应时间</h2><div><select id="mode" aria-label="执行模式"></select> <select id="trial" aria-label="轮次"></select></div></div>
<div class="legend"><b style="color:#12796d">● G1</b><b style="color:#4e65af">● YOLOX-S</b><span>横轴为计划到达时间（秒），纵轴为响应时间（ms，对数刻度）。悬停查看单次耗时。</span></div>
<div class="scroll" id="plot"></div></section>
<section><h2>各模式实测值</h2><div class="scroll"><table><thead><tr><th>模式</th><th>G1 P99</th><th>视觉 P99</th><th>超时次数<br>运动 / 视觉</th><th>首 token</th><th>命中首 token</th><th>解码 t/s</th><th>ASR</th><th>三路功率 W</th><th>EMC %</th></tr></thead><tbody id="body"></tbody></table></div>
<p class="dim">时延单位为 ms。P99 按模式合并全部请求后取最近秩。首 token 和 ASR 均为从计划到达起算的平均值。超时的请求仍计入完成量。破折号表示无样本。</p>
<p class="dim">三路功率取 tegrastats 中 GPU_SOC、CPU_CV、SYS_5V 三路读数之和的均值。每组能耗按各轮平均功率乘时长再除以组数估算，每组含约 3 秒周期任务和各一次语音与语言推理。EMC 为相对利用率。</p></section>
<section><h2>如何选择</h2><p>控制和视觉优先时，先用 f 固定 32 分块。对话有大段稳定前缀时，可尝试 t，并持续监控视觉超时。整段与分块在部分输入上产生不同 token，不能据此断言语义等价。</p><p class="dim">运动为合成观测，视觉和音频为固定样本。所有模型均在板端执行，不连接电机。每个配置仅做短时测量，跨批次数据请分开解读。</p></section>
</main>
<script>
const D=DATA_HERE;
const $=id=>document.getElementById(id),fmt=v=>v==null?'—':v.toFixed(2);
const labels={yolox_p99:'视觉 P99（ms）',g1_p99:'运动 P99（ms）',late:'周期任务超时次数',ttft:'平均首 token（ms）',cold:'未命中或无缓存首 token（ms）',voice:'平均语音转写（ms）',tps:'解码速度（token/s）',joules:'每组能耗估算（J）',watts:'三路平均功率（W）',temp:'最高结温（℃）'};
const info={
compare:['直接并发与统一调度','b 和 c 由四条独立线程直接调用模型。f 使用异步队列，k 加前缀缓存，t 再加 TensorRT 计算图。','先比较 b 与 c 看分块收益，再比较 c 与 f 看调度器的增量。k 与 t 每轮都是一次冷请求、两次命中。'],
ablation:['同一队列下的七种配置','d 整段提交。以 f 为参照，a、g、l、k 分别启用自适应策略、计算图、源码补丁、前缀缓存。x 组合开启。','x 包含协作让行、32 或 64 分块与功率反馈。计算图只作用于两路 TensorRT。跳过中间回传只作用于 Qwen 的非末尾预填充块。'],
pressure:['两个前缀交替访问','每个前缀状态约 62.26 MiB，缓存预算 64 MiB，每种模式一轮四次生成。','k 在这轮发生 3 次淘汰、0 次命中。开启缓存前应检查工作集能否放得下。']};
let run='compare';
function bars(){
 let k=$('metric').value,list=Object.entries(D[run]),max=Math.max(1,...list.map(([,v])=>v[k]));
 $('bars').innerHTML=list.map(([id,v])=>'<div class="bar"><span>'+id+' · '+v.name+'</span><div class="track"><div class="fill" style="width:'+100*v[k]/max+'%"></div></div><b>'+(k=='late'?v[k]:fmt(v[k]))+'</b></div>').join('');
}
function plot(){
 let pts=D[run][$('mode').value].lines[+$('trial').value],xmax=run=='pressure'?12000:9000;
 let x=t=>58+900*t/xmax,y=v=>253-230*Math.log10(1+v)/Math.log10(1001);
 let s='<svg viewBox="0 0 990 282" role="img" aria-label="每个周期请求的响应时间">';
 for(let v of [0,1,5,20,33,100,500,1000]){
  s+='<path d="M58 '+y(v)+'h900" stroke="'+([20,33].includes(v)?'#c68069':'#dbe5e9')+'" stroke-dasharray="4 3"/><text x="47" y="'+(y(v)+4)+'" text-anchor="end" font-size="12">'+v+'</text>';
 }
 for(let t=0;t<=xmax;t+=1000)s+='<text x="'+x(t)+'" y="276" text-anchor="middle" font-size="13">'+t/1000+'</text>';
 for(let [task,t,v] of pts){
 let g=task=='g1';
 s+='<circle cx="'+x(t)+'" cy="'+y(v)+'" r="2.3" opacity=".8" fill="'+(g?'#12796d':'#4e65af')+'"><title>'+task+' · '+t+' ms → '+v+' ms</title></circle>';
 }
 $('plot').innerHTML=s+'</svg>';
}
function show(key){
 run=key;let list=Object.entries(D[run]),a=list[0][1];
 document.querySelectorAll('button').forEach(b=>b.setAttribute('aria-pressed',b.dataset.run===key));
 [$('title').textContent,$('desc').textContent,$('note').textContent]=info[key];
 $('cards').innerHTML=[['每种模式',a.trials+' 轮'],['每种模式周期请求',a.n+' 次'],['每种模式 Qwen 请求',a.qwen_n+' 次']].map(([k,v])=>'<article>'+k+'<strong>'+v+'</strong></article>').join('');
 $('mode').innerHTML=list.map(([k,v])=>'<option value="'+k+'">'+k+' · '+v.name+'</option>').join('');
 $('trial').innerHTML=a.lines.map((_,i)=>'<option value="'+i+'">第 '+(i+1)+' 轮</option>').join('');
 $('body').innerHTML=list.map(([k,v])=>'<tr><td>'+k+' · '+v.name+'</td><td>'+fmt(v.g1_p99)+'</td><td>'+fmt(v.yolox_p99)+'</td><td class="'+(v.late?'alert':'')+'">'+v.g1_miss+' / '+v.yolox_miss+'</td>'+[v.ttft,v.hit,v.tps,v.voice,v.watts,v.emc].map(z=>'<td>'+fmt(z)+'</td>').join('')+'</tr>').join('');
 bars();plot();
}
$('metric').innerHTML=Object.entries(labels).map(([k,v])=>'<option value="'+k+'">'+v+'</option>').join('');
$('metric').onchange=bars;$('mode').onchange=$('trial').onchange=plot;
document.querySelectorAll('button').forEach(b=>b.onclick=()=>show(b.dataset.run));show(run);
</script></html>'''
Path('EdgeHarness-1.0.html').write_text(page.replace('DATA_HERE',json.dumps(data,ensure_ascii=False,separators=(',',':'))),encoding='utf8')
