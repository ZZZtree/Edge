import os,csv,json,glob,numpy as np
G=os.environ['G']
D={r['case']:r for r in csv.DictReader(open(G+'/results.csv'))}
with open(G+'/paired.csv','w') as f:
 w=csv.writer(f);w.writerow(['seed','set','orig_complete','auto_complete','orig_mm','auto_mm','orig_wall','auto_wall','preview_ms','lift_row','present_row','adjust','failure'])
 for seed in [8203,8600,8601,8602,8700,8701]:
  a=D[str(seed)+('ppo' if seed==8203 else 'old')];b=D[str(seed)+'auto']
  data=json.load(open(G+'/'+b['case']+'/net.json'))[-1][0]
  x=[seed,'holdout' if seed>=8700 else 'regression',a['complete'],b['complete'],a['landing_error'],b['landing_error'],a['wall'],b['wall'],round(data['ms'],2),data['rows']['lift'],data['rows']['present'],data['adjust'],b['error']]
  w.writerow(x);print(*x)
