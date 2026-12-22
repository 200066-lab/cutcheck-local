import tempfile,unittest,subprocess,sys,json
from pathlib import Path
from cutcheck.cli import main

class DefaultDemoTests(unittest.TestCase):
    def test_default_settings_find_four_included_demo_events(self):
        repo=Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as td:
            d=Path(td);video=d/"demo.mp4";out=d/"qc"
            subprocess.run([sys.executable,str(repo/"examples"/"generate_demo.py"),str(video)],check=True)
            self.assertEqual(main([str(video),"--output",str(out)]),0)
            result=json.loads((out/"report.json").read_text(encoding="utf8"))
            kinds={f["kind"] for f in result["videos"][0]["findings"] if f["confidence"]!="info"}
            self.assertTrue({"black","flash","freeze","silence"}<=kinds,kinds)
            self.assertTrue((out/"report.html").is_file())
            self.assertTrue((out/"report.csv").is_file())
            self.assertTrue(list((out/"frames").glob("*.jpg")))
