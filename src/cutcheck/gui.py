"""Bilingual local desktop launcher, without additional GUI dependencies."""
from __future__ import annotations

import os
import queue
import subprocess
import sys
import threading
import time
import webbrowser
from dataclasses import dataclass
from pathlib import Path

@dataclass(frozen=True)
class Job:
    paths: tuple[str, ...]
    output: str
    sample_fps: float
    thumbnails: bool
    audio: bool

    def command(self, executable: str|None = None) -> list[str]:
        if not self.paths:
            raise ValueError("Select at least one video or directory")
        if not 0.2 <= self.sample_fps <= 60:
            raise ValueError("Sample rate must be between 0.2 and 60")
        if Path(self.output).exists():
            raise ValueError("Output directory already exists")
        prefix=[executable or sys.executable,"--worker"] if getattr(sys,"frozen",False) else [executable or sys.executable,"-m","cutcheck"]
        cmd=prefix+["--output",self.output,
             "--sample-fps",str(self.sample_fps)]
        if not self.audio: cmd.append("--no-audio")
        if not self.thumbnails: cmd.append("--no-thumbnails")
        return cmd+["--",*self.paths]


def next_output(parent: Path, timestamp: str|None = None) -> Path:
    stem="cutcheck-"+(timestamp or time.strftime("%Y%m%d-%H%M%S"))
    result=parent/stem
    index=2
    while result.exists():
        result=parent/f"{stem}-{index}"; index+=1
    return result


