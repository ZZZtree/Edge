from pathlib import Path
import json,statistics as st,zipfile
rows=[json.loads(x) for x in Path('queue_results.jsonl').read_text().splitlines()]
assert ''.join(x['mode'] for x in rows)=='ABCDDCBABD'
assert all(x['lease']==x['release'] and x['stats']['live']==0 for x in rows)
assert all(x['results']==rows[0]['results'] for x in rows[:8])
assert rows[-1]['results']==rows[-2]['results']
labels=['不复用 KV','当前系统前缀','系统前缀 + 整批工作区','场景公共前缀 + 整批工作区']
lines=['# EdgeHarness 多提示词复用实测','',
'Jetson AGX Orin，Qwen3.5-9B Q4_K_M。固定相同的四物体清单、槽位、语法约束和 Runtime。模型预热，每批开始清除前缀，不跨批复用。两轮按 ABCDDCBA 排序，不运行视觉和机械动作。六条指令是同一场景快照上的独立草案，没有顺序执行动作。','',
'| 配置 | 整批用时 ms | 平均首 token ms | 后五条平均首 token ms | 输入 token | 实际预填充 | 复用 | Arena 租借次数 |','|---|---:|---:|---:|---:|---:|---:|---:|']
for key,name in zip('ABCD',labels):
 rs=[r for r in rows[:8] if r['mode']==key]
 vals=[m for r in rs for m in r['metrics']]
 q=rs[0]['metrics']
 assert all([m['raw'] for m in r['metrics']]==[m['raw'] for m in rows[0]['metrics']] for r in rs)
 lines.append(f"|{name}|{st.mean(r['wall'] for r in rs):.1f}|{st.mean(m['ttft'] for m in vals):.1f}|{st.mean(m['ttft'] for r in rs for m in r['metrics'][1:]):.1f}|{sum(m['tokens'] for m in q):.0f}|{sum(m['processed'] for m in q):.0f}|{sum(m['saved'] for m in q):.0f}|{rs[0]['lease']}|")
 print(key, [round(r['wall']) for r in rs],rs[0]['peak'],st.mean(r['prep'] for r in rs))
lines+=['','A 关闭前缀复用，分块为 32。B 保留原系统前缀。C 增加批次级 4096 字节分词临时区，串行复用同一块，结束或异常时归还。D 在 C 上扫描相同输入 token 的最长公共前缀，受 128 token 预算限制。批次用时包括 D 的预扫描，首 token 为后端请求开始到生成首 token，不含队列等待。','',
'## 布局交替检查','']
for r in rows[-2:]:
 lines.append(f"- {r['mode']} 批次 {r['wall']:.1f} ms，按请求复用 {[int(m['saved']) for m in r['metrics']]} 个 token，结果 {r['results']}。")
lines+=['','只复用精确相同的 token 前缀。指令依赖上一步执行结果时，必须用最新状态复核，不能把提前生成的草案直接当作执行事实。该实验未实现跨任务计算图生命周期规划，也未按整批预分配全部 CUDA 工作区。','',
'## 复现','',
'在已经部署受管工位的 v2.2-pool 目录运行 bash rc365/queue_test_build.sh，再运行 bash v23/env.sh rc365/queue_test.py。测试使用独立库，原 Qt 保持不变。结果写入 rc365/queue_results.jsonl。每种同场景配置仅两批，布局交替仅一批。']
print(*lines[6:10],*lines[-7:-5],sep='\n')
d=Path.home()/'Downloads'
for folder in (Path('.'),d):(folder/'EdgeHarness-PromptReuse.md').write_text('\n'.join(lines),encoding='utf8')
with zipfile.ZipFile(d/'EdgeHarness-PromptReuse.zip','w',8) as z:
 for f in Path('.').iterdir():
  if f.is_file():z.write(f)

