import shutil,xml.etree.ElementTree as E
from pathlib import Path
here=Path(__file__).resolve().parent
tmp=Path('/dev/shm/rc365')
a=E.parse(tmp/'scene.xml')
world=a.find('worldbody')
for b in list(world):
 if b.get('name') in ('left_eef_target','right_eef_target','robot0_base'):world.remove(b)
for kind in ('actuator','sensor'):a.find(kind).clear()
assets=a.find('asset')
for b in list(assets):
 if (b.get('name') or '').startswith(('robot0_','mobilebase0_','gripper0_','mount0_')):
  assets.remove(b);continue
 if b.get('file'):
  src=Path(b.get('file')).resolve()
  dst=Path('assets')/src.relative_to(tmp/'robocasa-main/robocasa/models/assets')
  (here/dst).parent.mkdir(parents=True,exist_ok=True)
  shutil.copyfile(src,here/dst)
  b.set('file',str(dst))
shutil.copyfile(tmp/'pose.json',here/'pose.json')
a.write(here/'kitchen.xml')
