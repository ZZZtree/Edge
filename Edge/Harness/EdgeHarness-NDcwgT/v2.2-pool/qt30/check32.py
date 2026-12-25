from studio32 import *
app=QApplication([])
w=Studio()
w.show()
n=0
def tick():
 global n
 if not w.busy and not w.active():
  if not n:
   w.scene.setCurrentIndex(3)
  else:
   p=w.pages[3]
   print(n,p.status.text(),p.decision.text(),p.log.toPlainText().splitlines()[-1:])
   w.grab().save('/dev/shm/ehmini/qt32-%s.png'%n)
   if n<4:p.submit('step')
   else:
    print(p.log.toPlainText())
    w.close()
    return
  n+=1
 QTimer.singleShot(300,tick)
QTimer.singleShot(500,tick)
app.exec_()
