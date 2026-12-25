from crowded import *
def extra(n):
 objs,bins,i,act=sample(n)
 b=World(objs,bins,i)
 try:return dict(seed=n,result=run_one(b,act,'extra'))
 finally:b.close()
if __name__=='__main__':
 with ProcessPoolExecutor(5) as pool:
  failed=[x["seed"] for x in map(json.loads,open(Path(__file__).parent/"dense27.jsonl",encoding="utf8")) if not x["dense_base"]["ok"]]
  for r in pool.map(extra,failed):print(json.dumps(r,ensure_ascii=False,default=float),flush=True)
