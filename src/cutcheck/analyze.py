"""Pure analysis functions and streaming media decoders.

Thresholds locate candidates, never certify that a shot or edit is wrong.
All times are seconds relative to each stream's start.
"""
from __future__ import annotations

from dataclasses import dataclass, asdict
from collections import deque
from pathlib import Path
from typing import Iterable
import math

import av
import numpy as np
from PIL import Image


@dataclass(frozen=True)
class Config:
    sample_fps: float = 8.0
    black_level: float = 0.045
    black_seconds: float = 0.5
    freeze_delta: float = 0.005
    freeze_seconds: float = 1.25
    flash_delta: float = 0.25
    cut_delta: float = 0.28
    silence_db: float = -48.0
    silence_seconds: float = 0.75

    def validate(self) -> None:
        if not 0.2 <= self.sample_fps <= 60:
            raise ValueError("sample-fps must be between 0.2 and 60")
        for name in ("black_level", "freeze_delta", "flash_delta", "cut_delta"):
            value = getattr(self, name)
            if not math.isfinite(value) or not 0 <= value <= 1:
                raise ValueError(f"{name} must be within 0..1")
        for name in ("black_seconds", "freeze_seconds", "silence_seconds"):
            if not math.isfinite(getattr(self, name)) or getattr(self, name) <= 0:
                raise ValueError(f"{name} must be positive")
        if not math.isfinite(self.silence_db) or self.silence_db > 0:
            raise ValueError("silence_db must be finite and <= 0")


@dataclass(frozen=True)
class Finding:
    kind: str
    start: float
    end: float
    confidence: str
    evidence: str

    def as_dict(self) -> dict:
        return asdict(self)


@dataclass
class Sample:
    time: float
    rgb: np.ndarray

    @property
    def luma(self) -> float:
        return float((self.rgb @ np.array([0.2126, 0.7152, 0.0722])).mean())


def _delta(a: Sample, b: Sample) -> float:
    return float(np.abs(a.rgb - b.rgb).mean())


def spans(times: list[tuple[float, float]], min_seconds: float,
          max_gap: float = 0.02) -> list[tuple[float, float]]:
    """Merge contiguous intervals; don't bridge discontinuities."""
    result: list[list[float]] = []
    for start, end in times:
        if end <= start:
            continue
        if result and start <= result[-1][1] + max_gap:
            result[-1][1] = max(result[-1][1], end)
        else:
            result.append([start, end])
    return [(a, b) for a, b in result if b - a + 1e-9 >= min_seconds]


def analyze_samples(samples: Iterable[Sample], config: Config,
                    duration: float | None = None) -> list[Finding]:
    config.validate()
    findings: list[Finding] = []
    black: list[tuple[float, float]] = []
    frozen: list[tuple[float, float]] = []
    previous: Sample | None = None
    recent: deque[Sample] = deque(maxlen=max(3, math.ceil(config.sample_fps * .35)+2))
    step = 1 / config.sample_fps
    for current in samples:
        # Do not treat jumps in timestamps as continuous evidence.
        if previous is not None:
            dt = current.time - previous.time
            if dt <= 0 or dt > step * 2.5:
                previous = None; recent.clear()
        if previous is not None:
            if previous.luma <= config.black_level:
                black.append((previous.time, current.time))
            diff = _delta(previous, current)
            if diff <= config.freeze_delta and float(np.mean(np.max(np.abs(previous.rgb-current.rgb),axis=2) > .02)) <= .005 and previous.luma > config.black_level and current.luma > config.black_level:
                frozen.append((previous.time, current.time))
            if diff >= config.cut_delta:
                findings.append(Finding("hard_cut", current.time, current.time, "info",
                                        f"Mean RGB change {diff:.3f}; ordinary cuts are expected."))
        # A flash can span multiple sampled frames. Search the short recent
        # window for similarly exposed surrounding frames and a consistent peak.
        hist=list(recent)
        for count in range(1,len(hist)):
            before=hist[-count-1]; middle=hist[-count:]
            if current.time-middle[0].time > .35+step: break
            if abs(before.luma-current.luma) >= config.flash_delta/2 or _delta(before,current) >= config.cut_delta:
                continue
            baseline=(before.luma+current.luma)/2
            excursions=[p.luma-baseline for p in middle]
            if min(excursions)>=config.flash_delta or max(excursions)<=-config.flash_delta:
                peak=max(excursions,key=abs)
                findings.append(Finding("flash",middle[0].time,current.time,"candidate",
                                        f"Short luminance excursion {peak:+.3f} with similar surrounding frames."))
                break
        recent.append(current)
        previous=current
    if previous and previous.luma <= config.black_level and duration is not None and 0 < duration-previous.time <= step*2.5:
        black.append((previous.time, duration))
    for a,b in spans(black,config.black_seconds):
        findings.append(Finding("black",a,b,"candidate","Sustained low mean luminance; may be intentional."))
    for a,b in spans(frozen,config.freeze_seconds,max_gap=min(.2,2*step+1e-6)):
        findings.append(Finding("freeze",a,b,"candidate","Near-duplicate sampled frames (brief codec changes tolerated); may be a static shot."))
    return sorted(findings,key=lambda f:(f.start,f.kind))


