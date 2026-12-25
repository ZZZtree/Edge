import csv,sys,statistics
from pathlib import Path
p=Path(sys.argv[1])
out=[]
for f in sorted(p.glob('[123]-*.csv')):
 with f.open() as handle:
  sysrow,s,*c=list(csv.reader(handle))
 assert len(c)==4
 a=[s]+c
 assert all(int(x[1])==int(x[2]) and not any(map(int,x[3:6])) for x in a)
 out.append([f.stem.split('-')[1],f.stem[0],float(sysrow[3]),float(sysrow[4]),(int(sysrow[5])+int(sysrow[6]))/float(sysrow[1]),sum(int(x[7]) for x in c)/1e6/4,float(s[9]),float(s[10]),float(s[12]),max(float(x[9]) for x in c),max(float(x[11]) for x in c),max(int(x[6]) for x in a)])
assert len(out)==9
with (p/'summary.csv').open('w',newline='') as f:
 w=csv.writer(f)
 w.writerow('mode round cores peak_RSS_MiB switches_s copy_MB_s sensor_p99_ms sensor_p999_ms sensor_over1_pct worst_camera_p99_ms camera_max_ms peak_slots'.split())
 w.writerows(out)
 for mode in ['copy','single','share']:
  vals=[round(statistics.median(col),5) for col in list(zip(*(x for x in out if x[0]==mode)))[2:]]
  print(mode,vals)
  w.writerow([mode,'median']+vals)
