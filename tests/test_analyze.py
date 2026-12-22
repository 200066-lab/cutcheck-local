import unittest
import numpy as np
from cutcheck.analyze import Config,Sample,analyze_samples,analyze_audio_blocks,spans
from cutcheck.report import tc

def sample(t,v):
    return Sample(t,np.full((8,8,3),v,np.float32))

class DetectorTests(unittest.TestCase):
    def test_flash_rebound(self):
        s=[sample(i/8,x) for i,x in enumerate([.3,.3,.92,.3,.3])]
        issues=analyze_samples(s,Config())
        self.assertEqual(len([x for x in issues if x.kind=="flash"]),1)
        self.assertAlmostEqual(next(x.start for x in issues if x.kind=="flash"),.25)
    def test_persistent_cut_not_flash(self):
        s=[sample(i/8,x) for i,x in enumerate([.15,.15,.85,.85,.85])]
        issues=analyze_samples(s,Config())
        self.assertFalse(any(x.kind=="flash" for x in issues))
        self.assertTrue(any(x.kind=="hard_cut" for x in issues))
    def test_black_and_freeze_distinct(self):
        s=[sample(i/8,0.0 if i<8 else .5) for i in range(24)]
        issues=analyze_samples(s,Config(),3)
        self.assertEqual(next(x.start for x in issues if x.kind=="black"),0)
        self.assertEqual(next(x.start for x in issues if x.kind=="freeze"),1)
    def test_timestamp_gap_not_freeze(self):
        s=[sample(0,.5),sample(20,.5)]
        self.assertFalse(analyze_samples(s,Config()))
    def test_silence_threshold(self):
        issues=analyze_audio_blocks([(i/10,(i+1)/10,-85) for i in range(10)],Config())
        self.assertEqual(len(issues),1)
        self.assertAlmostEqual(issues[0].end,1)
    def test_span_gap_and_timecode(self):
        self.assertEqual(spans([(0,.5),(.5,1),(2,2.2)],.8),[(0,1)])
        self.assertEqual(tc(3661.25),"01:01:01.250")
    def test_invalid_threshold(self):
        with self.assertRaises(ValueError): Config(sample_fps=0).validate()

    def test_multi_sample_flash(self):
        s=[sample(i/16,x) for i,x in enumerate([.3,.3,.92,.92,.92,.92,.3,.3])]
        issues=analyze_samples(s,Config(sample_fps=16))
        flashes=[x for x in issues if x.kind=="flash"]
        self.assertEqual(len(flashes),1)
        self.assertAlmostEqual(flashes[0].start,2/16)
        self.assertAlmostEqual(flashes[0].end,6/16)

    def test_local_motion_not_freeze(self):
        s=[]
        for i in range(24):
            a=np.zeros((96,96,3),np.float32)+.3
            a[20:50,i:i+10]=.8
            s.append(Sample(i/8,a))
        self.assertFalse(any(x.kind=="freeze" for x in analyze_samples(s,Config())))