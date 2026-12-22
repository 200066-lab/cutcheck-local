"""Build a Windows onedir distribution using an isolated build environment."""
import argparse
from pathlib import Path
import subprocess
import sys

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--output",type=Path,required=True)
    args=p.parse_args()
    root=Path(__file__).resolve().parents[1]
    target=args.output.resolve()
    if target.exists():
        p.error("Output must be a new directory")
    target.mkdir(parents=True)
    subprocess.run([sys.executable,"-m","PyInstaller","--noconfirm","--clean","--onedir",
        "--name","CutCheck","--distpath",str(target/"dist"),"--workpath",str(target/"build"),
        "--specpath",str(target),"--collect-all","av","--paths",str(root/"src"),
        str(root/"tools"/"portable_entry.py")],check=True)

if __name__=="__main__":main()