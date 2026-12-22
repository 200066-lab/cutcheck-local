import tempfile, unittest
from pathlib import Path
from cutcheck.gui import Job,next_output

class GuiJobTests(unittest.TestCase):
    def test_argument_list_preserves_spaces_and_optionlike_names(self):
        with tempfile.TemporaryDirectory() as td:
            job=Job(("my shot.mp4","--odd.mp4"),str(Path(td)/"out"),12,False,False)
            cmd=job.command("python")
            self.assertEqual(cmd[:3],["python","-m","cutcheck"])
            self.assertEqual(cmd[-3:],["--","my shot.mp4","--odd.mp4"])
            self.assertIn("--no-audio",cmd)
            self.assertIn("--no-thumbnails",cmd)
    def test_next_output_never_overwrites(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td);first=next_output(p,"fixed");first.mkdir()
            self.assertNotEqual(first,next_output(p,"fixed"))
    def test_reject_existing_report(self):
        with tempfile.TemporaryDirectory() as td:
            with self.assertRaises(ValueError):Job(("a.mp4",),td,8,True,True).command()
    def test_no_inputs(self):
        with self.assertRaises(ValueError):Job((),"unused",8,True,True).command()

    def test_frozen_worker_uses_own_executable(self):
        import sys
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as td:
            with patch.object(sys,"frozen",True,create=True):
                cmd=Job(("demo.mp4",),str(Path(td)/"out"),8,True,True).command("CutCheck.exe")
            self.assertEqual(cmd[:2],["CutCheck.exe","--worker"])