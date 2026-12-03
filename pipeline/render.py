"""Renders the HyperFrames project to MP4 and the thumbnail to PNG."""
import shutil
import subprocess
import time
from pathlib import Path

from .compose import esc
from .config import FPS, RENDER_QUALITY, RENDER_WORKERS, TEMPLATES_DIR

HF_VERSION = "0.10.10"


def render_video(proj: Path, out: Path) -> float:
    t0 = time.time()
    cmd = ["npx", "--yes", f"hyperframes@{HF_VERSION}", "render", "-o", str(out.resolve()),
           "--fps", str(FPS), "--quality", RENDER_QUALITY, "--workers", str(RENDER_WORKERS),
           "--no-browser-gpu"]
    env = {"HYPERFRAMES_SKIP_SKILLS": "1", "HYPERFRAMES_TELEMETRY": "0", "DO_NOT_TRACK": "1"}
    import os
    subprocess.run(cmd, cwd=proj, check=True, env={**os.environ, **env})
    return time.time() - t0


def chrome_bin() -> str:
    for name in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser"):
        p = shutil.which(name)
        if p:
            return p
    raise RuntimeError("Chrome not found for thumbnail rendering")


def render_thumbnail(script: dict, out_dir: Path) -> Path:
    th = script.get("thumbnail", {})
    text = th.get("text") or script["title"]
    red = th.get("redact", "")
    kicker = th.get("kicker", "")
    words = esc(text)
    if red:
        words = words.replace(esc(red), f'<span class="bar">{esc(red)}</span>', 1)
    css = (TEMPLATES_DIR / "fonts.css").read_text() + (TEMPLATES_DIR / "thumbnail.css").read_text()
    page = out_dir / "thumbnail.html"
    shutil.copy(out_dir / "video" / "assets" / "paper.png", out_dir / "paper.png")
    shutil.copytree(TEMPLATES_DIR / "fonts", out_dir / "fonts", dirs_exist_ok=True)
    page.write_text(f"""<!doctype html><html><head><meta charset="utf-8"><style>{css}</style></head>
<body><div class="t">
<div class="txt"><div class="k">{esc(kicker)}</div><div class="w{' long' if len(text.split()) > 3 or len(text) > 18 else ''}">{words}</div></div>
<div class="fig"><svg viewBox="0 0 200 240"><circle cx="100" cy="78" r="50"/>
<path d="M14 240 C14 158 58 136 100 136 C142 136 186 158 186 240 Z"/></svg><div class="eyes"></div></div>
<div class="b">THE ERASED PAGE</div></div>
<script>document.fonts.ready.then(()=>document.body.dataset.ready=1)</script></body></html>""")
    png = out_dir / "thumbnail.png"
    subprocess.run([chrome_bin(), "--headless=new", "--no-sandbox", "--disable-gpu", "--hide-scrollbars",
                    "--window-size=1280,720", "--virtual-time-budget=4000", f"--screenshot={png}", page.resolve().as_uri()],
                   check=True, capture_output=True)
    return png
