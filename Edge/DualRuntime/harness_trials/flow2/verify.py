import json,csv,os
os.chdir(os.environ['G'])
D={a['case']:a for a in csv.DictReader(open('results.csv'))}
for seeds,p in [([8200,8201,8202,8203,8500,8501,8502,8503],'m6'),([8600,8601,8602],'new'),([8602,8800,8801],'shape')]:
 for m in ['old',p]:
  names=[str(i)+('ppo' if m=='old' and i<8500 else m) for i in seeds]
  print(names,sum(int(D[k]['complete']) for k in names))
for s in [8602,8800,8801]:
 print(s,json.load(open(f'{s}shape/net.json'))[-1])
