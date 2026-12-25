"""9B BF16 LoRA training with frozen activations cached layer by layer on an 8GB GPU."""
import sys,os,math,json,time,hashlib
from pathlib import Path
os.chdir(Path(__file__).resolve().parent)
sys.path[:0]=['deps','../sft/mini']
import torch,torch.nn.functional as F
from safetensors import safe_open
from safetensors.torch import save_file,load_file
from transformers import AutoTokenizer,Qwen3_5TextConfig
from transformers.models.qwen3_5.modeling_qwen3_5 import Qwen3_5DecoderLayer,Qwen3_5TextRotaryEmbedding,Qwen3_5RMSNorm,create_causal_mask
from peft import LoraConfig
torch.manual_seed(421)
torch.set_num_threads(4)
d=Path('../base')
tk=AutoTokenizer.from_pretrained(d,padding_side='left')
cfg=Qwen3_5TextConfig(**json.loads((d/'config.json').read_text())['text_config'])
cfg._attn_implementation='sdpa'
idx=json.loads((d/'model.safetensors.index.json').read_text())['weight_map']
def weight(n):
 with safe_open(d/idx[n],framework='pt') as f:return f.get_tensor(n)
rows=[]
for split in ['train','test']:
 for r in map(json.loads,open(split+'.jsonl',encoding='utf8')):
  prompt=tk.apply_chat_template([dict(role=k,content=r[k]) for k in ['system','user']],tokenize=False,add_generation_prompt=True,enable_thinking=False)
  p=tk.encode(prompt,add_special_tokens=False)
  y=tk.encode(r['answer'],add_special_tokens=False)+[tk.eos_token_id]
  rows.append(dict(**r,split=split,seq=p+y[:-1],y=y))
print(len(rows),max(len(r['seq']) for r in rows))
def parts(a,n):
 for i in range(0,len(a),n):yield a[i:i+n]
@torch.no_grad()
def cache():
 t=time.monotonic()
 batches=[]
 emb=weight('model.language_model.embed_tokens.weight')
 for rs in parts(sorted(rows,key=lambda r:len(r['seq'])),8):
  l=max(len(r['seq']) for r in rs)
  ids=torch.tensor([[tk.pad_token_id]*(l-len(r['seq']))+r['seq'] for r in rs])
  mask=torch.tensor([[0]*(l-len(r['seq']))+[1]*len(r['seq']) for r in rs],device='cuda')
  batches.append([rs,F.embedding(ids,emb).cuda(),mask])
 del emb
 rotary=Qwen3_5TextRotaryEmbedding(config=cfg).cuda()
 for i in range(cfg.num_hidden_layers):
  prefix=f'model.language_model.layers.{i}.'
  with torch.device('meta'):layer=Qwen3_5DecoderLayer(cfg,i)
  layer.load_state_dict({n[len(prefix):]:weight(n) for n in idx if n.startswith(prefix)},assign=True)
  layer.eval().cuda()
  hook={}
  if i==cfg.num_hidden_layers-1:
   def capture(m,args):hook['x']=args[0]
   layer.mlp.down_proj.register_forward_pre_hook(capture)
  for batch in batches:
   rs,h,mask=batch
   pos=torch.arange(h.shape[1],device='cuda')[None,:].expand(h.shape[0],-1)
   rope=rotary(h,pos[None].expand(3,-1,-1))
   att=mask if layer.layer_type=='linear_attention' else create_causal_mask(config=cfg,inputs_embeds=h,attention_mask=mask,past_key_values=None,position_ids=pos)
   batch[1]=layer(h,position_embeddings=rope,attention_mask=att,position_ids=pos,use_cache=False)
   if hook:
    for j,r in enumerate(rs):
     k=len(r['y'])
     r['x']=hook['x'][j,-k:].cpu()
     r['h']=batch[1][j,-k:].cpu()
  del layer
  print('frozen',i,round(time.monotonic()-t,1),torch.cuda.max_memory_allocated()/2**30)
 torch.save(dict(x=torch.cat([r['x'] for r in rows]),h=torch.cat([r['h'] for r in rows]),signature=sig),'features.pt')
sig=hashlib.sha256(str([(r['seq'],r['y']) for r in rows]).encode()).hexdigest()
if '--check' in sys.argv:sys.exit()
if not Path('features.pt').exists():cache()
z=torch.load('features.pt',weights_only=True)
assert sig==z['signature']
norm=Qwen3_5RMSNorm(cfg.hidden_size,eps=cfg.rms_norm_eps)
norm.load_state_dict({'weight':weight('model.language_model.norm.weight')},assign=True)
norm.requires_grad_(False).cuda()
head=weight('lm_head.weight').cuda()
X=z['x'].cuda().float(); H=z['h'].cuda()
Y=torch.tensor([y for r in rows for y in r['y']],device='cuda')
cut=sum(len(r['y']) for r in rows if r['split']=='train')
A=torch.nn.Parameter(torch.empty(16,X.shape[1],device='cuda'));torch.nn.init.kaiming_uniform_(A,a=math.sqrt(5))
B=torch.nn.Parameter(torch.zeros(cfg.hidden_size,16,device='cuda'))
def logits(ix):
 delta=2*F.linear(F.linear(X[ix],A),B)
 return F.linear(norm(H[ix]+delta.bfloat16()),head).float()
@torch.no_grad()
def score(name):
 pred=torch.cat([logits(ix).argmax(1) for ix in parts(torch.arange(cut,len(Y),device='cuda'),64)]).tolist()
 stats={};j=0
 with open(name+'.jsonl','w',encoding='utf8') as f:
  for r in rows:
   if r['split']!='test':continue
   y=r['y'];v=pred[j:j+len(y)];j+=len(y)
   g=r['group'];a=stats.setdefault(g,[0,0]);a[0]+=int(y==v);a[1]+=1
   first=next((t for t,(p,q) in enumerate(zip(v,y)) if p!=q),None)
   rec=dict(group=g,user=r['user'],answer=r['answer'],ok=y==v,first_error=first,greedy_prefix=tk.decode(v if first==None else v[:first+1]))
   f.write(json.dumps(rec,ensure_ascii=False)+'\n')
 print(name,stats)
score('pc_base')
opt=torch.optim.AdamW([A,B],lr=0.00035)
for ep in range(4):
 losses=[]
 for ix in parts(torch.randperm(cut,device='cuda'),48):
  opt.zero_grad(set_to_none=True)
  loss=F.cross_entropy(logits(ix),Y[ix])
  loss.backward()
  torch.nn.utils.clip_grad_norm_([A,B],1.,error_if_nonfinite=True)
  opt.step();losses.append(loss.item())
 print('epoch',ep+1,sum(losses)/len(losses),torch.cuda.max_memory_allocated()/2**30)
out=Path('pc_adapter');out.mkdir(exist_ok=True)
config=LoraConfig(r=16,lora_alpha=32,target_modules=r'model\.language_model\.layers\.31\.mlp\.down_proj',task_type='CAUSAL_LM',inference_mode=True,base_model_name_or_path='Qwen/Qwen3.5-9B')
config.save_pretrained(out)
prefix='base_model.model.model.language_model.layers.31.mlp.down_proj.lora_'
save_file({prefix+'A.weight':A.detach().cpu(),prefix+'B.weight':B.detach().cpu()},out/'adapter_model.safetensors',metadata={'format':'pt'})
weights=load_file(out/'adapter_model.safetensors',device='cuda')
A.data.copy_(weights[prefix+'A.weight']);B.data.copy_(weights[prefix+'B.weight'])
score('pc_sft')
