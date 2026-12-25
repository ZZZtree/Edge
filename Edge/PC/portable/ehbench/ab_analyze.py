from pathlib import Path
from statistics import mean,median
import math,json,csv
root=Path(__file__).resolve().parent
names={'direct':'直连','full':'完整','lean':'精简 A','mini':'精简 B','share':'共享帧','merge':'同帧合并','pool':'工作区池','ahead':'提前规划','cancel':'协作取消','slice':'前台分块','priority':'视觉与改令优先','latest':'最新帧淘汰','bg':'后台分块','pin':'CPU 绑核','prefix':'前缀命中折扣','budget':'动态缓存预算'}
labels=dict(on='视觉按时率 %',age='帧龄 P99 ms',change='改令中位 ms',chain='任务链中位 ms',rss='RSS MiB',drop='丢弃组数',miss='唤醒超期',alloc='工作区分配',stale='失效后算完',peak='缓存峰值 MiB',chgmax='改令最大 ms',tmax='任务链最大 ms')
def pct(a,q):return sorted(a)[math.ceil(len(a)*q)-1]
def summarize(g,h):
 def flat(k):return sum([d[k] for d in g],[])
 def total(k):return sum(d[k] for d in g)
 for d in g:
  assert d['bg']==540 and d['frames']==h*3==d['processed']+d['discard']
  assert len(d['changes'])==len(d['chains'])==3
 ages=flat('ages');chg=flat('changes');chain=flat('chains')
 return {k:round(v,2) for k,v in dict(on=100*sum(t<=1000/h for t in ages)/total('frames'),age=pct(ages,.99),change=median(chg),chain=median(chain),rss=total('rss')/1024/len(g),drop=total('discard'),miss=total('miss'),alloc=total('alloc'),stale=total('stale'),peak=max(d['peak_cache'] for d in g),chgmax=max(chg),tmax=max(chain)).items()}
def analyze(h):
 data={}
 for name in (names if h==90 else (list(names)[:4] if h==30 else ["full","lean"])):
  g=[json.loads((root/f'abl/{h}_{i}_{name}.json').read_text()) for i in range(3)]
  assert all(x['mode']==name and x['hz']==h for x in g)
  data[name]=dict(s=summarize(g,h),runs=[summarize([x],h) for x in g])
 for k,d in data.items():
  d['delta']={key:round(d['s'][key]-data['full']['s'][key],2) for key in labels}
  d['paired']={key:[round(a[key]-b[key],2) for a,b in zip(d['runs'],data['full']['runs'])] for key in labels}
 return data
def main():
 report={h:analyze(h) for h in (90,30,180)}
 with (root/'ablation.csv').open('w',encoding='utf-8-sig',newline='') as f:
  w=csv.writer(f);w.writerow(['Hz','配置','统计范围',*labels.values()])
  for h,group in report.items():
   for k,x in group.items():
    name=names[k] if k in list(names)[:4] else '关闭'+names[k]
    for label,row in [('汇总',x['s']),('相对完整',x['delta']),*enumerate(x['runs'],1)]:
     w.writerow([h,name,label,*row.values()])
     if label=='汇总':print(h,k,*row.values())
 (root/'aggregates.json').write_text(json.dumps(report))
 template=(root/'ablation.tmpl').read_text(encoding='utf-8-sig')
 (root/'EdgeHarness-Ablation.html').write_text(template.replace('DATA_HERE',json.dumps([report,names,labels],ensure_ascii=False)),encoding='utf8')
if __name__=='__main__':main()

