from pathlib import Path
s=Path('ui365.py').read_text()
s=s[s.index('class Window'):]
s=s.replace('RoboCasa365 × Marvin','RoboCasa365 × Marvin · 指令实验').replace('self.worker=Worker()',"""self.setStyleSheet(self.styleSheet()+'QLineEdit{background:white;color:#142d40;font-size:19px;border:2px solid #24c3ad;border-radius:7px;padding:10px}')
  self.worker=Worker()""")
s=s.replace("c=QComboBox()", """self.mode=QComboBox();self.mode.addItems(['千问 + 规则校验','千问 · 分歧即停','仅规则执行']);h.addWidget(self.mode)
  c=QComboBox()""")
s=s[:s.index("  self.status=")]+"""  self.status=QLabel('加载中…');v.addWidget(self.status)
  v.addWidget(QLabel('独立工位自动切换   /   仿真滑台辅助   /   拉抽屉和冰箱门使用加装握把   /   点击示例填入指令'))
  h=QHBoxLayout();v.addLayout(h)
  self.controls=[self.mode]
  for t in examples:
   b=QPushButton(t);h.addWidget(b);b.clicked.connect(lambda _,x=t:self.prompt.setText(x));self.controls.append(b)
  h=QHBoxLayout();v.addLayout(h)
  h.addWidget(QLabel('输入指令'))
  self.prompt=QLineEdit();self.prompt.setPlaceholderText('例如：把纸盒搬到右侧');h.addWidget(self.prompt,1)
  self.go=QPushButton('发送并执行');self.go.setStyleSheet('background:#087669;color:white')
  self.go.clicked.connect(self.submit);self.prompt.returnPressed.connect(self.submit);h.addWidget(self.go)
  reset=QPushButton('重置工位');reset.clicked.connect(lambda:self.send('@reset'));h.addWidget(reset)
  self.controls.extend([self.prompt,self.go,reset])
"""+s[s.index('  self.lock(True)'):]
s=s.replace("self.send('view')","self.send('@view')").replace(' def send(self,op):',""" def submit(self):
  if self.prompt.text().strip() and not self.busy:self.send(self.prompt.text().strip())
 def send(self,op):""").replace('self.worker.q.put(op)','self.worker.q.put((op,self.mode.currentIndex()))').replace("self.worker.q.put('exit')","self.worker.q.put(None)")
s=s.replace('sys.exit(app.exec_())',"""if '--test' in sys.argv:
 from PyQt5.QtCore import QTimer
 cmds=iter(examples[:2])
 def check():
  if w.busy:QTimer.singleShot(300,check);return
  print(w.status.text(),w.notes.toPlainText().splitlines()[-1])
  t=next(cmds,None)
  if not t:
   print(w.notes.toPlainText());w.close();return
  w.prompt.setText(t);w.grab().save('/dev/shm/qt366.png');w.go.click();QTimer.singleShot(500,check)
 QTimer.singleShot(500,check)
sys.exit(app.exec_())""")
Path('ui366.py').write_text(Path('panel366.py').read_text()+'\n'+s)
