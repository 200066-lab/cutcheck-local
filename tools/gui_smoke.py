"""Run a real desktop GUI scan/cancel/restart smoke test with synthetic media."""
from __future__ import annotations
import json
import pathlib
import shutil
import subprocess
import sys
import tempfile
import time
import tkinter as tk
from tkinter import ttk, filedialog
from cutcheck import gui

def main():
    repo=pathlib.Path(__file__).resolve().parents[1]
    with tempfile.TemporaryDirectory() as d:
        out=pathlib.Path(d); video=out/"demo.mp4"
        subprocess.run([sys.executable,str(repo/"examples"/"generate_demo.py"),str(video)],check=True)
        other=[]
        for i in range(8):
            dest=out/f"copy {i}.mp4";shutil.copyfile(video,dest);other.append(str(dest))
        root=tk.Tk();root.withdraw();original_tk=tk.Tk
        tk.Tk=lambda:root
        filedialog.askopenfilenames=lambda **kw:tuple([str(video),*other])
        filedialog.askdirectory=lambda **kw:str(out)
        def widgets(w):
            yield w
            for c in w.winfo_children():yield from widgets(c)
        def button(prefix):
            return next(w for w in widgets(root) if isinstance(w,ttk.Button) and str(w.cget("text")).startswith(prefix))
        def wait_finished():
            end=time.monotonic()+45
            while time.monotonic()<end:
                root.update()
                if str(button("开始审片").cget("state"))=="normal":return
                time.sleep(.03)
            raise RuntimeError("GUI scan timed out")
        def run_ui():
            button("添加视频").invoke();button("浏览").invoke()
            button("开始审片").invoke();button("取消").invoke();wait_finished()
            status=[str(root.getvar(w.cget("textvariable"))) if str(w.cget("textvariable")) else str(w.cget("text")) for w in widgets(root) if isinstance(w,ttk.Label)]
            assert any("Cancelled" in s for s in status),status
            listing=next(w for w in widgets(root) if isinstance(w,tk.Listbox))
            listing.selection_set(1,"end");button("移除").invoke()
            button("开始审片").invoke();wait_finished()
            reports=list(out.glob("cutcheck-*/report.json"))
            good=[p for p in reports if json.loads(p.read_text(encoding="utf8"))["videos"] and json.loads(p.read_text(encoding="utf8"))["videos"][0].get("file")=="demo.mp4"]
            assert len(good)==1,reports
            data=json.loads(good[0].read_text(encoding="utf8"))
            kinds={i["kind"] for i in data["videos"][0]["findings"] if i["confidence"]!="info"}
            assert {"black","flash","freeze","silence"}<=kinds,kinds
            assert str(button("打开报告").cget("state"))=="normal"
            assert (good[0].parent/"report.html").is_file() and (good[0].parent/"report.csv").is_file()
            print("GUI smoke passed: files, cancel, restart, 4 default detectors, HTML/CSV/JSON and report button")
            root.destroy()
        root.mainloop=run_ui
        try:gui.main()
        finally:tk.Tk=original_tk

if __name__=="__main__":main()
