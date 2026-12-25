"""Supervised fine tuning for short Brain responses. Run from brain9/."""
import json,time,random,math,sys,collections
from pathlib import Path
import torch
from transformers import AutoTokenizer,Qwen3_5ForConditionalGeneration,AutoConfig
from peft import LoraConfig,get_peft_model,PeftModel
from torch.nn.functional import cross_entropy
torch.manual_seed(421)
random.seed(421)
smoke='--smoke' in sys.argv
base='../base'
tk=AutoTokenizer.from_pretrained(base,padding_side='left')
def rows(split):
 a=list(map(json.loads,open(split+'.jsonl')))
 for r in a:
  chat=[dict(role=k,content=r[k]) for k in ['system','user']]
  p=tk.apply_chat_template(chat,tokenize=False,add_generation_prompt=True,enable_thinking=False)
  r['ids']=tk.encode(p,add_special_tokens=False)
  r['target']=tk.encode(r['answer'],add_special_tokens=False)+[tk.eos_token_id]
 return a
train=rows('train'); test=rows('test')
print('sets',len(train),len(test),'max length',max(len(x['ids']+x['target']) for x in train+test))
if smoke:
 cfg=AutoConfig.from_pretrained(base)
 cfg.text_config.num_hidden_layers=4
 cfg.text_config.layer_types=cfg.text_config.layer_types[:4]
 cfg.vision_config.depth=1
 with torch.device('cuda'):
  model=Qwen3_5ForConditionalGeneration(cfg).bfloat16()
else:
 assert Path('verified').exists()
 model=Qwen3_5ForConditionalGeneration.from_pretrained(base,dtype=torch.bfloat16,device_map={'':'cuda'},attn_implementation='sdpa')
def batch(rs,training=False):
 seq=[r['ids']+(r['target'] if training else []) for r in rs]
 l=max(map(len,seq))
 ids=torch.tensor([[tk.pad_token_id]*(l-len(a))+a for a in seq],device='cuda')
 mask=torch.tensor([[0]*(l-len(a))+[1]*len(a) for a in seq],device='cuda')
 return ids,mask
def blocks(a,b=4):
 for i in range(0,len(a),b):yield a[i:i+b]
@torch.no_grad()
def evaluate(name,items):
 model.eval()
 start=time.monotonic()
 logs=[]
 for rs in blocks(sorted(items,key=lambda r:len(r['ids']))):
  ids,mask=batch(rs)
  out=model.generate(input_ids=ids,attention_mask=mask,do_sample=False,max_new_tokens=9,
   use_cache=True,pad_token_id=tk.pad_token_id,eos_token_id=tk.eos_token_id)
  for r,v in zip(rs,out[:,ids.size(1):].tolist()):
   pred=tk.decode(v,skip_special_tokens=True).strip()
   logs.append({**{k:r[k] for k in ('group','user','answer','origin')},'pred':pred,'ok':pred==r['answer']})
 stats={}
 for g in sorted(set(r['group'] for r in logs)):
  a=[r for r in logs if r['group']==g]
  stats[g]=[sum(x['ok'] for x in a),len(a)]
 print(name,stats,'batch_eval_seconds',round(time.monotonic()-start,2))
 if not smoke:
  Path(name+'.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in logs))
if '--reload' in sys.argv:
 model=PeftModel.from_pretrained(model,'adapter')
 evaluate('reload',test)
 sys.exit()
evaluate('baseline',test[:3] if smoke else test)
cfg=LoraConfig(r=16,lora_alpha=32,lora_dropout=0.05,bias='none',task_type='CAUSAL_LM',
 target_modules=r'model\.language_model\.layers\.\d+\.(self_attn\.(q_proj|v_proj)|mlp\.down_proj)',
 layers_to_transform=None)
model=get_peft_model(model,cfg)
model.print_trainable_parameters()
model.gradient_checkpointing_enable(gradient_checkpointing_kwargs={'use_reentrant':False})
assert all('language_model' in n and 'lora_' in n for n,p in model.named_parameters() if p.requires_grad)
params=[p for p in model.parameters() if p.requires_grad]
opt=torch.optim.AdamW(params,lr=1e-4)
epochs=2
total=epochs*math.ceil(len(train)/16)
step=0
t=time.monotonic()
for ep in range(epochs):
 model.train()
 random.shuffle(train)
 losses=[]
 for rs in blocks(train,16):
  step+=1
  lr=1e-4*min(1,step/4)*(0.55+0.45*math.cos(math.pi*step/total))
  opt.param_groups[0]['lr']=lr
  opt.zero_grad(set_to_none=True)
  total_loss=0.
  nt=sum(len(r['target']) for r in rs)
  for mb in blocks(rs,4):
   ids,mask=batch(mb,True)
   k=max(len(r['target']) for r in mb)
   labels=torch.tensor([[-100]*(k-len(r['target']))+r['target'] for r in mb],device='cuda')
   out=model(input_ids=ids,attention_mask=mask,logits_to_keep=k+1,use_cache=False)
   logits=out.logits[:,:-1].float()
   loss=cross_entropy(logits.flatten(0,1),labels.flatten(),reduction='sum')/nt
   loss.backward()
   total_loss+=loss.item()
   del out,logits,loss
  norm=torch.nn.utils.clip_grad_norm_(params,1.,error_if_nonfinite=True)
  opt.step()
  losses.append(total_loss)
  if step%4==1:print('step',step,'loss',total_loss,'norm',norm.item(),'peakGiB',torch.cuda.max_memory_allocated()/2**30,'elapsed',time.monotonic()-t)
  if smoke:
   print('smoke passed');sys.exit()
 print('epoch',ep+1,'mean_loss',sum(losses)/len(losses))
 model.peft_config['default'].base_model_name_or_path='Qwen/Qwen3.5-9B'
 model.save_pretrained('adapter' if ep+1==epochs else 'epoch1',save_embedding_layers=False)
evaluate('sft',test)
print('completed')
