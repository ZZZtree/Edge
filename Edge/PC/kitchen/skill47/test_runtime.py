from skill_runtime import *
import unittest
class Test(unittest.TestCase):
 def test_replay(self):
  for s in ['接近A 抬起 移至B上方 下降 夹紧 撤离 结束','接近B 抬起 移至A上方 下降 夹紧 撤离 结束','松开 移至C上方 抬起 移至D上方 下降 夹紧 撤离 结束','接近D 抬起 移至C上方 下降 夹紧 撤离 结束']:
   self.assertNotEqual(validate(s),'通过')
 def test_pair(self):
  for a in 'ABCD':
   for b in 'ABCD':
    if a==b:
     with self.assertRaises(ValueError):compile_move(a+b)
    else:self.assertEqual(validate(' '.join(compile_move(a+b))),'通过')
 def test_hand(self):
  for i,name in enumerate('拇指 食指 中指 无名指 小指'.split()):
   for angle in range(0,41,10):
    v=expand(name+str(angle)+'度')
    self.assertEqual(v,'0000'*i+'0'+str(angle//10)*3+'0000'*(4-i))
  with self.assertRaises(ValueError):expand('食指80度')
 def test_dag(self):
  g=Gate()
  a,b,c=Job('a',frozenset('L')),Job('b',frozenset('R')),Job('c',frozenset('LR'),('a','b'))
  self.assertEqual([g.admit(x) for x in (a,b,c)],['start','start','wait'])
  g.finish(a,True);g.finish(b,True)
  self.assertEqual(g.admit(c),'start')
  self.assertEqual(g.admit(Job('d',frozenset('R'))),'busy')
 def test_cancel(self):
  g=Gate();a=Job('a',frozenset('R'));b=Job('b',a.resources,revision=1)
  g.admit(a); self.assertEqual(g.change(),('a',))
  self.assertEqual(g.admit(a),'stale')
  self.assertEqual(g.admit(b),'busy')
  self.assertFalse(g.finish(a,True))
  self.assertEqual(g.admit(b),'start')
  self.assertFalse(g.finish(b,False))
  self.assertFalse(g.done)
if __name__=='__main__':unittest.main()

