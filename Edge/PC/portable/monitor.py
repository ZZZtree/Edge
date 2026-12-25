from pathlib import Path
import os,time,glob,resource,ctypes
lib=ctypes.CDLL(None)
def stats():
 x=resource.getrusage(resource.RUSAGE_SELF)
 return [x.ru_nvcsw,x.ru_nivcsw,x.ru_utime+x.ru_stime]
def diff(a):return [v-u for v,u in zip(stats(),a)]
def sample(start,stop,send,pid):
 rail=Path(glob.glob('/sys/bus/i2c/drivers/ina3221/1-0040/hwmon/hwmon*')[0])
 files=[open(rail/f'{name}{j}_input') for j in range(1,4) for name in ['in','curr']]
 files+=list(map(open,['/sys/class/devfreq/17000000.gpu/device/load','/sys/class/thermal/thermal_zone8/temp']))
 def read(f):
  f.seek(0);return int(f.read())
 out=[]
 time.sleep(max(0,start-time.monotonic()))
 while not stop.is_set():
  t=time.monotonic()-start
  a=list(map(read,files))
  watts=[a[j]*a[j+1]*1e-6 for j in [0,2,4]]
  out.append([round(t,5),*watts,a[6]/10,a[7]/1000,len(os.listdir('/proc/%d/task'%pid))])
  stop.wait(.025)
 send.put(out)

