from gallery import *
from statistics import mean
for a in data:
 h=a['history']
 err=[abs(r['image_dz']-r['z']) for r in h if r['image_dz']!=None]
 print(a['tag'],len(h),len(err),round(mean(err),2),round(max(err),2),h[-1]['z'],h[-1]['image_dz'])
for name in ['trials','sweep','yaw']:
 q=rows(name)
 print(name,len(q),sum(r['ok'] for r in q),sum(r['desk']>0 for r in q),sum(r['min_mm']<-200 for r in q))
for a in rows('air'):
 if a['level']==3:print(a['case'],a['actual'])
(base/'validate.tmp.js').write_text(html.split('<script>')[1].split('</script>')[0],encoding='utf8')
