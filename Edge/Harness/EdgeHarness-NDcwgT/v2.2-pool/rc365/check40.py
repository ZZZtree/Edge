from runtime40 import *
app=QApplication([])
u=UI();u.show();i=0
def check():
 global i
 if u.stage=='busy':return
 print(i,u.stage,u.log.toPlainText().splitlines()[-2:])
 if i==0:u.drafts.setText('把正方形放在长方形上面')
 keys=['plan','all','draft','all']
 if i==4 or not u.buttons[keys[i]].isEnabled():
  print(u.log.toPlainText());u.close();return
 j=keys[i];i+=1;u.buttons[j].click()
timer=QTimer();timer.timeout.connect(check);timer.start(350)
app.exec_()
