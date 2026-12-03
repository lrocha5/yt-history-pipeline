"""Builds a HyperFrames project (index.html + assets) from script.json and timeline.json.

Visual language: archive paper, ink type, redaction bars that slide away to reveal the key word.
Everything is generated (no third-party images), so there is nothing to license."""
import html
import json
import re
import shutil
import subprocess
from pathlib import Path

from .config import FPS, TEMPLATES_DIR

W, H = 1920, 1080

CSS = ((TEMPLATES_DIR / "fonts.css").read_text().replace("url(fonts/", "url(assets/fonts/")
       + (TEMPLATES_DIR / "episode.css").read_text())


def esc(s: str) -> str:
    return html.escape(s or "", quote=True)


def redact_inline(text: str, word: str) -> str:
    """Wrap the first occurrence of `word` in text with the redaction markup."""
    t = esc(text)
    if not word:
        return t
    pat = re.compile(re.escape(esc(word)), re.I)
    m = pat.search(t)
    if not m:
        return t
    return t[:m.start()] + f'<span class="rx"><span class="rx-w">{m.group(0)}</span><span class="rx-bar"></span></span>' + t[m.end():]


def reveal_block(word: str, cls: str = "reveal") -> str:
    if not word:
        return ""
    return f'<div class="{cls}"><span class="rx"><span class="rx-w">{esc(word)}</span><span class="rx-bar"></span></span></div>'


def scene_html(i: int, sc: dict, chapter: str) -> str:
    t = sc.get("type", "document")
    heading, body, rev = sc.get("heading", ""), sc.get("body", ""), sc.get("reveal", "")
    date, place = sc.get("date", ""), sc.get("place", "")
    kicker = " · ".join(x for x in (date, place) if x)

    if t == "title":
        inner = f"""
        <div class="kicker">{esc(kicker or "THE ERASED PAGE")}</div>
        <h1 class="h-title">{redact_inline(heading, rev) if rev and rev.lower() in heading.lower() else esc(heading)}</h1>
        {'' if (rev and rev.lower() in heading.lower()) else reveal_block(rev, "reveal big")}
        <div class="rule"></div>"""
    elif t == "chapter":
        inner = f"""
        <div class="chap-label">{esc(chapter or "Chapter")}</div>
        <h2 class="h-chapter">{esc(heading)}</h2>
        <div class="rule red"></div>
        <p class="sub">{esc(body)}</p>"""
    elif t == "date":
        inner = f"""
        <div class="year">{esc(date or heading)}</div>
        <div class="tl"><div class="tl-line"></div><div class="tl-tick"></div></div>
        <div class="place">{esc(place)}</div>
        <p class="sub">{redact_inline(body or heading, rev)}</p>"""
    elif t == "quote":
        inner = f"""
        <div class="qmark">“</div>
        <blockquote class="quote">{redact_inline(body, rev)}</blockquote>
        <div class="attr">{esc(sc.get('attribution', ''))}</div>"""
    elif t == "fact":
        inner = f"""
        <div class="kicker">{esc(kicker or heading)}</div>
        <div class="fact-big">{redact_inline(rev or heading, rev)}</div>
        <p class="sub">{esc(body)}</p>"""
    elif t == "map":
        inner = f"""
        <div class="map">
          <div class="map-grid"></div>
          <div class="pin"><div class="pin-dot"></div><div class="pin-ring"></div></div>
          <div class="map-label">{esc(place or heading)}</div>
          <div class="coords">{esc(date)}</div>
        </div>
        <p class="sub left">{redact_inline(body, rev)}</p>"""
    elif t == "figure":
        inner = f"""
        <div class="figure">
          <svg class="bust" viewBox="0 0 200 240"><circle cx="100" cy="78" r="46"/><path d="M20 240 C20 160 60 140 100 140 C140 140 180 160 180 240 Z"/></svg>
          <div class="fig-text">
            <div class="kicker">{esc(heading)}</div>
            {reveal_block(rev or heading, "reveal big")}
            <p class="sub left">{esc(body)}</p>
          </div>
        </div>"""
    elif t == "list":
        items = sc.get("items") or [body]
        lis = "".join(f'<li class="li"><span class="num">{n + 1:02d}</span>{esc(it)}</li>' for n, it in enumerate(items[:5]))
        inner = f"""
        <h2 class="h-list">{esc(heading)}</h2>
        <ol class="list">{lis}</ol>"""
    else:  # document
        inner = f"""
        <div class="doc">
          <div class="doc-head"><span>RECORD Nº {1000 + i * 7}</span><span>{esc(kicker)}</span></div>
          <div class="doc-title">{esc(heading)}</div>
          <p class="doc-body">{redact_inline(body, rev)}</p>
          <div class="stamp">ARCHIVED</div>
        </div>"""
    return f'<div class="stage t-{t}">{inner}</div>'


