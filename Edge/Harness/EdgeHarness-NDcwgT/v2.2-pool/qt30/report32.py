from pathlib import Path
import json,base64,zipfile
from html import escape
root=Path('/dev/shm/ehmini')
paths=sorted(root.glob('ref32?/*.json'))
assert len(paths)==24
def read(p):return json.loads(p.read_text())
sets=[[read(p) for p in paths]]+[[read(root/f/p.name) for p in paths] for f in ('retry32','text32')]
html="""<!doctype html><meta charset=utf-8><title>桌面清理 · 实验 32</title><style>body{max-width:1080px;margin:40px auto;background:#101922;color:#e2edf4;font:16px/1.6 sans-serif}article{display:flex;gap:24px;margin:18px 0;background:#192735;padding:15px}img{width:40%;object-fit:contain}b{color:#6ae1bb}em{color:#ffa67a}small{color:#a2bed5}</style><h1>Marvin · 桌面清理判决回放</h1>三组参考轨迹，每步允许任意正确的整理顺序。原始决策错误时用参考动作推进仿真。后两种配置只回放。<p>C 咖啡 / M 麦片 / T 茶叶 / A 左槽 / B 右槽 / D 抽屉。状态依次为抽屉、手持、完成。绿色为状态与动作均正确。</p>"""
titles=['图像＋传感器 · 短码','图像＋传感器 · 中文动作与补充规则','传感器 · 中文动作与补充规则']
for title,rows in zip(titles,sets):
 vals=[sum(x['state'] for x in rows),sum(x['action'] for x in rows),sum(x['action'] and x['state'] for x in rows)]
 print(title,vals,'placement',sum(x['action'] for x in rows if x in [rows[i] for i in range(24) if i%8 in (2,4,6)]))
 html+=f'<p>{title}　状态 / 动作 / 同时正确　{vals}　共24次</p>'
for i,p in enumerate(paths):
 a=sets[0][i]
 if 'physical' in a:assert a['physical']['ok'],a
 im=base64.b64encode(p.with_suffix('.jpg').read_bytes()).decode()
 html+=f'<article><img src="data:image/jpeg;base64,{im}"><div><small>{p.stem}　{a["msg"].split("。")[0]}</small><p>参考　{"|".join(a["truth"])} → {"/".join(a["valid"])}</p>'
 for title,rows in zip(titles,sets):
  x=rows[i];tag='b' if x['state'] and x['action'] else 'em'
  html+=f'<small>{title}</small><br><{tag}>{escape(x["raw"])}</{tag}><br>'
 html+='</div></article>'
(root/'desk32.html').write_text(html)
with zipfile.ZipFile(root/'desk32.zip','w',zipfile.ZIP_DEFLATED) as z:
 for p in Path('qt30').glob('*32.py'):z.write(p)
 for f in ('ref320','ref321','ref322','live32','retry32','text32'):
  for p in (root/f).iterdir():z.write(p,str(p.relative_to(root)))
 for p in root.glob('s32*.log'):z.write(p,p.name)
 z.write(root/'desk32.html','desk32.html')
