from .sight_eval import run,DATA,json,sys,time
def main():
    root=DATA/sys.argv[1];root.mkdir()
    for spec in sys.argv[2:]:
        l,d,x,y=map(int,spec.split(','))
        path=root/spec;path.mkdir()
        t=time.monotonic()
        try:r=run(path,l,'normal',4,d/2,lambda *a:None,x,y,True,sys.argv[1].startswith("correct"))
        except Exception as exc:r=dict(error=str(exc),score=False,ok=False)
        r.update(spec=spec,wall_s=round(time.monotonic()-t,2))
        (path/'result.json').write_text(json.dumps(r))
        with (root/'rows.jsonl').open('a') as f:print(json.dumps(r),file=f)
        print(spec,r.get('halt') or r.get('error') or 'done',r['score'],r.get('landing_mm'),r['wall_s'],flush=True)
if __name__=='__main__':main()
