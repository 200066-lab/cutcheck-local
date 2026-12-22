"""Portable, escaped reports; never embed the original video or path."""
from __future__ import annotations
import csv, html, json
from pathlib import Path
from dataclasses import asdict
from .analyze import Config, Finding


def tc(t: float) -> str:
    ms=max(0,round(t*1000))
    h,ms=divmod(ms,3600000); m,ms=divmod(ms,60000); s,ms=divmod(ms,1000)
    return f"{h:02}:{m:02}:{s:02}.{ms:03}"


def write_reports(out: Path, videos: list[dict], cfg: Config) -> None:
    out.mkdir(parents=True,exist_ok=True)
    payload={"schema_version":1,"config":asdict(cfg),"videos":videos,
             "disclaimer":"Candidates are not proof of continuity errors. Watch and listen to verify."}
    (out/"report.json").write_text(json.dumps(payload,ensure_ascii=False,indent=2),encoding="utf-8")
    with (out/"report.csv").open("w",encoding="utf-8-sig",newline="") as f:
        w=csv.writer(f); w.writerow(["file","kind","start_seconds","end_seconds","start_tc","end_tc","severity","evidence","review_status"])
        for v in videos:
            # Prefix a suspicious filename to prevent spreadsheet formula interpretation.
            name=v["file"]
            if name.startswith(("=","+","-","@","\t","\r","\n")): name="'"+name
            for issue in v.get("findings",[]):
                w.writerow([name,issue["kind"],f'{issue["start"]:.3f}',f'{issue["end"]:.3f}',tc(issue["start"]),tc(issue["end"]),issue["confidence"],issue["evidence"],"unreviewed"])
    e=html.escape
    sections=[]
    for v in videos:
        title=e(v["file"])
        if v.get("error"):
            sections.append(f"<section><h2>{title}</h2><p class='warning'>{e(v['error'])}</p></section>"); continue
        meta=v["metadata"]
        rows=[]
        for i in v["findings"]:
            if i["confidence"]=="info": continue
            images="".join(f'<img loading="lazy" src="{e(x,quote=True)}" alt="Candidate frame">' for x in i.get("images",[]))
            rows.append(f"<tr><td>{e(i['kind'])}</td><td>{tc(i['start'])} – {tc(i['end'])}</td><td>{e(i['evidence'])}</td><td>{images}</td></tr>")
        candidates=len(rows)
        audio_status="Audio checked" if v.get("audio_checked") else ("Audio not checked (disabled)" if meta.get("has_audio") else "No audio track")
        table=("<table><thead><tr><th>Candidate</th><th>Timecode</th><th>Evidence</th><th>Frames</th></tr></thead><tbody>"+"".join(rows)+"</tbody></table>") if rows else "<p>No candidates at these settings. This is not a pass.</p>"
        sections.append(f"<section><h2>{title}</h2><p>{meta['width']} × {meta['height']} | {candidates} candidates | {len(v['findings'])-candidates} informational cuts | {e(audio_status)}</p>{table}</section>")
    html_doc="""<!doctype html><html lang="en"><meta charset="utf-8"><title>CutCheck QC</title>
<style>body{font:16px system-ui;max-width:1100px;margin:36px auto;padding:0 18px;background:#f5f6f8;color:#202a39}header,section{background:white;border:1px solid #dbe1e8;border-radius:12px;padding:22px;margin:16px 0}table{border-collapse:collapse;width:100%}td,th{padding:10px;border-bottom:1px solid #dbe1e8;vertical-align:top;text-align:left}img{max-width:110px;max-height:160px;padding:2px}.warning{color:#9f3619}h1,h2{margin-top:0}small{color:#4c5c6b}</style>
<header><h1>CutCheck</h1><p>Offline editing QC • candidate review</p><small>These checks are triage, not proof of a defect. Watch and listen to each flagged region. JSON and CSV include informational cuts, too.</small></header>"""+ "".join(sections)+"</html>"
    (out/"report.html").write_text(html_doc,encoding="utf-8")
