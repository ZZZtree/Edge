from studio31 import *
app=QApplication([])
w=Studio()
w.show()
w.engine.log.connect(print)
jobs=[('step','把绿色方块放到蓝色方块上面。'),('run','把绿色方块放到红色方块上面。'),('run','把绿色方块放到红色方块上面。'),('run','把绿色方块放到蓝色方块上面。')]
def advance():
 if w.busy:return
 if not jobs:
    print('FINAL',w.judge.text(),w.state.text())
    timer.stop()
    w.grab().save('/dev/shm/ehmini/ui31.png')
    w.close()
    return
 k,g=jobs.pop(0);w.prompt.setText(g);w.submit(k)
timer=QTimer()
timer.timeout.connect(advance);timer.start(200)
app.exec_()
