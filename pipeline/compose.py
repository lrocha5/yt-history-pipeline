"""Builds the HyperFrames project: a cinematic sequence of painted shots that tell the story visually.

Per shot: full-bleed illustration, a camera move (push in, pull out, pan, tilt, drift), crossfade from the
previous shot, optional atmosphere (dust, embers, fog, rain, candle, snow) and a rare lower-third label.
Per chapter: a title card with the brand's redaction reveal. Global: film grain, vignette, thin letterbox."""
import html
import json
import random
import shutil
import subprocess
from pathlib import Path

from .config import FPS, TEMPLATES_DIR

W, H = 1920, 1080
XF = 0.45  # crossfade seconds
ROMAN = ["I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI", "XII", "XIII", "XIV", "XV", "XVI"]

CSS = ((TEMPLATES_DIR / "fonts.css").read_text().replace("url(fonts/", "url(assets/fonts/")
       + (TEMPLATES_DIR / "episode.css").read_text())

CAMERA = {
    "still": ((1.0, 0, 0, 0), (1.0, 0, 0, 0)),  # (from, to) as (scale, x%, y%, rotate)
    "push_in": ((1.04, 0, 0, 0), (1.22, None, None, 0)),
    "pull_out": ((1.24, None, None, 0), (1.05, 0, 0, 0)),
    "pan_left": ((1.18, 5, 0, 0), (1.18, -5, 0, 0)),
    "pan_right": ((1.18, -5, 0, 0), (1.18, 5, 0, 0)),
    "tilt_up": ((1.18, 0, 5, 0), (1.18, 0, -5, 0)),
    "tilt_down": ((1.18, 0, -5, 0), (1.18, 0, 5, 0)),
    "drift": ((1.10, 2, -1, -0.4), (1.16, -2, 1, 0.4)),
}


def esc(s: str) -> str:
    return html.escape(s or "", quote=True)


def _cam(camera: str, rnd: random.Random):
    (s0, x0, y0, r0), (s1, x1, y1, r1) = CAMERA.get(camera, CAMERA["drift"])
    fx, fy = 0, 0  # focal point for push/pull
    x0 = fx if x0 is None else x0
    y0 = fy if y0 is None else y0
    x1 = fx if x1 is None else x1
    y1 = fy if y1 is None else y1
    return (s0, x0, y0, r0), (s1, x1, y1, r1)


def _particles(kind: str, sid: str, start: float, dur: float, rnd: random.Random) -> tuple[str, list[str]]:
    els, js = [], []
    if kind in ("dust", "embers", "snow"):
        n = {"dust": 26, "embers": 34, "snow": 46}[kind]
        for i in range(n):
            x, y = rnd.uniform(0, 100), rnd.uniform(0, 100)
            size = rnd.uniform(2, 6) if kind != "snow" else rnd.uniform(3, 8)
            els.append(f'<i class="p p-{kind}" style="left:{x:.1f}%;top:{y:.1f}%;width:{size:.1f}px;height:{size:.1f}px"></i>')
            sel = f"{sid} .p:nth-of-type({i + 1})"
            if kind == "embers":
                dy, dx = -rnd.uniform(220, 520), rnd.uniform(-90, 90)
            elif kind == "snow":
                dy, dx = rnd.uniform(260, 520), rnd.uniform(-60, 60)
            else:
                dy, dx = rnd.uniform(-60, 60), rnd.uniform(-120, 120)
            js.append(f'tl.fromTo(q("{sel}"),{{x:0,y:0,opacity:0}},{{x:{dx:.0f},y:{dy:.0f},opacity:{rnd.uniform(.4, .95):.2f},'
                      f'duration:{dur:.2f},ease:"none"}},{start:.2f});')
            js.append(f'tl.to(q("{sel}"),{{opacity:0,duration:{min(1.5, dur / 3):.2f}}},{start + dur * .7:.2f});')
    elif kind == "fog":
        for i in range(3):
            els.append(f'<i class="fog" style="top:{rnd.uniform(10, 60):.0f}%;left:{rnd.uniform(-30, 20):.0f}%"></i>')
            js.append(f'tl.fromTo(q("{sid} .fog:nth-of-type({i + 1})"),{{x:0}},{{x:{rnd.uniform(180, 420):.0f},duration:{dur:.2f},ease:"none"}},{start:.2f});')
    elif kind == "rain":
        els.append('<i class="rain"></i>')
        js.append(f'tl.fromTo(q("{sid} .rain"),{{backgroundPositionY:"0px"}},{{backgroundPositionY:"{int(dur * 1400)}px",'
                  f'duration:{dur:.2f},ease:"none"}},{start:.2f});')
    elif kind == "candle":
        els.append('<i class="candle"></i>')
        t = start
        while t < start + dur:
            js.append(f'tl.to(q("{sid} .candle"),{{opacity:{rnd.uniform(.35, .75):.2f},duration:.18,ease:"none"}},{t:.2f});')
            t += rnd.uniform(.18, .5)
    return "".join(els), js


