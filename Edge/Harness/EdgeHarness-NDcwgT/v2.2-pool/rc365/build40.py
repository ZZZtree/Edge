from pathlib import Path
s=Path('managed_ui.py').read_text().split('app=QApplication')[0]
s=s.replace("state=list(w.placed)","state=list(getattr(w,'expected',w.placed))")
s=s.replace("    w.note.emit(f'后续草案", "    w.cache[(goal.strip(),tuple(state))]=(result,ms)\n    w.note.emit(f'后续草案")
s=s.replace("self.q=queue.Queue()","self.q=queue.Queue();self.cache={};self.expected=[]")
s=s.replace("self.placed=[]","self.placed=[];self.expected=[];self.cache.clear()")
s=s.replace("     with load_jobs(self,''):raw,ms=self.rt.plan(goal,k.parts,k.slots, self.placed or None)", """     key=(goal.strip(),tuple(self.placed))
     item=self.cache.pop(key,None)
     if item:
      raw,ms=item
      self.note.emit(f'命中已复核的草案 · 原计算 {ms:.0f} ms · 无需重新调用')
      ms=0
     else:
      with load_jobs(self,''):raw,ms=self.rt.plan(goal,k.parts,k.slots, self.placed or None)""")
s=s.replace("     self.note.emit(f\"首 token","     if not item:self.note.emit(f\"首 token")
s=s.replace('      with load_jobs(self,drafts):',"""      self.cache.clear()
      self.expected=[v for v in self.placed if not v.startswith(k.parts[i]+'→')]+[k.parts[i]+'→'+targets['ABCD12345678'.index(j)]]
      before=[k.pos(u).copy() for u in range(4)]
      with load_jobs(self,drafts if not self.todo else ''):""").replace("      drafts=''","      if any(np.linalg.norm(k.pos(u)-before[u])>.01 for u in range(4) if u!=i):\n       self.cache.clear();self.note.emit('其他物体发生位移，草案作废')")
s=s.replace("      if not ok or count==0:", "      if not ok or not k.verify(i,j)[0] or count==0:")
s=s.replace("    traceback.print_exc();","    self.cache.clear();traceback.print_exc();")
s=s.replace('可选后续指令，用中文分号分隔。执行期间只生成草案。','后续指令用；分隔，末段动作中预计算。完成后点击「取下一条」核对计划。')
s=s.replace("  self.goal.textChanged.connect", """  nxt=QPushButton('取下一条');bar.addWidget(nxt);self.buttons['draft']=nxt
  def consume():
   seq=[g.strip() for g in self.drafts.text().replace(';','；').split('；') if g.strip()]
   if not seq:self.log.appendPlainText('请先输入后续指令');return
   self.goal.setText(seq.pop(0));self.drafts.setText('；'.join(seq));self.send('plan')
  nxt.clicked.connect(consume)
  self.goal.textChanged.connect""")
s=s.replace("self.mode.setEnabled(state", "self.stage=state;self.mode.setEnabled(state").replace("key in ('reset','shuffle')","(key=='draft' and state=='plan') or key in ('reset','shuffle')").replace('self.drafts.text()))',"self.drafts.text().replace(';','；')))")
Path('runtime40.py').write_text(s)

