import unittest
from dualloop.sight_gate import VisualGate
import numpy as np
class VisualTest(unittest.TestCase):
    def test_no_camera(self):
        g=VisualGate(True)
        frame=(np.zeros((16,16,3),np.uint8),np.zeros((16,16),np.float32))
        self.assertEqual(g.observe('table',(frame,)*3),'UNKNOWN')
    def test_incomplete_history(self):
        g=VisualGate(True)
        g.camera.read=lambda _:dict(top=-76)
        self.assertEqual(g.observe('back',()),'UNKNOWN')
        g.hist['table']=dict(top=-192)
        self.assertEqual(g.observe('back',()),'UNKNOWN')
    def test_return(self):
        g=VisualGate(True)
        g.hist=dict(table=dict(top=-192),open=dict(top=-75),probe=dict(top=-69),grip=dict(top=-76,rw=4000))
        g.camera.read=lambda _:dict(top=-76)
        self.assertEqual(g.observe('back',()),'UNVERIFIED')
        g.hist['grip']['rw']=12500
        self.assertEqual(g.observe('back',()),'TRANSFER_CANDIDATE')
        g.camera.read=lambda _:dict(top=-89)
        self.assertEqual(g.observe('alone',()),'UNVERIFIED')
        g.camera.read=lambda _:dict(top=-69)
        self.assertEqual(g.observe('back',()),'UNVERIFIED')
