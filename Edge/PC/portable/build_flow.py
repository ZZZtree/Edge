from pathlib import Path
import json
p=Path('results')
data=[list(map(json.loads,(p/n).read_text(encoding='utf8').splitlines())) for n in ['phase_run.jsonl','phase_calls.jsonl']]
data.append(json.loads((p/'phase_metrics.json').read_text()))
assert len(data[0])==36 and len(data[1])==62
html=Path('flow_template.html').read_text(encoding='utf8').replace('__DATA__',json.dumps(data,ensure_ascii=False).replace('</','<\\/'))
(Path.home()/'Downloads/EdgeHarness-Flow.html').write_text(html,encoding='utf8')
