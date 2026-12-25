"""Record only the Qt simulator window, saving its frame timestamps."""
from app import *
app=makeApp();w=Window();w.switch(2);w.showMaximized()
base=time.monotonic();start=None;submitted=False;stop=None;ok=False
out=Path('demo-frames');out.mkdir(exist_ok=False)
def run():
 global start,submitted,stop,ok
 t=time.monotonic()
 if t-base>70 or w.sim.failed:timer.stop();print(w.plan.toPlainText());w.close();return
 if start is None:
  if not w.send.isEnabled():return
  w.fill('拧开瓶盖，把盖子放到右托盘')
  start=t
 if not submitted and t-start>.9:
  submitted=True;w.send.click()
 if submitted and stop is None and w.send.isEnabled():
  stop=t;print(w.detail,w.plan.toPlainText(),w.timing.text(),flush=True)
 w.grab().save(str(out/('%06d.jpg'%round(1000*(t-start)))),'JPG',88)
 if stop and t-stop>1.3:
  ok=w.sim.done=={'right'};timer.stop();w.close()
timer=QTimer();timer.timeout.connect(run);timer.setTimerType(Qt.PreciseTimer);timer.start(50)
app.exec_();sys.exit(0 if ok else 1)
