"""Fast, deterministic FFmpeg montage for the completed Geta art and audio."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import shutil
import subprocess
import time

from .config import FPS


def _render(cmd):
    subprocess.run(["ffmpeg", "-y", "-nostdin", "-v", "error", *cmd], check=True)


def render(script, out_dir, out_video, log=print):
    t0 = time.monotonic()
    work = out_dir / "ffmpeg-shots"
    work.mkdir(parents=True, exist_ok=True)
    timeline = json.loads((out_dir / "timeline.json").read_text())
    items = [(s, sh, t, j == 0) for s, seg in zip(script["segments"], timeline["segments"])
             for j, (sh, t) in enumerate(zip(s["shots"], seg["shots"]))]
    if not items:
        raise ValueError("No shots on episode timeline")
    fonts = Path("/usr/share/fonts/truetype/dejavu")
    serif = fonts / "DejaVuSerif.ttf"
    sans = fonts / "DejaVuSans.ttf"
    if not serif.exists() or not sans.exists():
        serif = Path(subprocess.check_output(["fc-match", "-f", "%{file}", "serif"], text=True).strip())
        sans = Path(subprocess.check_output(["fc-match", "-f", "%{file}", "sans-serif"], text=True).strip())
    if not serif.is_file() or not sans.is_file():
        raise RuntimeError("Missing serif and sans fonts for the montage")

    def shot(i):
        seg, layer, t, first = items[i]
        start = round(t["start"] * FPS)
        end = round((items[i + 1][2]["start"] if i + 1 < len(items) else timeline["total"]) * FPS)
        n = max(1, end - start)
        p = f"on/{max(n-1, 1)}"
        mode = layer["camera"]
        scale, x, y = "1", "iw/2-iw/zoom/2", "ih/2-ih/zoom/2"
        if mode == "push_in":
            scale = f"1.015+0.125*{p}"
        elif mode == "pull_out":
            scale = f"1.14-0.125*{p}"
        elif mode in ("pan_left", "pan_right", "drift"):
            scale = "1.115"
            x += f"+iw*0.038*({'1-2*' if mode=='pan_left' else '2*'}{p}{'-1' if mode!='pan_left' else ''})"
        elif mode in ("tilt_up", "tilt_down"):
            scale = "1.115"
            y += f"+ih*0.038*({'1-2*' if mode=='tilt_up' else '2*'}{p}{'-1' if mode!='tilt_up' else ''})"
        vf = ["scale=2560:1440:force_original_aspect_ratio=increase:flags=lanczos", "crop=2560:1440",
              f"zoompan=z='{scale}':x='{x}':y='{y}':d={n}:s=1920x1080:fps={FPS}",
              "setsar=1", "format=yuv420p"]
        def txt(label, name, fs, x, y, color, window):
            file = work / f"{i:04d}-{name}.txt"
            file.write_text(label)
            font = serif if name != "brand" else sans
            return (f"drawtext=fontfile={font}:textfile={file}:expansion=none:"
                    f"fontsize={fs}:fontcolor={color}:x={x}:y={y}:enable='{window}'")
        label = layer.get("label", "")
        if label:
            stop = min(n/FPS-.08, 6.2)
            if stop > .50:
                window = f"between(t,0.45,{stop:.2f})"
                vf += [f"drawbox=x=74:y=902:w=810:h=82:color=0x171714@0.87:t=fill:enable='{window}'",
                       f"drawbox=x=74:y=902:w=7:h=82:color=0xA52D32:t=fill:enable='{window}'",
                       txt(label, "label", 42, "103", "920", "0xF4ECDD", window)]
        if first and seg.get("chapter"):
            window = f"between(t,0.1,{min(3.6,n/FPS-.05):.2f})"
            vf += [f"drawbox=x=0:y=0:w=iw:h=ih:color=0x0E100E@0.68:t=fill:enable='{window}'",
                   txt(seg["chapter"], "chapter", 82, "(w-tw)/2", "(h-th)/2", "0xF4ECDD", window),
                   f"drawbox=x=772:y=615:w=376:h=4:color=0xB39A70:t=fill:enable='{window}'"]
        filename = f"shot-{i:04d}.mp4"
        _render(["-filter_threads", "1", "-i", str(out_dir / layer["file"]), "-vf", ",".join(vf),
                 "-an", "-frames:v", str(n), "-threads", "2", "-c:v", "libx264",
                 "-pix_fmt", "yuv420p", "-preset", "veryfast", "-crf", "18", str(work / filename)])
        if i % 20 == 0:
            log(f"FFmpeg shot {i + 1}/{len(items)} ready")
        return filename

    with ThreadPoolExecutor(max_workers=2) as pool:
        paths = list(pool.map(shot, range(len(items))))
    manifest = work / "concat.txt"
    manifest.write_text("".join(f"file '{name}'\n" for name in paths))
    _render(["-f", "concat", "-safe", "1", "-i", str(manifest),
             "-i", str(out_dir / "audio" / "mix.m4a"),
             "-map", "0:v:0", "-map", "1:a:0", "-c", "copy", "-movflags", "+faststart", str(out_video)])
    shutil.rmtree(work)
    return time.monotonic() - t0