def main() -> int:
    try:
        import tkinter as tk
        from tkinter import ttk, filedialog, messagebox
    except ImportError:
        print("Tkinter is unavailable. Install Python with Tcl/Tk support or use cutcheck CLI.",file=sys.stderr)
        return 1

    root=tk.Tk()
    root.title("CutCheck Local | 本地审片")
    root.geometry("760x650"); root.minsize(640,560)
    root.columnconfigure(0,weight=1); root.rowconfigure(0,weight=1)
    frame=ttk.Frame(root,padding=24);frame.grid(sticky="nsew")
    frame.columnconfigure(0,weight=1);frame.rowconfigure(3,weight=1);frame.rowconfigure(8,weight=1)
    ttk.Label(frame,text="CutCheck Local",font=("Segoe UI",24,"bold")).grid(row=0,column=0,sticky="w")
    ttk.Label(frame,text="本地批量审片 / Offline video QC • only candidate flags, verify manually.").grid(row=1,column=0,sticky="w",pady=(2,14))
    paths: list[str]=[]
    toolbar=ttk.Frame(frame);toolbar.grid(row=2,column=0,sticky="ew")
    listing=tk.Listbox(frame,selectmode="extended",height=5)
    listing.grid(row=3,column=0,sticky="nsew",pady=(8,12))
    def add(new: tuple[str,...]|list[str]):
        for p in new:
            if p and p not in paths:
                paths.append(p);listing.insert("end",p)
    def files():
        add(list(filedialog.askopenfilenames(title="选择成片 / Select videos",filetypes=[("Videos","*.mp4 *.mov *.mkv *.avi *.webm *.m4v"),("All files","*.*")])))
    def folder():
        add([filedialog.askdirectory(title="选择成片目录 / Select folder")])
    def remove():
        for i in reversed(listing.curselection()):listing.delete(i);paths.pop(i)
    controls=[ttk.Button(toolbar,text="添加视频 / Videos",command=files),ttk.Button(toolbar,text="添加目录 / Folder",command=folder),ttk.Button(toolbar,text="移除 / Remove",command=remove)]
    for w in controls:w.pack(side="left",padx=(0,8))
    output=ttk.Frame(frame); output.grid(row=4,column=0,sticky="ew",pady=6);output.columnconfigure(1,weight=1)
    ttk.Label(output,text="报告保存目录 / Report parent").grid(row=0,column=0,sticky="w",padx=(0,8))
    parent=tk.StringVar(value=str(Path.home()))
    ttk.Entry(output,textvariable=parent).grid(row=0,column=1,sticky="ew")
    def choose_output():
        selected=filedialog.askdirectory(title="Select report parent directory")
        if selected:parent.set(selected)
    browse=ttk.Button(output,text="浏览",command=choose_output);browse.grid(row=0,column=2,padx=(8,0))
    opts=ttk.Frame(frame);opts.grid(row=5,column=0,sticky="ew",pady=6)
    ttk.Label(opts,text="采样 fps").pack(side="left",padx=(0,5))
    fps=tk.StringVar(value="8");ttk.Spinbox(opts,from_=0.2,to=60,increment=1,textvariable=fps,width=6).pack(side="left",padx=(0,18))
    audio=tk.BooleanVar(value=True); thumbs=tk.BooleanVar(value=True)
    ttk.Checkbutton(opts,text="分析静音 / Audio",variable=audio).pack(side="left",padx=(0,12))
    ttk.Checkbutton(opts,text="关键帧 / Frames",variable=thumbs).pack(side="left")
    status=tk.StringVar(value="请选择视频 / Ready")
    progress=ttk.Progressbar(frame,mode="indeterminate");progress.grid(row=6,column=0,sticky="ew",pady=(12,3))
    ttk.Label(frame,textvariable=status).grid(row=7,column=0,sticky="w")
    log=tk.Text(frame,height=5,wrap="word",state="disabled",font=("Consolas",10))
    log.grid(row=8,column=0,sticky="nsew",pady=(6,10))
    actions=ttk.Frame(frame);actions.grid(row=9,column=0,sticky="ew")
    events: queue.Queue=queue.Queue()
    cancelled=threading.Event()
    proc_lock=threading.Lock()
    state={"process":None,"running":False,"report":None}
    def add_log(text):
        log.configure(state="normal");log.insert("end",text+"\n");log.see("end");log.configure(state="disabled")
    def worker(job:Job):
        proc=None
        try:
            env=os.environ.copy();env["PYTHONUTF8"]="1";env["PYTHONUNBUFFERED"]="1"
            flags=getattr(subprocess,"CREATE_NO_WINDOW",0) if os.name=="nt" else 0
            proc=subprocess.Popen(job.command(),stdout=subprocess.PIPE,stderr=subprocess.STDOUT,encoding="utf-8",errors="replace",env=env,creationflags=flags)
            with proc_lock:
                state["process"]=proc
                if cancelled.is_set():proc.terminate()
            assert proc.stdout is not None
            for line in proc.stdout:events.put(("log",line.rstrip()))
            code=proc.wait()
            report=Path(job.output)/"report.html"
            events.put(("finished",(code,report if report.is_file() else None,cancelled.is_set())))
        except (OSError,ValueError) as exc:
            events.put(("log",str(exc)));events.put(("finished",(1,None,cancelled.is_set())))
        finally:
            with proc_lock:state["process"]=None
    def start():
        try:
            destination=Path(parent.get()).expanduser()
            if not destination.is_dir():raise ValueError("Choose an existing report directory")
            job=Job(tuple(paths),str(next_output(destination)),float(fps.get()),thumbs.get(),audio.get())
            job.command()
        except (ValueError,OSError) as exc:
            messagebox.showerror("CutCheck",str(exc));return
        cancelled.clear();state["running"]=True;state["report"]=None
        start_btn.configure(state="disabled");cancel_btn.configure(state="normal");report_btn.configure(state="disabled")
        for c in controls:c.configure(state="disabled")
        status.set("正在分析 / Scanning…");progress.start(12)
        add_log(f"Report: {job.output}")
        threading.Thread(target=worker,args=(job,),daemon=True).start()
    def cancel():
        cancelled.set()
        with proc_lock:
            p=state["process"]
            if p is not None and p.poll() is None:
                try:p.terminate()
                except OSError:pass
        status.set("正在取消 / Cancelling…")
    def open_report():
        report=state["report"]
        if report is not None and report.is_file():webbrowser.open(report.resolve().as_uri())
    def tick():
        try:
            while True:
                kind,value=events.get_nowait()
                if kind=="log":add_log(value)
                elif kind=="finished":
                    code,report,was_cancelled=value
                    state["running"]=False;state["report"]=report
                    progress.stop()
                    start_btn.configure(state="normal");cancel_btn.configure(state="disabled")
                    if report:report_btn.configure(state="normal")
                    for c in controls:c.configure(state="normal")
                    status.set("已取消 / Cancelled" if was_cancelled else ("完成 / Done" if code==0 else "部分失败 / See log"))
        except queue.Empty:pass
        root.after(100,tick)
    start_btn=ttk.Button(actions,text="开始审片 / Scan",command=start);start_btn.pack(side="left")
    cancel_btn=ttk.Button(actions,text="取消 / Cancel",command=cancel,state="disabled");cancel_btn.pack(side="left",padx=8)
    report_btn=ttk.Button(actions,text="打开报告 / Open report",command=open_report,state="disabled");report_btn.pack(side="left")
    def close():
        if state["running"]:
            if not messagebox.askyesno("CutCheck","正在审片。取消当前任务？ / Cancel current scan?"):return
            cancel()
            def wait_close():
                if state["running"]:root.after(100,wait_close)
                else:root.destroy()
            root.after(100,wait_close)
        else:root.destroy()
    root.protocol("WM_DELETE_WINDOW",close)
    root.after(100,tick);root.mainloop();return 0

if __name__=="__main__":
    raise SystemExit(main())
