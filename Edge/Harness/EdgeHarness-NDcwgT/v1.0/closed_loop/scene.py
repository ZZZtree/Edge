from pathlib import Path
import yaml
import xml.etree.ElementTree as ET
p=yaml.safe_load(Path('deploy.yaml').read_text())
assert p['step_dt']==.02 and all(o['history_length']==5 for o in p['observations'].values())
assert sorted(p['joint_ids_map'])==list(range(29))
with open('params.hpp','w') as f:
    for key,name in [('joint_ids_map','mapping'),('stiffness','kp'),('damping','kd'),('default_joint_pos','rest')]:
        typ='int' if key=='joint_ids_map' else 'double'
        print('constexpr',typ,name+'[]={'+','.join(map(str,p[key]))+'};',file=f)
scene=ET.parse('scene0.xml')
scene.find('include').set('file','g1.xml')
ET.SubElement(scene.getroot(),'option',timestep='0.002')
ET.SubElement(scene.find('worldbody'),'geom',name='panel',type='box',pos='2.4 0 0.9',size='0.02 0.65 0.9',rgba='0.15 0.55 0.61 1')
scene.write('scene.xml')
