from scenes import catalog,names
from tasks import full
import spatial
from world import ZONES
def describe(c,s):
 if getattr(s,'cap_mode',False):return s.describe(c)
 if isinstance(c,tuple):
  op,k=c;lbl=spatial.items(s).get(k,('',))[0]
  return {'side_pick':'从侧面夹取'+lbl,'turn_cw':'顺时针转动 90°','turn_ccw':'逆时针转动 90°','tighten':'增加夹持力至 13 N','soften':'调低夹持力至 6 N','pick':'抓取并提起'+lbl,'point':'移动至'+lbl+'上方','on':'叠放到'+lbl+'上面','left_of':'放在'+lbl+'左边','right_of':'放在'+lbl+'右边','front_of':'放在'+lbl+'前方','behind':'放在'+lbl+'后方','place':'放到'+ZONES.get(k,''),'spread':'张开手指','close_hand':'合拢手指'}[op]
 if c in catalog:return catalog[c][0]+' → '+names[catalog[c][1]]
 return {'open':'抓住把手并拉开抽屉','shut':'握住把手并推回抽屉','home':'机械臂回位','out':'双手抬起，跨过挡板放入绿区','back':'双手接回，放入蓝区'}[c]
def scene(s):
 if getattr(s,'cap_mode',False):return s.state()
 if s.dual:return '双手协作。长件目前在'+('前侧蓝区' if s.xyz('beam')[1]<0 else '后侧绿区')
 if spatial.free(s):return '自由操作'+spatial.snapshot(s)
 return '桌面清理，抽屉'+('已打开' if s.rail()>.21 else '已关闭')+'。已整理：'+','.join(sorted(s.done))+spatial.snapshot(s)
def expand(s,plan):
 if getattr(s,'cap_mode',False):return s.expand(plan)
 out=[]
 if s.dual:
  blue=s.xyz('beam')[1]<0
  for c in plan:
   for v in (['out','back'] if blue else ['back','out']) if c=='round' else [c]:
    if v not in ('out','back'):raise ValueError('请选择双手搬运或送回')
    if blue!=(v=='out'):raise ValueError('长件已经在指定区域')
    blue=not blue;out.append(v)
  return out
 opened=False if spatial.free(s) else s.rail()>.215
 held=s.held
 for c in plan:
  if isinstance(c,tuple):
   op,k=c
   if op not in ('place','spread','close_hand') and k not in spatial.items(s):raise ValueError('目标不属于当前场景')
   if op in ('pick','side_pick'):
    if op=='pick' and spatial.free(s) and spatial.atop(s,k):c=('side_pick',k)
    if op=='side_pick' and not spatial.free(s):raise ValueError('请切换到自由操作')
    if held:raise ValueError('请先放下手中物品')
    if k in s.done:raise ValueError('物品已收纳，请重置后再操作')
    held=k
   elif op in ('turn_cw','turn_ccw','tighten','soften'):
    if not spatial.free(s) or held!=k:raise ValueError('请指定抓住的物品')
   elif op in ('point','spread','close_hand'):
    if held:raise ValueError('请先放下手中物品')
   else:
    if not held:raise ValueError('请先指定要抓取的物品')
    if op=='on':spatial.check_base(s,held,k)
    if op=='place' and k not in ZONES:raise ValueError('该地点不可放置')
    if op!='place' and k==held:raise ValueError('不能相对自身放置')
    held=None
   out.append(c);continue
  # sort includes its own grasp. Merge an adjacent duplicate in this plan only.
  if held and c==held and out and out[-1]==('pick',held):
   out.pop();held=None
  if held:raise ValueError('请先放下手中物品')
  choices={'clean':full,'stationery':full[:6],'bottles':full[6:9],'misc':full[9:-1]}
  for v in choices.get(c,[c]):
   if v in catalog and (v in out or v in s.done):continue
   covering={'pink':'red','wood':'green'}.get(v)
   if covering and covering not in s.done and covering not in out:
    if not opened:out.append('open');opened=True
    out.append(covering)
   if v in catalog and catalog[v][1]==0 and not opened:
    out.append('open');opened=True
   if v in ('open','shut'):
    if opened==(v=='open'):continue
    opened=v=='open'
   if v not in catalog and v not in ('open','shut','home'):raise ValueError('请指定桌上物品或抽屉操作')
   out.append(v)
 if not out:raise ValueError('指定任务已完成，无需重复')
 return out
def run(s,c):
 if getattr(s,'cap_mode',False):yield from s.run(c)
 elif isinstance(c,tuple):yield from spatial.execute(s,c)
 elif spatial.free(s) and c=='home':s.phase='回到待机位';yield from s.home()
 else:yield from s.command(c)
