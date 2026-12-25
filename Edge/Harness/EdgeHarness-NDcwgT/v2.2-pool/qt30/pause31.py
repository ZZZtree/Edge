from studio31 import *
app=QApplication([])
w=Studio()
w.show()
w.engine.log.connect(print)
phase=0
def advance():
 global phase
 if phase==0 and not w.busy:
    phase=1;w.submit("run")
 elif phase==1 and w.engine.history==[] and w.engine.count>20:
    w.hold()
    for color in ['蓝','红']:
        w.prompt.setText("把绿色方块放到"+color+"色方块上面。")
        w.submit("run")
    phase=2
    print("PAUSED",w.pending)
 elif phase==2 and not w.busy:
    print('FINAL',w.judge.text(),w.state.text(),w.engine.history)
    timer.stop()
    w.grab().save('/dev/shm/ehmini/paused31.png')
    w.close()
timer=QTimer()
timer.timeout.connect(advance);timer.start(50)
app.exec_()
