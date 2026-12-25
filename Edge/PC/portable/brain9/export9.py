import gguf,numpy as np,re
from pathlib import Path
base=gguf.GGUFReader(str(Path.home()/'models/qwen3.5-9b-q4_k_m.gguf'))
assert base.fields['general.architecture'].contents()=='qwen35'
sizes={t.name:tuple(t.shape[::-1]) for t in base.tensors}
w=gguf.GGUFWriter('brain9.gguf','qwen35')
w.add_type('adapter')
w.add_string('adapter.type','lora')
w.add_float32('adapter.lora.alpha',32.)
weights=np.load('adapter16.npz')
assert len(weights.files)==96
for n,x in weights.items():
 m=re.fullmatch(r'base_model\.model\.model\.language_model\.layers\.(\d+)\.(mlp.down_proj|self_attn.q_proj|self_attn.v_proj)\.lora_([AB])\.weight',n)
 i,kind,ab=m.groups()
 layer={'mlp.down_proj':'ffn_down','self_attn.q_proj':'attn_q','self_attn.v_proj':'attn_v'}[kind]
 key='blk.'+i+'.'+layer+'.weight'
 out,inp=sizes[key]
 assert x.shape==((16,inp) if ab=='A' else (out,16)) and np.isfinite(x).all()
 w.add_tensor(key+'.lora_'+ab.lower(),np.ascontiguousarray(x))
w.write_header_to_file();w.write_kv_data_to_file();w.write_tensors_to_file();w.close()
