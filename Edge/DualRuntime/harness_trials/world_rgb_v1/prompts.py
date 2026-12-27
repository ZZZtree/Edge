import sys,torch,os
from pathlib import Path
root=Path(__file__).parent
sys.path.insert(0,str(root/'deps/clip'))
from simple_tokenizer import SimpleTokenizer
from model import build_model
words=['blue cylinder','green cylinder','orange cylinder','blue block','green block','orange rod','cylinder','colored object','robot hand','robot arm','table']
with torch.no_grad():
 t=SimpleTokenizer()
 x=torch.zeros((len(words),77),dtype=torch.long)
 for i,word in enumerate(words):
  ids=[49406]+t.encode(word)+[49407]
  x[i,:len(ids)]=torch.tensor(ids)
 net=build_model(torch.jit.load(str(root/'text.pt'),map_location='cpu').state_dict()).cuda().eval()
 v=net.encode_text(x.cuda()).float()
 torch.save((words,torch.nn.functional.normalize(v).cpu()),root/'emb.pt')
