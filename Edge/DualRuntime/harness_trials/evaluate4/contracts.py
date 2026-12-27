"""Compile observable effects, not claims that the effects happened."""
STEPS={'approach':'相机可用，目标侧腕部靠近物品','lift':'原位目标减少，执行手腕视野出现目标','carry':'目标随手移动，原位保持空闲','done':'目标区出现目标，原位无同物','verify':'撤手后目标区保持稳定'}
TRANSFER={'table':'递出手接近目标','lift':'目标离开台面','present':'目标到达交接区','open':'接收手准备','grip':'接收手包围目标','probe':'目标随接收手试提','back':'回到交接位','alone':'递出手撤离后接收手持物','carry':'目标持续随接收手移动','aligned':'目标位于落点上方','done':'释放后目标在目标区域'}
def compile_effects(graph,obs):
 return {k:dict(object=k,depends=sorted(deps),hand='left' if obs[k].y>0 else 'right',stages=dict(TRANSFER if obs[k].hue=='orange' else STEPS),source='skill_registry') for k,deps in graph.items()}
def compare(stage,feat,j,status):
 if feat is None:return '缺少观测'
 goal,src=feat[:2];wrist=feat[j]
 if stage=='approach':return '腕部可见目标' if wrist>1 else '接近未确认'
 if stage in ('lift','carry'):
  if src>.30 and wrist<.5:return '原位仍有目标，腕部未见目标'
  if src<.20 and wrist>1:return '目标离开原位，腕部可见目标'
  return '证据不充分'
 if stage=='done':
  if goal>=.17 and src>.55:return '两处同时有目标'
  return '目标区可见' if goal>=.17 else '目标区未见目标'
 return status
def summarize(history,j):
 details=[];first=None
 for _,s,f in history:
  obs=compare(s,f,j,'待复核')
  details.append(dict(phase=s,expected=STEPS[s],observed=obs))
  if not first and obs in ('原位仍有目标，腕部未见目标','两处同时有目标','目标区未见目标','缺少观测'):first=s
 return dict(first_deviation=first,steps=details)

def describe(diff):
    names={'lift':'试提','carry':'搬运','done':'放置','approach':'接近','verify':'撤手复核',None:'无'}
    return '。'.join(names[v['phase']]+'预期'+v['expected']+'，实测'+v['observed'] for v in diff['steps'] if v['phase'] in ('lift','carry','done'))+'。首次偏差发生在'+names[diff['first_deviation']]+'。'
