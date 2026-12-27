import unittest
from types import SimpleNamespace
import numpy as np
from dualloop.rgb_scheduler import compile_graph,edge
from dualloop.color_perception import mask,detect
from dualloop.rgb_actions import Player
class RGBTests(unittest.TestCase):
    def setUp(self):
        self.obs={k:SimpleNamespace(x=x,y=y,hue=h) for k,x,y,h in [('p00',430,390,'blue'),('p01',420,-395,'green'),('t0',455,-100,'orange'),('t1',535,90,'orange')]}
        self.rules=dict(blue='left',green='right',orange='swap')
    def test_graph(self):
        levels,arms,g=compile_graph(self.obs,self.rules)
        self.assertEqual(levels,[('p00','p01'),('t0',),('t1',)])
        self.assertEqual(g['t0'],['p00','p01'])
        self.assertEqual(g['t1'],['t0'])
        self.obs['t1'].x=400
        self.assertEqual(compile_graph(self.obs,self.rules)[0][1],('t1',))
    def test_side(self):
        self.assertEqual(compile_graph(self.obs,self.rules,'left')[0],[('p00',)])
        with self.assertRaises(ValueError):compile_graph(self.obs,dict(self.rules,blue='right'))
    def test_no_signal(self):
        with self.assertRaises(ValueError):detect(np.zeros((600,960,3),np.uint8))
        with self.assertRaises(ValueError):mask(np.zeros((600,960),np.float32),'blue')
        with self.assertRaises(ValueError):edge(np.zeros((600,960,3),np.uint8),330,'back',305)
    def test_buffers(self):
        streams=[]
        for flag in (False,True):
            out=[]
            p=Player(None,np.zeros((2,27)),lambda a:out.append(a.copy()),flag)
            p.control=SimpleNamespace(check=lambda:None)
            p.blend({0:np.ones(7)},193)
            if p.pool:p.pool.shutdown()
            self.assertEqual(p.chunks,4)
            streams.append(np.array(out))
        np.testing.assert_array_equal(*streams)
