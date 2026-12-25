from pathlib import Path
s=Path('agent.py').read_text()
s=s.replace("    req=urllib.request.Request",'''    if plan is not None:
        from fast import infer
        src=root/(tag+'.json')
        info=dict(input=msg,image=img.name,schema=schema)
        src.write_text(json.dumps(info,ensure_ascii=False))
        result=infer(src,prefix,guard=s.status())
        info.update(result)
        src.write_text(json.dumps(info,indent=2,ensure_ascii=False))
        print(tag,result['seconds'],result['answer'],flush=True)
        return result['answer']
    req=urllib.request.Request''')
Path('optimized.py').write_text(s)
