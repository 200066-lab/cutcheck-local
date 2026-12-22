# CutCheck Local

**Offline video quality-control triage for short-form editors and independent post-production teams.**

AI-generated footage and conventional edits can contain brief flashes, black gaps, long static frames, and unexpected silence. Reviewing every frame manually is expensive. CutCheck indexes candidate issues, creates nearby frame evidence and exact timecodes, and leaves creative decisions to an editor. No cloud, API keys, media uploads, or paid services.

> This is an early release. A flagged candidate is not a confirmed continuity defect, and an unflagged video is not a pass. Identity swaps, lip-sync, prop continuity, and story logic require human review.

## Quick start

Python 3.10+ on Windows, macOS or Linux. PyAV wheels include media decoding support on common platforms. From a clone:

```sh
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
python -m pip install -e .
cutcheck path/to/episode.mp4 --output qc-episode
```

Open `qc-episode/report.html` locally. The report folder contains HTML, CSV, JSON and optional thumbnail images. It does not include the original video or absolute input paths. Keep the report private if frames contain sensitive footage.

Review a folder non-recursively by passing its path. Results are separated per filename. Use a new output directory every run to avoid overwriting previous evidence.

```sh
cutcheck ./exports --output qc-batch --sample-fps 12 --freeze-seconds 1.0
cutcheck episode.mp4 --output qc-fast --no-thumbnails --no-audio
cutcheck episode.mp4 --output qc-ci --fail-on-candidate
```

| Check | How it works | Common false positives |
|---|---|---|
| Flash | One or more closely spaced sampled frames have a sharp brightness excursion and the neighboring frames return to a similar appearance | Intentional effects, lightning, very short edits |
| Black | Sustained near-black mean brightness | Fades, title cards, night scenes |
| Freeze | Several samples are near-identical | Static camera, held animation |
| Silence | Mono RMS below a configurable threshold for a sustained interval | Natural pauses, deliberate mute |
| Hard cut | Large pixel change between sampled frames | Most ordinary cuts; informational only |

Default sampling is 8 fps; short one-frame anomalies can be missed. Increase `--sample-fps` for closer review. Decoding still visits frames sequentially, so cost depends on input size and codecs. Audio detection uses a mono mix, so stereo cancellation may create false silence. Multi-track audio: only the first audio stream is analyzed. Intervals refer to the first video stream's time origin. Timecode is wall-clock style hours:minutes:seconds.milliseconds, not SMPTE drop-frame timecode.

Exit status: 0 completed, 1 media error, 2 candidates with `--fail-on-candidate` (CLI usage errors also use argparse's standard 2).

## Desktop GUI / 桌面审片

On Windows, download the source ZIP or clone, install Python 3.10+, then double-click `setup-windows.cmd` (creates a local virtual environment and downloads dependencies) once. Double-click `launch-windows.cmd` on later runs. No administrator permissions are required for this setup. If Python is not detected, install a real Python 3.10+ interpreter from python.org or set `CUTCHECK_PYTHON` to an existing full python.exe path; Microsoft Store aliases alone are not interpreters. To verify the installed launcher, run `launch-windows.cmd --version`. After installing the package, launch `cutcheck-gui` (or `python -m cutcheck.gui`). Pick one or more videos or folders, choose the report parent folder, and press Scan. CutCheck makes a new timestamped output directory. Select Open report after scanning. The bilingual desktop GUI uses Python's standard Tkinter library; if it is missing, install the Tcl/Tk support for your Python distribution or use the CLI.

安装完成后运行 `cutcheck-gui`，选择多部视频或目录、保存位置，点击开始审片。完成后打开报告。所有处理仍在本机完成，扫描可取消。

## CI platform verification

The default GitHub Actions workflow runs Python 3.10 and 3.12 on Ubuntu, Windows and Intel macOS (`macos-15-intel`). Apple Silicon (`macos-15`) remains selectable under Actions → Tests → Run workflow. Hosted ARM64 runner allocation was exhausted in the previous run before any test started; a cancelled job is not a pass. Check the actual workflow results for the tested architecture.

## Reproducible demo

Generate a synthetic clip with a black interval, a brief flash, a freeze, and an audio gap. No third-party footage is needed.

```sh
python examples/generate_demo.py demo.mp4
cutcheck demo.mp4 --sample-fps 16 --output qc-demo
```

Expected candidate regions: black near 2–3 s, flash near 4.25 s (detection still depends on sampling and threshold), freeze near 6–8 s, silence near 9–10 s. Results vary slightly with encode timing.

## Build a Windows portable version

From a clean environment with the project installed, install PyInstaller and run:

```sh
python -m pip install pyinstaller
python tools/build_portable.py --output portable-build
```

The resulting `portable-build/dist/CutCheck/` folder is the distribution; keep its contents together. Run CutCheck.exe with no arguments to open the GUI, or pass CLI arguments. This locally built distribution is not code-signed; review the source before building. The repository source ZIP is not a portable executable.

## Development

```sh
python -m pip install -e .
python -m unittest discover -s tests -v
```

On a desktop with Tk available, run `python tools/gui_smoke.py` after installation for actual GUI selection, cancellation, restart and report verification. Tests create synthetic media during execution; no copyrighted footage is in the repository. See [CONTRIBUTING.md](CONTRIBUTING.md), issues and the [roadmap](ROADMAP.md).

## 中文简介

CutCheck 是一款本地审片工具，适合 AI 漫剧和短视频后期。它自动标记疑似亮闪、黑场、卡帧、静音，以及普通切点，生成带时间码和前后帧的报告。只分析本机视频，不上传素材。它只负责初筛，人物一致性、口型、道具和剧情穿帮仍需人工复核。

执行 `cutcheck 视频文件.mp4 --output 审片报告` 后，打开 `审片报告/report.html`。参数详见上方英文说明。欢迎提交可复现的问题和改进建议，不要上传未经授权的真实客户素材。

License: MIT.
