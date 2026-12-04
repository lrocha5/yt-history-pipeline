"""Renders the HyperFrames project to MP4, and the thumbnail (painted close-up + bold type) to PNG."""
import os
import shutil
import subprocess
import time
from pathlib import Path

from .compose import esc
from .config import FPS, IMAGE_PROVIDER, RENDER_QUALITY, RENDER_WORKERS, TEMPLATES_DIR
from . import images

HF_VERSION = "0.10.10"

THUMB_VARIANTS = [
    "",
    " Alternative framing: low angle, the subject looks straight into the camera, fire glow behind.",
    " Alternative framing: profile view in shadow, a single beam of light across the damaged face.",
]


def render_video(proj: Path, out: Path) -> float:
    t0 = time.time()
    cmd = ["npx", "--yes", f"hyperframes@{HF_VERSION}", "render", "-o", str(out.resolve()),
           "--fps", str(FPS), "--quality", RENDER_QUALITY, "--workers", str(RENDER_WORKERS), "--no-browser-gpu"]
    env = {"HYPERFRAMES_SKIP_SKILLS": "1", "HYPERFRAMES_TELEMETRY": "0", "DO_NOT_TRACK": "1"}
    subprocess.run(cmd, cwd=proj, check=True, env={**os.environ, **env})
    return time.time() - t0


def chrome_bin() -> str:
    for name in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser"):
        p = shutil.which(name)
        if p:
            return p
    raise RuntimeError("Chrome not found for thumbnail rendering")


def render_thumbnails(script: dict, out_dir: Path, provider: str = IMAGE_PROVIDER) -> list[Path]:
    """Main thumbnail + 2 alternates for YouTube Studio's 'Test & compare'."""
    th = script.get("thumbnail", {})
    text = (th.get("text") or script["title"]).upper()
    acc = (th.get("accent") or "").upper()
    words = esc(text)
    if acc and esc(acc) in words:
        words = words.replace(esc(acc), f'<span class="acc">{esc(acc)}</span>', 1)
    long_cls = " long" if len(text) > 16 else ""
    css = (TEMPLATES_DIR / "fonts.css").read_text() + (TEMPLATES_DIR / "thumbnail.css").read_text()
    shutil.copytree(TEMPLATES_DIR / "fonts", out_dir / "fonts", dirs_exist_ok=True)
    base_prompt = th.get("image") or script["segments"][0]["shots"][0]["image"]
    outs = []
    for v, extra in enumerate(THUMB_VARIANTS):
        art = out_dir / f"thumb_art_{v}.jpg"
        images.generate(images.safe_prompt(images.expand(base_prompt + extra, script)), art, provider)
        page = out_dir / f"thumbnail_{v}.html"
        page.write_text(f"""<!doctype html><html><head><meta charset="utf-8"><style>{css}</style></head><body>
<div class="t"><div class="art" style="background-image:url({art.name})"></div><div class="shade"></div>
<div class="txt"><div class="w{long_cls}">{words}</div></div><div class="slash"></div><div class="b">THE ERASED PAGE</div></div>
</body></html>""")
        png = out_dir / ("thumbnail.png" if v == 0 else f"thumbnail_alt{v}.png")
        subprocess.run([chrome_bin(), "--headless=new", "--no-sandbox", "--disable-gpu", "--hide-scrollbars",
                        "--window-size=1280,720", "--virtual-time-budget=4000", f"--screenshot={png}", page.resolve().as_uri()],
                       check=True, capture_output=True)
        outs.append(png)
    return outs
