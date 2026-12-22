from __future__ import annotations
import argparse
from dataclasses import fields
from pathlib import Path
import sys
from . import __version__
from .analyze import Config, inspect, thumbnail
from .report import write_reports

EXTS={".mp4",".mov",".mkv",".avi",".webm",".m4v",".mpg",".mpeg"}

def inputs(paths:list[str]) -> list[Path]:
    seen=set(); result=[]
    for raw in paths:
        p=Path(raw).expanduser()
        if not p.exists(): raise ValueError(f"Input not found: {p}")
        candidates=sorted(x for x in p.iterdir() if x.is_file() and x.suffix.lower() in EXTS) if p.is_dir() else [p]
        for item in candidates:
            resolved=item.resolve()
            if resolved not in seen:
                seen.add(resolved);result.append(resolved)
    if not result: raise ValueError("No video files found")
    return result

def main(argv:list[str]|None=None)->int:
    parser=argparse.ArgumentParser(description="Find video QC candidates offline.")
    parser.add_argument("--version",action="version",version=__version__)
    parser.add_argument("inputs",nargs="+",help="Video files or non-recursive folders")
    parser.add_argument("--output",default="cutcheck-report",help="New report directory (must not exist)")
    parser.add_argument("--no-audio",action="store_true")
    parser.add_argument("--no-thumbnails",action="store_true")
    parser.add_argument("--max-thumbnails",type=int,default=50,help="Maximum candidate groups per video")
    parser.add_argument("--fail-on-candidate",action="store_true",help="Return 2 when any candidates exist; informational cuts excluded")
    for field in fields(Config):
        parser.add_argument("--"+field.name.replace("_","-"),type=float,default=field.default)
    args=parser.parse_args(argv)
    cfg=Config(**{f.name:getattr(args,f.name) for f in fields(Config)})
    try:
        cfg.validate()
        videos=inputs(args.inputs)
        if args.max_thumbnails<0: raise ValueError("max-thumbnails cannot be negative")
        out=Path(args.output).resolve()
        out.mkdir(parents=True,exist_ok=False)
    except (ValueError,OSError) as exc:
        parser.error(str(exc))
    results=[]
    name_counts={p.name.casefold():sum(q.name.casefold()==p.name.casefold() for q in videos) for p in videos}
    any_candidates=False; error=False
    for index,p in enumerate(videos,1):
        label=f"{p.name} [video {index:03}]" if name_counts[p.name.casefold()]>1 else p.name
        try:
            meta,findings=inspect(p,cfg,not args.no_audio)
            entries=[i.as_dict() for i in findings]
            count=0
            for k,issue in enumerate(entries,1):
                if issue["confidence"]=="info": continue
                any_candidates=True
                if args.no_thumbnails or count>=args.max_thumbnails: continue
                count+=1
                directory=out/"frames";directory.mkdir(exist_ok=True)
                issue["images"]=[]
                # Before, inside, and after the candidate; clamp against duration.
                mid=(issue["start"]+issue["end"])/2
                times=[max(0,issue["start"]-.35),mid,issue["end"]+.35]
                for j,t in enumerate(times):
                    if meta["duration"] is not None: t=min(t,max(0,meta["duration"]-.08))
                    name=f"v{index:03}-i{k:04}-{j}.jpg"
                    try: thumbnail(p,t,directory/name)
                    except (OSError,ValueError,av_error()): continue
                    issue["images"].append("frames/"+name)
            results.append({"file":label,"metadata":meta,"audio_checked":bool(not args.no_audio and meta["has_audio"]),"findings":entries})
            print(f"{label}: {sum(x['confidence']!='info' for x in entries)} candidates")
        except (OSError,ValueError,av_error()) as exc:
            error=True;results.append({"file":label,"error":str(exc).replace(str(p),p.name)})
            print(f"{p.name}: ERROR {exc}",file=sys.stderr)
    write_reports(out,results,cfg)
    print(f"Report: {out/'report.html'}")
    return 1 if error else (2 if args.fail_on_candidate and any_candidates else 0)

def av_error():
    from av.error import FFmpegError
    return FFmpegError

if __name__=="__main__":
    raise SystemExit(main())
