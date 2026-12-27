import unittest
from dualloop.rgb_frontier import Frontier

class TestFrontier(unittest.TestCase):
    def setUp(self):
        self.f=Frontier(dict(p00=[],p01=[],p10=['p00'],p11=['p01'],t0=['p10','p11'],t1=['t0']),True,{})
    def test_release(self):
        f=self.f
        f.defer('p00','lost')
        self.assertEqual(f.blocked(),{'p10','t0','t1'})
        f.complete(['p00','p01'])
        for k in ['p11','p00','p10','t0','t1']:
            self.assertEqual(f.next(),(k,))
            f.complete([k])
    def test_bound(self):
        f=self.f
        f.defer('p00','lost')
        f.complete(['p01','p11'])
        self.assertEqual(f.next(),('p00',))
        with self.assertRaises(ValueError):f.defer('p00','lost')
        with self.assertRaises(ValueError):f.defer('t0','handover')
    def test_precheck(self):
        f=self.f
        f.defer('p01','missing')
        self.assertEqual(f.next(),('p00',))
        f.complete(['p00'])
        self.assertEqual(f.next(),('p10',))
