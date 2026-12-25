import json,base64,subprocess
from pathlib import Path
d=Path('results')
rows=list(map(json.loads,(d/'replay.jsonl').read_text(encoding='utf8').splitlines()))
assert len(rows)==18
out=Path.home()/'Downloads'
movie=[]
for r in rows:
 for f in r['frames']:
  if r['c'] in [4,2] and r['grip']=='五指':
   movie.extend([f[4]]*(10 if f==r['frames'][-1] else 1))
  f[4]='data:image/jpeg;base64,'+base64.b64encode((d/f[4]).read_bytes()).decode()
page="""<!doctype html><html lang=zh><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>MotionRuntime 04 · 双视角回放</title>
<style>body{background:#101820;color:#eaf1fa;font:16px/1.65 system-ui;margin:3vh auto;padding:0 3%;max-width:1050px}h2{margin:0}small,p{color:#b2c5d5}button,select{background:#253644;color:white;padding:8px 12px;border:0;border-radius:7px;font:inherit;cursor:pointer}button:hover,#play{background:#11786c}div{display:flex;gap:9px;align-items:center;flex-wrap:wrap;margin:12px 0}img,input{width:100%;display:block;accent-color:#49d4c6}img{border-radius:10px}b{color:#ffbb61}span{margin-left:auto}strong{color:#61dbcc}#info{font-variant-numeric:tabular-nums}</style>
<small>ORIN　 /　 MUJOCO　 /　 MOTIONRUNTIME 04</small><h2>闭指与抬升 · 双视角回放</h2>
<div><select id="pick"></select><button id="can">饮料罐压桌</button><button id="sweet">棉花糖搬运</button><span id="result"></span></div>
<div>斜视 · 保留桌板<span>侧视 · 隐藏桌板　<b>━ 桌面高度</b></span></div>
<img id="pic"><div id="info"></div>
<input id="seek" type=range min=0 value=0>
<div><button id="play">播放</button><button id="prev">上一帧</button><button id="next">下一帧</button><button id="peak">物品压桌峰值</button><button id="end">末帧</button><select id="rate"><option value=".25">0.25× 慢放</option><option value=".5">0.5×</option><option value="1">1×</option></select></div>
<p>左右方向键逐帧，空格播放或暂停。每 50 ms 采样，另保留峰值和阶段关键帧。橙线以下为桌面下方。穿透值来自接触求解器，画面为同轨迹重渲染。物品高度变化相对起始位置。<br>物品与桌面穿透达到 4 mm 或手碰桌均不通过。每段结束时检查。横移通过仅表示相对抬升末态搬运达标，未测试放置。</p>
<script>
const rows=DATA,$=id=>document.getElementById(id),sel=$('pick'),bar=$('seek');let r,k,timer
rows.forEach((v,i)=>sel.add(new Option(v.item+' · '+v.grip,i)))
function stop(){clearTimeout(timer);$('play').textContent='播放';timer=null}
function frame(i){k=Math.max(0,Math.min(i,+bar.max));bar.value=k;let [t,p,z,h,img]=r.frames[k];$('pic').src=img
$('info').innerHTML='<strong>'+t+' ms　'+(t<=400?'下降':t<=900?'闭指':t<=1000?'稳定':t<=1705?'抬升与保持':'横移与保持')+'</strong><span>物品高度变化 '+z.toFixed(1)+' mm</span><span>物品压桌 <b>'+p.toFixed(2)+' mm</b></span>'}
function jump(i){stop();frame(i)}
function load(i){sel.value=i;r=rows[i];bar.max=r.frames.length-1;$('result').textContent=({hand_table:'手碰桌',object_table:'物品压桌',no_opposition:'未形成对向接触'})[r.gate]||(r.carry?'横移通过':'抬升失败');jump(0)}
function tick(){if(k>=+bar.max)return stop();$('play').textContent='暂停';timer=setTimeout(()=>{frame(k+1);tick()},(r.frames[k+1][0]-r.frames[k][0])/$('rate').value)}
function toggle(){if(timer)return stop();if(k>=+bar.max)frame(0);tick()}
sel.onchange=()=>load(+sel.value);bar.oninput=()=>jump(+bar.value);$('play').onclick=toggle;$('prev').onclick=()=>jump(k-1);$('next').onclick=()=>jump(k+1);$('end').onclick=()=>jump(+bar.max);$('peak').onclick=()=>jump(r.frames.findIndex(f=>f[0]==r.peak_t));$('can').onclick=()=>{load(0);tick()};$('sweet').onclick=()=>{load(3);tick()}
document.onkeydown=e=>{if(e.target.tagName=='SELECT')return;if(['ArrowLeft','ArrowRight',' '].includes(e.key)){e.preventDefault();if(e.key==' ')toggle();else jump(k+(e.key=='ArrowLeft'?-1:1))}}
load(0);$('peak').click()
</script></html>""".replace('DATA',json.dumps(rows,ensure_ascii=False))
(out/'MotionRuntime-04-replay.html').write_text(page,encoding='utf8')
Path('check.js').write_text(page.split('<script>')[1].split('</script>')[0],encoding='utf8')
subprocess.run(['node','--check','check.js'],check=True)
subprocess.run(['ffmpeg','-loglevel','error','-y','-f','image2pipe','-framerate','5','-vcodec','mjpeg','-i','-','-c:v','libx264','-pix_fmt','yuv420p','-movflags','+faststart',str(out/'MotionRuntime-04-demo.mp4')],input=b''.join((d/n).read_bytes() for n in movie),check=True)
