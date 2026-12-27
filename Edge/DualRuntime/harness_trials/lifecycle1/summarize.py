import os,glob,json,csv
os.chdir(os.environ['E'])
with open('summary.csv','w') as f,open('events.jsonl','w') as j:
 w=csv.writer(f);w.writerow(['case','verified','time_s','sim_s','reason','yield_count','wait_ticks','p10_error','replanned'])
 for case in ('linger_on_8210','linger_global_8210','linger_off_8210','depend_on_8211','lost_on_8211','blind_on_8211','full_off_8201','full_on_8201','push_off_8212','push_on_8212','hard_off_8212','hard_on_8212'):
  d=json.load(open(case+'/result.json'))
  log=d.get('object_events',[])
  for e in log:print(json.dumps(dict(case=case,**e)),file=j)
  r=[case,sum(int(s[1]) for s in d['scores'].values()) if 'scores' in d else None,d['wall'],d['sim'],d.get('error',''),sum(e['event']=='yield' for e in log),sum(e.get('ticks',0) for e in log),d.get('scores',{}).get('p10',[None])[0],[e['keys'] for e in d['engine'] if e['event']=='local_replan']]
  print(*r);w.writerow(r)
