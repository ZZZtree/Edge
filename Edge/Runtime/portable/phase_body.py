"""Marvin graph export and policy compatibility audit. No motor output."""
from pathlib import Path
import json,xml.etree.ElementTree as ET
from robots.marvin.adapter import MODEL
root=Path(__file__).parent
def export():
 body=json.loads((root/'results/body.json').read_text(encoding='utf8'))
 config=json.loads((root/'brain/reference/model.config.json').read_text(encoding='utf8'))
 joints=body['joint_state']
 edges=[];nodes={}
 def visit(b,parent=None):
  for j in b.findall('joint'):
   name=j.get('name')
   if name not in joints:continue
   p=joints[name];lo,hi=p['range']
   nodes[name]=dict(axis=p['axis'],range=[lo,hi],q=p['q'],normalized=(p['q']-lo)/(hi-lo) if hi>lo else None)
   if parent:edges.append([parent,name])
   parent=name
  for child in b.findall('body'):visit(child,parent)
 visit(ET.parse(MODEL).getroot().find('worldbody'))
 assert set(nodes)==set(joints) and len(nodes)==56
 cfg=config['decoder']['base_cfg']
 return dict(graph=dict(nodes=nodes,edges=edges),reference={k:cfg[k] for k in ['state_dims','pred_steps','prediction_type','chunk_size']},input3d=config['input_3d'],deployable=False,missing=['calibrated depth stream','official joint feature packing and mask','relative action conversion to Marvin FK','official checkpoint and runtime'])
if __name__=='__main__':
 r=export()
 (root/'results/phase_body.json').write_text(json.dumps(r,indent=2))
 print(len(r['graph']['edges']))

