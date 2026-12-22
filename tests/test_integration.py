import tempfile, unittest
from pathlib import Path
import av
import numpy as np
from cutcheck.cli import main
import json

class EndToEndTests(unittest.TestCase):
    def test_synthetic_video_to_report(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/"synthetic.mp4"
            with av.open(str(p),"w") as c:
                stream=c.add_stream("mpeg4",rate=8);stream.codec_context.width=64;stream.codec_context.height=64;stream.codec_context.pix_fmt="yuv420p"
                for i in range(32):
                    gray=0 if i<8 else (240 if i==12 else 90)
                    a=np.full((64,64,3),gray,dtype=np.uint8)
                    f=av.VideoFrame.from_ndarray(a,format="rgb24")
                    for packet in stream.encode(f): c.mux(packet)
                for packet in stream.encode(): c.mux(packet)
            out=Path(td)/"result"
            self.assertEqual(main([str(p),"--output",str(out),"--no-audio"]),0)
            report=json.loads((out/"report.json").read_text())
            kinds={x["kind"] for x in report["videos"][0]["findings"]}
            self.assertTrue({"black","flash","freeze"}.issubset(kinds))
            self.assertTrue((out/"report.html").is_file())
            self.assertTrue((out/"report.csv").is_file())
            self.assertTrue(list((out/"frames").glob("*.jpg")))

    def test_audio_silence_from_media(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/"sound.mp4"
            with av.open(str(p),"w") as c:
                v=c.add_stream("mpeg4",rate=8);v.codec_context.width=64;v.codec_context.height=64;v.codec_context.pix_fmt="yuv420p"
                a=c.add_stream("aac",rate=8000);a.codec_context.layout="mono"
                for i in range(24):
                    f=av.VideoFrame.from_ndarray(np.full((64,64,3),100+i%2,dtype=np.uint8),format="rgb24")
                    for packet in v.encode(f):c.mux(packet)
                for packet in v.encode(): c.mux(packet)
                for i in range(24):
                    arr=np.zeros((1,1000),dtype=np.float32) if 8<=i<16 else (.3*np.sin(2*np.pi*350*np.arange(1000)/8000)).astype(np.float32).reshape(1,-1)
                    f=av.AudioFrame.from_ndarray(arr,format="fltp",layout="mono");f.sample_rate=8000;f.pts=i*1000
                    from fractions import Fraction
                    f.time_base=Fraction(1,8000)
                    for packet in a.encode(f):c.mux(packet)
                for packet in a.encode():c.mux(packet)
            out=Path(td)/"sound-qc"
            self.assertEqual(main([str(p),"--output",str(out),"--no-thumbnails"]),0)
            result=json.loads((out/"report.json").read_text())["videos"][0]
            self.assertTrue(result["metadata"]["has_audio"])
            silence=[x for x in result["findings"] if x["kind"]=="silence"]
            self.assertEqual(len(silence),1)
            self.assertGreaterEqual(silence[0]["start"],.85)
            self.assertLessEqual(silence[0]["end"],2.15)
    def test_duplicate_basenames_and_missing_audio(self):
        import shutil
        with tempfile.TemporaryDirectory() as td:
            r=Path(td); a=r/"a"; b=r/"b"; a.mkdir(); b.mkdir()
            p=a/"12.mp4"
            with av.open(str(p),"w") as c:
                v=c.add_stream("mpeg4",rate=8);v.codec_context.width=64;v.codec_context.height=64;v.codec_context.pix_fmt="yuv420p"
                for i in range(16):
                    f=av.VideoFrame.from_ndarray(np.zeros((64,64,3),np.uint8),format="rgb24")
                    for packet in v.encode(f):c.mux(packet)
                for packet in v.encode():c.mux(packet)
            shutil.copyfile(p,b/"12.mp4")
            out=r/"qc"
            self.assertEqual(main([str(a),str(b),"--output",str(out),"--no-thumbnails"]),0)
            videos=json.loads((out/"report.json").read_text())["videos"]
            self.assertEqual(len(videos),2)
            self.assertNotEqual(videos[0]["file"], videos[1]["file"])
            self.assertFalse(any(v["audio_checked"] for v in videos))
            self.assertIn("No audio track",(out/"report.html").read_text(encoding="utf8"))