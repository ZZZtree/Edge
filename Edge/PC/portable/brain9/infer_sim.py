import json,time,torch
from pathlib import Path
from peft import PeftModel
from transformers import AutoTokenizer,Qwen3_5ForConditionalGeneration
tokenizer=AutoTokenizer.from_pretrained('../base',padding_side='left')
model=Qwen3_5ForConditionalGeneration.from_pretrained('../base',dtype=torch.bfloat16,device_map={'':'cuda'},attn_implementation='sdpa')
import sys
source=sys.argv[1] if len(sys.argv)>1 else 'requests'
req=list(map(json.loads,open(source+'.jsonl',encoding='utf8')))
@torch.inference_mode()
def infer(r):
 model.eval()
 core=model.get_base_model() if hasattr(model,'get_base_model') else model
 core.model.rope_deltas=None
 text=tokenizer.apply_chat_template([dict(role=k,content=r[k]) for k in ['system','user']],tokenize=False,add_generation_prompt=True,enable_thinking=False)
 inp=tokenizer(text,return_tensors='pt',add_special_tokens=False).to('cuda')
 torch.cuda.synchronize()
 t=time.perf_counter()
 y=model.generate(**inp,max_new_tokens=9,do_sample=False,use_cache=True,pad_token_id=tokenizer.pad_token_id,eos_token_id=tokenizer.eos_token_id)
 torch.cuda.synchronize()
 ms=1000*(time.perf_counter()-t)
 return dict(**r,pred=tokenizer.decode(y[0,inp.input_ids.size(1):],skip_special_tokens=True).strip(),ms=ms)
for name in ['base','sft']:
 if name=='sft':model=PeftModel.from_pretrained(model,'adapter')
 infer(req[0])
 with open(('sim_' if source=='requests' else source+'_')+name+'.jsonl','w',encoding='utf8') as f:
  for r in req:print(json.dumps(infer(r),ensure_ascii=False),file=f,flush=True)
 print(name,len(req),flush=True)
