from app import *
def mem():
 return int(next(l for l in Path('/proc/meminfo').read_text().splitlines() if l.startswith('MemAvailable:')).split()[1])//1024
app=makeApp()
w=Window()
w.resize(1600,980)
w.show()
start=time.monotonic()
sent=False;ok=False
def tick():
 global sent,ok
 try:
  if time.monotonic()-start>140:raise TimeoutError()
  if not sent:
   assert w.brain.proc is None and w.send.isEnabled()
   print('IDLE no planner',mem(),flush=True)
   w.grab().scaledToWidth(1200,Qt.SmoothTransformation).save('idle17.jpg','JPG',90)
   w.fill('把红色方块放到绿色方块上面')
   sent=True;w.send.click()
   assert w.launching and w.busy
   return
  if w.busy:return
  print('RESULT',w.plan.toPlainText(),w.timing.text(),w.loadSeconds,mem(),flush=True)
  assert w.brain.ready and w.sim.stacked
  assert not w.preload.isVisible()
  w.openReports()
  for i in range(w.dialog.options.count()):w.dialog.pick(i)
  print('PASS',w.dialog.options.count(),flush=True)
  w.dialog.close()
  ok=True
 except Exception:traceback.print_exc()
 timer.stop();w.close()
timer=QTimer();timer.timeout.connect(tick);timer.start(900)
app.exec_()
sys.exit(0 if ok else 1)
