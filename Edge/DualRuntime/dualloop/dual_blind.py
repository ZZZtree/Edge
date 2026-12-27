"""Fixed unseen layouts, no arm candidates in the prompt."""
from .bimanual import Brain,run,DATA,sys,json
def main(name):
    base=DATA/name
    base.mkdir()
    b=Brain()
    try:
        for n in range(501,509):
            text=['蓝盒与绿罐，请同时拿起来','一起把罐子和盒子举起来','绿罐、蓝盒，两件一起抓起','把这两件都提起来'][n%4]
            r=run(b,'pair',n,text,base,span=80,free=True)
            print(n,r['obs'],r['raw'],r.get('error','OK'),flush=True)
            with (base/'records.jsonl').open('a') as f:print(json.dumps(r,ensure_ascii=False),file=f)
    finally:b.close()
if __name__=='__main__':main(sys.argv[1])
