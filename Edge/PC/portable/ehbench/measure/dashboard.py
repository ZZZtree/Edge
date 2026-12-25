from analyze import *
data=read('metrics.json')
dest=Path.home()/'Downloads'
template="""<!doctype html><html lang=zh-CN><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>EdgeHarness 资源消融</title>
<style>
body{max-width:1260px;margin:auto;padding:24px 4%;font:15px/1.7 "Segoe UI","Microsoft Yahei",sans-serif;color:#143043;background:#f0f4f7}article{padding:20px;background:white;border-radius:12px;margin:14px auto;overflow:auto}small{color:#51687a}table{width:100%;white-space:nowrap;border-collapse:collapse}th,td{text-align:right;padding:8px;border-bottom:1px solid #d7e2e6;font-variant-numeric:tabular-nums}th:first-child,td:first-child{text-align:left}tr:hover{background:#eef9f6}h2{font-size:19px;margin:3px 0}h1{margin:0}button,select{padding:7px 11px;border-radius:6px;font:inherit;background:white;border:1px solid #c4d3dd;cursor:pointer}.row{display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap}b{color:#00796b}.line{display:grid;grid-template-columns:140px 1fr 110px 90px;align-items:center;gap:8px;margin:8px 0}.line em{text-align:right;font-style:normal}.line div{background:#eef2f4;height:12px}.line i{display:block;height:100%;background:#4b82ab}summary{cursor:pointer}
</style>
<small>EDGEHARNESS / ORIN　·　合成负载 39 轮　·　真实模型 24 对请求</small>
<h1>资源开销与数据新鲜度</h1>
<p>每个配置重复三轮，每轮 4 秒。下方“关闭”表示只关一项，百分比为相对完整组的变化。切换负载查看最新帧淘汰的压力测试。</p>
<article><div class=row><h2>单项消融</h2><div><select id=hz onchange="draw()"><option>90</option><option>180</option><option>360</option></select> Hz　<select id=metric onchange="draw()"></select></div></div><div id=chart></div></article>
<article><h2>功耗与计算</h2><div id=power></div><small>功率为三个 INA3221 通道的读数之和，未扣除空闲功耗。CUDA Event 记录提交区间，单位 ms。逻辑流量为算子读写估算，不代表物理 DRAM 带宽。</small></article>
<article><h2>调度与内存</h2><div id=runtime></div><small>唤醒迁移为相邻采样所在 CPU 的变化。RSS 含解释器与驱动映射，不能与缓存峰值直接相加。AoI 是当前时刻距最新可用结果对应采样时刻的间隔。</small></article>
<article><h2>真实 Qwen3.5-9B 前缀实验</h2><p>档位 0/1/2 为原 128 上限的短、中、长前缀，3 为上限 256 的同一长前缀。TTFT 单位 ms。每对输入完全相同，先使用新系统前缀，再重复请求。查看 saved2 确认复用。能量为短请求窗口采样估值，固定先后顺序可能受预热影响。</p><div id=q></div></article>
<script>
let [data,pairs]=PAYLOAD;
let labels={rail_W:'三路功率 W',J:'总能量 J',J_chain:'每链 J',gpu_soc_W:'GPU+SoC W',cpu_cv_W:'CPU+CV W',sys5_W:'5V W',peak_W:'峰值 W',gpu_ms:'CUDA ms',vision_ms:'视觉 ms',bg_ms:'后台 ms',old_ms:'旧规划 ms',gr3d:'GPU 负载 %',temp_max:'最高温 °C',kernels:'计算块',vision_blocks:'视觉块',old_blocks:'旧规划块',issued_MiB:'逻辑流量 MiB',rate_MiBs:'逻辑 MiB/s',cache:'缓存 MiB',rss:'RSS MiB',evictions:'淘汰次数',switches:'主进程切换',tick_moves:'唤醒迁移',cpu_s:'主进程 CPU 秒',miss:'超期次数',threads:'主进程线程',on_time:'按时率 %',drop:'丢帧组',aoi:'平均 AoI ms',aoi99:'AoI P99 ms',gap:'最大断更 ms',chain:'任务链 ms',change:'改令 ms',fps:'处理组/s',key:'请求 ID',stage:'档位',emitted:'输出 token',saved2:'重复复用 token',cold:'首次 TTFT',hot:'重复 TTFT',J1:'首次 J',J2:'重复 J',match:'输出一致'};
let names={full:'完整组',ahead:'关闭提前规划',bg:'关闭后台分块',merge:'关闭同帧合并',prefix:'关闭前缀折扣',cancel:'关闭协作取消',budget:'关闭动态预算',pin:'关闭绑核',latest:'关闭最新帧淘汰'};
let $=id=>document.getElementById(id);
$('metric').innerHTML=Object.keys(labels).filter(k=>k in data[0]).map(k=>'<option value="'+k+'">'+labels[k]+'</option>').join('');
function table(id,rows,ks){$(id).innerHTML='<table><tr><th>配置</th>'+ks.map(k=>'<th>'+labels[k]+'</th>').join('')+'</tr>'+rows.map(r=>'<tr><td>'+(names[r.off]||r.key)+'</td>'+ks.map(k=>'<td>'+Number(r[k]).toFixed(2)+'</td>').join('')+'</tr>').join('')+'</table>'}
function draw(){let rows=data.filter(x=>x.hz==$('hz').value),k=$('metric').value,b=rows[0][k],m=Math.max(.001,...rows.map(x=>x[k]));
$('chart').innerHTML=rows.map(x=>'<div class=line><span>'+names[x.off]+'</span><div><i style="width:'+100*x[k]/m+'%;background:'+(x.off=='full'?'#00796b':'#4b82ab')+'"></i></div><em>'+x[k]+'</em><em>'+(b&&x.off!='full'?((x[k]/b-1)*100).toFixed(1)+'%':'—')+'</em></div>').join('');
table('power',rows,['J','rail_W','gpu_ms','kernels','gr3d','vision_ms','old_blocks','issued_MiB']);table('runtime',rows,['rss','cache','switches','tick_moves','miss','on_time','aoi99','chain'])}
draw();table('q',pairs,['stage','saved2','cold','hot','J1','J2','match'])
</script></html>"""
pairs=list(csv.DictReader((root/'qpairs.csv').open(encoding='utf-8-sig')))
(root/'Orin-Resources.html').write_text(template.replace('PAYLOAD',json.dumps([data,pairs])),encoding='utf8')