def build(script: dict, timeline: dict, out_dir: Path, audio_file: Path) -> Path:
    proj = out_dir / "video"
    if proj.exists():
        shutil.rmtree(proj)
    (proj / "assets" / "images").mkdir(parents=True)
    shutil.copy(TEMPLATES_DIR / "gsap.min.js", proj / "assets" / "gsap.min.js")
    shutil.copytree(TEMPLATES_DIR / "fonts", proj / "assets" / "fonts")
    shutil.copy(audio_file, proj / "assets" / "mix.m4a")
    _grain(proj / "assets" / "grain.png")
    (proj / "hyperframes.json").write_text(json.dumps({"paths": {"assets": "assets"}}, indent=2))
    (proj / "meta.json").write_text(json.dumps({"id": script["id"], "name": script["title"]}))

    total = timeline["total"]
    rnd = random.Random(script["id"])
    clips, js = [], []
    shot_no = 0
    chapter_no = 0
    all_shots = [(seg, sh, t) for seg, item in zip(script["segments"], timeline["segments"])
                 for sh, t in zip(seg["shots"], item["shots"])]
    for idx, (seg, sh, t) in enumerate(all_shots):
        fade = XF if idx and sh.get("transition") == "dissolve" else 0.0
        next_fade = XF if idx + 1 < len(all_shots) and all_shots[idx + 1][1].get("transition") == "dissolve" else 0.0
        start = max(0.0, t["start"] - fade / 2)
        end = total if idx == len(all_shots) - 1 else t["start"] + t["duration"] + next_fade / 2
        dur = end - start
        sid = f"#k{shot_no}"
        src = Path(out_dir / sh["file"])
        dst = proj / "assets" / "images" / src.name
        if src.exists() and not dst.exists():
            shutil.copy(src, dst)
        fx_html, fx_js = _particles(sh.get("fx", "none"), sid, start, dur, rnd)
        label = sh.get("label", "")
        label_html = (f'<div class="lt"><span class="lt-rule"></span><span class="rx"><span class="rx-w">{esc(label)}</span>'
                      f'<span class="rx-bar"></span></span></div>') if label else ""
        clips.append(
            f'<section id="k{shot_no}" class="clip shot" data-start="{start:.3f}" data-duration="{dur:.3f}" '
            f'data-track-index="{1 + shot_no % 2}" style="z-index:{1 + shot_no % 2}"><div class="cam"><img src="assets/images/{src.name}" alt=""></div>'
            f'<div class="fx fx-{sh.get("fx", "none")}">{fx_html}</div>{label_html}</section>')
        (s0, x0, y0, r0), (s1, x1, y1, r1) = _cam(sh["camera"], rnd)
        js.append(f'tl.fromTo(q("{sid} .cam"),{{scale:{s0},xPercent:{x0:.2f},yPercent:{y0:.2f},rotation:{r0}}},'
                  f'{{scale:{s1},xPercent:{x1:.2f},yPercent:{y1:.2f},rotation:{r1},duration:{dur:.3f},ease:"sine.inOut"}},{start:.3f});')
        if fade:
            # Fade the incoming clip above the outgoing clip regardless of track parity.
            js.append(f'tl.set(q("{sid}"),{{zIndex:3}},{start:.3f});')
            js.append(f'tl.fromTo(q("{sid}"),{{opacity:0}},{{opacity:1,duration:{fade},ease:"power1.inOut"}},{start:.3f});')
            js.append(f'tl.set(q("{sid}"),{{zIndex:1 + {shot_no} % 2}},{start + fade:.3f});')
        js += fx_js
        if label:
            a = start + XF + 0.3
            js.append(f'tl.fromTo(q("{sid} .lt"),{{opacity:0,x:-30}},{{opacity:1,x:0,duration:.7,ease:"power3.out"}},{a:.3f});')
            js.append(f'tl.to(q("{sid} .rx-bar"),{{scaleX:0,duration:.5,ease:"power4.inOut"}},{a + .9:.3f});')
            js.append(f'tl.to(q("{sid} .lt"),{{opacity:0,duration:.6}},{min(end - .8, a + 6):.3f});')
        shot_no += 1

    # chapter cards
    for seg, item in zip(script["segments"], timeline["segments"]):
        if not seg.get("chapter") or item["index"] == 0:
            continue
        cid = f"c{chapter_no}"
        s, d = item["start"], 4.2
        clips.append(
            f'<section id="{cid}" class="clip chapter" data-start="{s:.3f}" data-duration="{d}" data-track-index="5">'
            f'<div class="ch-k">CHAPTER {ROMAN[chapter_no % len(ROMAN)]}</div>'
            f'<div class="ch-t"><span class="rx"><span class="rx-w">{esc(seg["chapter"])}</span><span class="rx-bar"></span></span></div>'
            f'<div class="ch-rule"></div></section>')
        js += [f'tl.fromTo(q("#{cid}"),{{opacity:0}},{{opacity:1,duration:.6}},{s:.3f});',
               f'tl.fromTo(q("#{cid} .ch-k"),{{opacity:0,y:16}},{{opacity:1,y:0,duration:.8,ease:"power3.out"}},{s + .3:.3f});',
               f'tl.fromTo(q("#{cid} .ch-rule"),{{scaleX:0}},{{scaleX:1,duration:1,ease:"power2.inOut"}},{s + .5:.3f});',
               f'tl.to(q("#{cid} .rx-bar"),{{scaleX:0,duration:.6,ease:"power4.inOut"}},{s + 1.1:.3f});',
               f'tl.to(q("#{cid}"),{{opacity:0,duration:.7}},{s + d - .7:.3f});']
        chapter_no += 1

    grain_steps = int(total * 12)
    doc = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width={W}, height={H}" />