def scene_anim(i: int, sc: dict, start: float, dur: float) -> str:
    sid = f"#s{i}"
    t = sc.get("type", "document")
    a = [f'tl.fromTo(q("{sid} .stage"), {{scale:1.0}}, {{scale:1.04, duration:{dur:.3f}, ease:"none"}}, {start:.3f});',
         f'tl.fromTo(q("{sid}"), {{opacity:0}}, {{opacity:1, duration:0.5, ease:"power2.out"}}, {start:.3f});']
    s = start + 0.2
    sel_in = {
        "title": [".kicker", ".h-title", ".reveal", ".rule"],
        "chapter": [".chap-label", ".h-chapter", ".rule", ".sub"],
        "date": [".year", ".tl", ".place", ".sub"],
        "quote": [".qmark", ".quote", ".attr"],
        "fact": [".kicker", ".fact-big", ".sub"],
        "map": [".map-grid", ".pin", ".map-label", ".coords", ".sub"],
        "figure": [".bust", ".kicker", ".reveal", ".sub"],
        "list": [".h-list"],
        "document": [".doc", ".doc-title", ".doc-body", ".stamp"],
    }.get(t, [])
    for n, el in enumerate(sel_in):
        a.append(f'tl.fromTo(q("{sid} {el}"), {{opacity:0, y:24}}, {{opacity:1, y:0, duration:0.7, ease:"power3.out"}}, {s + n * 0.25:.3f});')
    if t == "list":
        n_items = len(sc.get("items") or [1])
        step = max(0.6, min(2.2, (dur - 2.0) / max(n_items, 1)))
        for k in range(n_items):
            a.append(f'tl.fromTo(q("{sid} .li:nth-child({k + 1})"), {{opacity:0, x:-30}}, {{opacity:1, x:0, duration:0.6, ease:"power3.out"}}, {s + 0.6 + k * step:.3f});')
    if t in ("date",):
        a.append(f'tl.fromTo(q("{sid} .tl-line"), {{scaleX:0}}, {{scaleX:1, duration:1.4, ease:"power2.inOut"}}, {s + 0.3:.3f});')
    if t in ("title", "chapter"):
        a.append(f'tl.fromTo(q("{sid} .rule"), {{scaleX:0}}, {{scaleX:1, duration:1.0, ease:"power2.inOut"}}, {s + 0.5:.3f});')
    if t == "map":
        a.append(f'tl.fromTo(q("{sid} .pin-ring"), {{scale:0.2, opacity:0.9}}, {{scale:2.4, opacity:0, duration:1.6, repeat:{max(1, int(dur // 1.6) - 1)}, ease:"power1.out"}}, {s + 0.8:.3f});')
    if t == "document":
        a.append(f'tl.fromTo(q("{sid} .stamp"), {{scale:2.2, rotation:-18}}, {{scale:1, rotation:-12, duration:0.35, ease:"back.out(2)"}}, {start + min(dur * 0.6, 4.0):.3f});')
    # signature move: redaction bar slides off the key word
    reveal_at = start + min(max(dur * 0.35, 1.4), 3.2)
    a.append(f'tl.to(q("{sid} .rx-bar"), {{scaleX:0, duration:0.55, ease:"power4.inOut"}}, {reveal_at:.3f});')
    return "\n      ".join(a)


def build(script: dict, timeline: dict, out_dir: Path) -> Path:
    proj = out_dir / "video"
    if proj.exists():
        shutil.rmtree(proj)
    (proj / "assets").mkdir(parents=True)
    shutil.copy(TEMPLATES_DIR / "gsap.min.js", proj / "assets" / "gsap.min.js")
    shutil.copytree(TEMPLATES_DIR / "fonts", proj / "assets" / "fonts")
    shutil.copy(out_dir / timeline["audio"], proj / "assets" / "narration.m4a")
    _paper(proj / "assets" / "paper.png")
    (proj / "hyperframes.json").write_text(json.dumps({"paths": {"assets": "assets"}}, indent=2))
    (proj / "meta.json").write_text(json.dumps({"id": script["id"], "name": script["title"]}))

    total = timeline["total"]
    segs = script["segments"]
    chapter = ""
    scenes, anims = [], []
    for item, seg in zip(timeline["segments"], segs):
        i = item["index"]
        start, dur = item["start"], item["duration"]
        if i == len(segs) - 1:
            dur = round(total - start, 3)
        chapter = seg.get("chapter") or chapter
        sc = seg["scene"]
        scenes.append(
            f'<section id="s{i}" class="clip scene" data-start="{start:.3f}" data-duration="{dur:.3f}" '
            f'data-track-index="1">{scene_html(i, sc, chapter)}</section>')
        anims.append(scene_anim(i, sc, start, dur))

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
    <div class="paper"></div>
    {''.join(scenes)}
    <div class="brand">THE ERASED PAGE</div>
    <div class="vignette"></div>
    <audio id="vo" class="clip" src="assets/narration.m4a" data-start="0" data-duration="{total:.3f}" data-track-index="0" data-volume="1"></audio>
  </div>
  <script>
    window.__timelines = window.__timelines || {{}};
    const q = (s) => Array.from(document.querySelectorAll(s));
    const tl = gsap.timeline({{ paused: true }});
    tl.fromTo(q(".paper"), {{scale:1.0}}, {{scale:1.06, duration:{total:.3f}, ease:"none"}}, 0);
      {chr(10).join(anims)}
    window.__timelines["main"] = tl;
    tl.seek(0);
  </script>
</body>
</html>"""
    (proj / "index.html").write_text(doc)
    return proj


def _paper(path: Path) -> None:
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i",
                    f"color=c=0xEDE4D3:s={W + 120}x{H + 80},noise=alls=10:allf=u,gblur=sigma=0.6",
                    "-frames:v", "1", str(path)], check=True)
