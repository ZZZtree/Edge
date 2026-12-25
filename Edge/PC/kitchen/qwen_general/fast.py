"""Same logical fields, short wire format. No reference task labels."""
import io,json,time,base64,urllib.request,urllib.error
from pathlib import Path
from PIL import Image
from agent import prefix,tools
grammar='root ::= ("empty" | "red" | "green" | "blue") "|" ("true" | "false") "|" ('+' | '.join(json.dumps(x) for x in tools)+')'
note=""" For JUDGE output only current holding|satisfied|next. Holding describes what is between both hands NOW, not what should be picked. If open and contacts empty, holding is empty. Check the current state before each call. A draft is not execution evidence."""
def infer(src,system,small=True,compact=True,guard=None):
    t=time.monotonic()
    obj=json.loads(src.read_text())
    img=src.parent/obj['image']
    if small:
        buf=io.BytesIO()
        Image.open(img).resize((448,302),Image.Resampling.BILINEAR).save(buf,'JPEG',quality=90)
        raw=buf.getvalue()
    else:raw=img.read_bytes()
    data={'messages':[{'role':'system','content':system+(note if compact else '')},{'role':'user','content':[{'type':'text','text':obj['input']},{'type':'image_url','image_url':{'url':'data:image/jpeg;base64,'+base64.b64encode(raw).decode()}}]}],'temperature':0,'seed':66,'max_tokens':180,'chat_template_kwargs':{'enable_thinking':False}}
    if compact:data['grammar']=grammar
    else:data['response_format']={'type':'json_schema','json_schema':{'name':'robot','strict':True,'schema':obj['schema']}}
    if guard is not None:
        # Tool feasibility only; no goal-specific action or state labels.
        closed=guard['hands']=='closed'
        actions=[x for x in tools if not x.startswith('pick_' if closed else 'put_')]
        data['grammar']=grammar[:grammar.rfind('(')]+'('+' | '.join(json.dumps(x) for x in actions)+')'
        data['messages'][1]['content'][0]['text']+=' Current gripper telemetry overrides draft: '+json.dumps(guard)
    req=urllib.request.Request('http://127.0.0.1:18754/v1/chat/completions',data=json.dumps(data).encode(),headers={'Content-Type':'application/json','Authorization':'Bearer '+Path('/dev/shm/ehmini/key').read_text().strip()})
    try:
        with urllib.request.urlopen(req,timeout=100) as f:res=json.load(f)
    except urllib.error.HTTPError as e:print(e.read()[:500]);raise
    text=res['choices'][0]['message']['content'].strip()
    if compact:
        h,b,n=text.split('|')
        assert h in ['empty','red','green','blue'] and b in ('true','false') and n in tools
        ans=dict(holding=h,satisfied=b=='true',next=n)
    else:ans=json.loads(text)
    return dict(seconds=round(time.monotonic()-t,4),answer=ans,response=res,small=small,compact=compact)
if __name__=='__main__':
 import sys
 p=Path('mini/general')
 for src in sys.argv[1:]:
    result=infer(p/src,prefix)
    print(src,result['seconds'],result['answer'],result['response']['timings'])