def analyze_audio_blocks(blocks: Iterable[tuple[float,float,float]], config: Config) -> list[Finding]:
    """Blocks: (start, end, RMS dBFS). Silence can be intentional."""
    quiet = [(a,b) for a,b,db in blocks if db <= config.silence_db]
    return [Finding("silence",a,b,"candidate",f"Audio RMS <= {config.silence_db:g} dBFS; check intended mix.")
            for a,b in spans(quiet, config.silence_seconds, max_gap=0.025)]


def probe(path: Path) -> dict:
    with av.open(str(path)) as container:
        if not container.streams.video:
            raise ValueError("No video stream")
        v=container.streams.video[0]
        rate=float(v.average_rate) if v.average_rate else None
        dur=float(v.duration*v.time_base) if v.duration is not None else (
            container.duration/av.time_base if container.duration is not None else None)
        return {"width":v.codec_context.width,"height":v.codec_context.height,"fps":rate,"duration":dur,
                "video_codec":v.codec_context.name,"has_audio":bool(container.streams.audio)}


def video_samples(path: Path, fps: float) -> Iterable[Sample]:
    # Decode sequentially, hold only the previous frames in memory.
    with av.open(str(path)) as container:
        v=container.streams.video[0]
        origin=float(v.start_time*v.time_base) if v.start_time is not None else None
        next_time=0.0
        for f in container.decode(v):
            if f.pts is None:
                continue
            actual=float(f.pts*v.time_base)
            if origin is None:
                origin=actual
            t=max(0.0,actual-origin)
            if t+1e-6 < next_time:
                continue
            # Uniform sampling without inventing samples after a gap.
            next_time=(math.floor(t*fps+1e-6)+1)/fps
            thumb=f.reformat(width=96,height=96,format="rgb24")
            yield Sample(t,thumb.to_ndarray().astype(np.float32)/255.0)


def audio_blocks(path: Path, reference_start: float = 0.0) -> Iterable[tuple[float,float,float]]:
    # Resample to mono float at 8 kHz then analyze 100 ms windows.
    with av.open(str(path)) as c:
        if not c.streams.audio:
            return
        a=c.streams.audio[0]
        video=c.streams.video[0]
        origin=float(video.start_time*video.time_base) if video.start_time is not None else reference_start
        resampler=av.AudioResampler(format="fltp",layout="mono",rate=8000)
        buf=np.empty(0,dtype=np.float32)
        start=None
        for frame in c.decode(a):
            for out in resampler.resample(frame):
                arr=out.to_ndarray().reshape(-1).astype(np.float32)
                t=float(out.pts*out.time_base)-origin if out.pts is not None else (start+len(buf)/8000 if start is not None else 0)
                if start is None or abs(t-(start+len(buf)/8000)) > .05:
                    buf=np.empty(0,dtype=np.float32)
                    start=t
                buf=np.concatenate((buf,arr))
                while len(buf)>=800:
                    block=buf[:800]; buf=buf[800:]
                    db=20*math.log10(max(1e-12,float(np.sqrt(np.mean(block*block)))))
                    if start+.1 > 0: yield max(0,start),max(0,start+.1),db
                    start+=.1
        if start is not None and len(buf):
            db=20*math.log10(max(1e-12,float(np.sqrt(np.mean(buf*buf)))))
            if start+len(buf)/8000 > 0:
                yield max(0,start),max(0,start+len(buf)/8000),db


def thumbnail(path: Path, second: float, out: Path) -> None:
    """Decode at first frame at/after candidate timestamp."""
    with av.open(str(path)) as c:
        v=c.streams.video[0]
        origin=float(v.start_time*v.time_base) if v.start_time is not None else 0
        absolute=origin+max(0,second)
        c.seek(max(0,int(absolute/float(v.time_base))),stream=v,backward=True)
        for f in c.decode(v):
            if f.pts is None or float(f.pts*v.time_base)+1e-6 < absolute:
                continue
            im=f.to_image()
            im.thumbnail((320,320),Image.Resampling.LANCZOS)
            im.save(out,"JPEG",quality=82)
            return
        raise ValueError("Unable to decode thumbnail at requested time")


def inspect(path: Path, config: Config, include_audio: bool=True) -> tuple[dict,list[Finding]]:
    metadata=probe(path)
    findings=analyze_samples(video_samples(path, config.sample_fps),config,metadata["duration"])
    if include_audio and metadata["has_audio"]:
        findings.extend(analyze_audio_blocks(audio_blocks(path),config))
    return metadata,sorted(findings,key=lambda f:(f.start,f.kind))
