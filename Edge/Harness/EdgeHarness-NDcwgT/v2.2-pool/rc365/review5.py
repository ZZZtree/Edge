from pathlib import Path
import json,sqlite3
root=Path(__file__).resolve().parent/'memory5'
with sqlite3.connect(root/'memory.sqlite') as db:
 db.execute('create table if not exists retired(station text,skill text,episode text primary key,evidence text,reason text)')
 for line in (root/'stale.jsonl').read_text().splitlines():
  r=json.loads(line);events=r['events']
  if not r['memory'] or len(events)<2:continue
  first=events[0]['physical'];last=events[-1]['physical']
  if first['skill']!=r['memory'] or first['ok'] or not last['ok'] or last['skill']==first['skill']:continue
  values=r['station'],r['memory']
  db.execute('insert or ignore into retired select *,? from experience where station=? and skill=?',(line,*values))
  db.execute('delete from experience where station=? and skill=?',values)
  print('quarantined',values)