<script src="assets/gsap.min.js"></script>
<style>{CSS}</style>
</head>
<body>
  <div id="root" data-composition-id="main" data-start="0" data-duration="{total:.3f}" data-width="{W}" data-height="{H}" data-fps="{FPS}">
    {''.join(clips)}
    <div class="grain"></div>
    <div class="vignette"></div>
    <div class="bars"><i></i><i></i></div>
    <div class="brand">THE ERASED PAGE</div>
    <audio id="vo" class="clip" src="assets/mix.m4a" data-start="0" data-duration="{total:.3f}" data-track-index="0" data-volume="1"></audio>
  </div>
  <script>
    window.__timelines = window.__timelines || {{}};
    const q = (s) => Array.from(document.querySelectorAll(s));
    const tl = gsap.timeline({{ paused: true }});
    tl.fromTo(q(".grain"),{{backgroundPosition:"0px 0px"}},{{backgroundPosition:"{grain_steps * 37 % 997}px {grain_steps * 53 % 991}px",duration:{total:.3f},ease:"steps({grain_steps})"}},0);
    {chr(10).join(js)}
    window.__timelines["main"] = tl;
    tl.seek(0);
  </script>
</body>
</html>"""
    (proj / "index.html").write_text(doc)
    return proj


def _grain(path: Path) -> None:
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i",
                    "color=c=gray:s=512x512,noise=alls=60:allf=u,format=gray", "-frames:v", "1", str(path)], check=True)
