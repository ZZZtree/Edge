import unittest
from types import SimpleNamespace
import numpy as np
from dualloop.rgb_repair import Repair,confirm,landing

class TestRepair(unittest.TestCase):
    def setUp(self):
        self.ctx=SimpleNamespace(id=7,phase=lambda s:None,check=lambda:None,emit=lambda *a,**k:None)
    def test_budget(self):
        r=Repair('full',{})
        for name in ('a','a','b','c','d'):
            with self.assertRaises(ValueError):r.insert(self.ctx,name,'failure',[('retry',lambda:False)])
        self.assertEqual(len(r.log),3)
    def test_cancel_during_repair(self):
        r=Repair('full',{})
        def stop():raise RuntimeError('cancelled')
        def run():
            self.ctx.check=stop
            return True
        with self.assertRaises(RuntimeError):r.insert(self.ctx,'a','failure',[('pick',run)])
        self.assertEqual(r.log[0]['status'],'aborted')
    def test_image(self):
        a=np.zeros((600,960,3),np.uint8)
        ref=SimpleNamespace(hue='orange',row=280)
        a[265:295,300:520]=[255,116,20]
        self.assertTrue(confirm(a,a,ref))
        self.assertFalse(confirm(np.zeros_like(a),a,ref))
        self.assertFalse(confirm(np.roll(a,35,axis=0),a,ref))
        self.assertFalse(confirm(np.full_like(a,[255,116,20]),a,ref))
        self.assertFalse(landing(a,'t0'))
    def test_order(self):
        seq=[]
        r=Repair('full',{})
        self.assertTrue(r.insert(self.ctx,'a','failure',[('inspect',lambda:seq.append(1)),('fix',lambda:True),('next',lambda:seq.append(2))]))
        self.assertEqual(seq,[1])
