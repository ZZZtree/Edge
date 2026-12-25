from app import *
class Offline(Window):
 def start(self): pass
app=makeApp()
w=Offline()
w.resize(1540,940)
assert [w.strategy.itemData(i) for i in range(w.strategy.count())]==list('rmhcg')
w.busy=True
w.updateButtons()
assert not w.strategy.isEnabled()
w.busy=False
w.updateButtons()
assert w.strategy.isEnabled()
d=Reports(w)
assert d.data
for i in range(len(d.data)):
 d.pick(i)
 assert all(d.trend.series)
 assert d.table.rowCount()>10
assert d.data[0][1][0].get("age_limit_ms")==160
print('PASS reports',len(d.data),'modes',w.strategy.count())
d.close()
w.close()
