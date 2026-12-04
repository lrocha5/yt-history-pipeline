"""Illustrations for every shot, plus the thumbnail art.

Providers:
- gateway:    Vercel AI Gateway, OpenAI-compatible /v1/images/generations (FLUX 3.1 by default)
- cloudflare: Workers AI flux-1-schnell (free daily allocation), needs CLOUDFLARE_ACCOUNT_ID + CLOUDFLARE_API_TOKEN
- placeholder: generated gradients, for offline render tests

Every image is cached by prompt hash, so re-runs never pay twice."""
import base64
import hashlib
import json
import os
import re
import subprocess
import time
import threading
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from .config import (ART_STYLE, CACHE_DIR, GATEWAY_URL, IMAGE_MODEL, IMAGE_PROVIDER, IMAGE_QUALITY,
                     IMAGE_SIZE, IMAGE_WORKERS)

W, H = 1920, 1080


RECRAFT_PROMPT_MAX = 1000
STYLE_SEPARATOR = "\n\nStyle: "


def _fit(text: str, limit: int) -> str:
    if limit <= 0:
        return ""
    if len(text) <= limit:
        return text
    cut = text[:limit]
    if not text[limit].isspace() and not cut[-1].isspace() and " " in cut:
        cut = cut.rsplit(" ", 1)[0]
    return cut.rstrip(" ,;:")


def fit_gateway_prompt(prompt: str) -> str:
    if IMAGE_MODEL != "recraft/recraft-v3" or len(prompt) <= RECRAFT_PROMPT_MAX:
        return prompt
    scene, marker, style = prompt.rpartition(STYLE_SEPARATOR)
    if not marker:
        return _fit(prompt, RECRAFT_PROMPT_MAX)
    style = _fit(style, 650)
    return _fit(scene, RECRAFT_PROMPT_MAX - len(marker) - len(style)) + marker + style


def expand(prompt: str, script: dict) -> str:
    """Apply continuity without letting long character notes displace the shot."""
    out = prompt
    references = []
    for group in ("characters", "settings"):
        for c in sorted(script.get(group, []), key=lambda c: -len(c.get("name", ""))):
            name = c.get("name", "")
            look = c.get("look", "")
            if name and name in out and look:
                out = out.replace(name, f"{name} ({look})", 1)
            if name and name in prompt and look:
                references.append((name, look))
    full = out + STYLE_SEPARATOR + ART_STYLE
    if IMAGE_MODEL != "recraft/recraft-v3" or len(full) <= RECRAFT_PROMPT_MAX:
        return full
    style = _fit(ART_STYLE, 650)
    suffix = STYLE_SEPARATOR + style
    budget = RECRAFT_PROMPT_MAX - len(suffix)
    scene = _fit(prompt, budget)
    if len(scene) < len(prompt):
        return scene + suffix
    remaining = budget - len(scene)
    if references and remaining > 40:
        per_note = (remaining - len(" Continuity: ") - len("; ") * (len(references) - 1)) // len(references)
        notes = [_fit(f"{name}: {look}", per_note) for name, look in references if per_note > len(name) + 10]
        if notes:
            scene += " Continuity: " + "; ".join(notes)
    return scene + suffix


# Serialize Gateway request starts, including rejected request shapes and retries.
_GATEWAY_LOCK = threading.Lock()
_NEXT_GATEWAY_REQUEST = 0.0

def _pace_gateway():
    global _NEXT_GATEWAY_REQUEST
    if not IMAGE_MODEL.startswith("recraft/"):
        return
    with _GATEWAY_LOCK:
        time.sleep(max(0.0, _NEXT_GATEWAY_REQUEST - time.monotonic()))
        _NEXT_GATEWAY_REQUEST = time.monotonic() + 16.0

def _post(url: str, body: dict, headers: dict, timeout: int = 180) -> bytes:
    if url.startswith(GATEWAY_URL):
        _pace_gateway()
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers={"Content-Type": "application/json", **headers})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


_WORKING_VARIANT: list = []  # remembers which request shape the gateway accepted


def _variants(prompt: str, size: str) -> list[dict]:
    base = {"model": IMAGE_MODEL, "prompt": prompt, "n": 1, "response_format": "b64_json"}
    bfl = {"providerOptions": {"blackForestLabs": {"outputFormat": "jpeg"}}}
    w, h = (int(x) for x in size.split("x"))
    if IMAGE_MODEL == "recraft/recraft-v3":
        # This exact shape succeeded in run 47260170481. Avoid the unsupported 1536x864 size.
        return [{**base, "providerOptions": {"blackForestLabs": {"outputFormat": "jpeg", "width": w, "height": h}}}]
    return [
        {**base, "size": size, **({"quality": IMAGE_QUALITY} if IMAGE_QUALITY in {"auto", "high", "medium", "low", "hd", "standard"} else {})},
        {**base, "size": size},
        {**base, "providerOptions": {"blackForestLabs": {"outputFormat": "jpeg", "width": w, "height": h}}},
        {**base, "aspect_ratio": "16:9", **bfl},
        {**base, **bfl},
        base,
    ]


def _gateway(prompt: str, size: str) -> bytes:
    url = f"{GATEWAY_URL}/v1/images/generations"
    auth = {"Authorization": f"Bearer {os.environ['AI_GATEWAY_API_KEY']}"}
    variants = _variants(prompt, size)
    order = _WORKING_VARIANT[:1] + [i for i in range(len(variants)) if i not in _WORKING_VARIANT[:1]]
    last = None
    for i in order:
        try:
            data = json.loads(_post(url, variants[i], auth))
            if not _WORKING_VARIANT:
                _WORKING_VARIANT.append(i)
                print(f"image request shape #{i} accepted: {sorted(k for k in variants[i] if k != 'prompt')}")
            break
        except urllib.error.HTTPError as e:
            detail = e.read().decode("utf-8", "replace")[:400]
            last = RuntimeError(f"HTTP {e.code}: {detail}")
            if e.code == 429:
                retry = e.headers.get("Retry-After", "") if e.headers else ""
                match = re.search(r"Retry after (\d+)s", detail, re.I)
                delay = int(retry) if retry.isdigit() else int(match.group(1)) if match else 60
                last.retry_after = max(60, delay) + 2
                raise last
            if e.code != 400:
                raise last
            print(f"image request shape #{i} rejected: {detail}")
    else:
        raise last
    item = data["data"][0]
    if item.get("b64_json"):
        return base64.b64decode(item["b64_json"])
    with urllib.request.urlopen(item["url"], timeout=120) as r:
        return r.read()


def _cloudflare(prompt: str, size: str) -> bytes:
    acc, tok = os.environ["CLOUDFLARE_ACCOUNT_ID"], os.environ["CLOUDFLARE_API_TOKEN"]
    data = json.loads(_post(f"https://api.cloudflare.com/client/v4/accounts/{acc}/ai/run/@cf/black-forest-labs/flux-1-schnell",
                            {"prompt": prompt[:2048], "steps": 8}, {"Authorization": f"Bearer {tok}"}))
    return base64.b64decode(data["result"]["image"])


def _placeholder(prompt: str, out: Path) -> None:
    """Deterministic painterly-looking gradient with noise; only for offline tests."""
    import numpy as np
    from PIL import Image, ImageDraw, ImageFilter
    rng = np.random.default_rng(int(hashlib.md5(prompt.encode()).hexdigest()[:8], 16))
    yy, xx = np.mgrid[0:H, 0:W] / np.array([H, W])[:, None, None]
    lx, ly = rng.uniform(.2, .8), rng.uniform(.25, .6)
    light = np.clip(1 - np.hypot(xx - lx, (yy - ly) * .8) * 1.6, 0, 1) ** 1.6
    warm = np.array([rng.uniform(150, 220), rng.uniform(80, 130), rng.uniform(30, 60)])
    base = np.array([18, 12, 10])
    arr = base + light[..., None] * (warm - base)
    img = Image.fromarray(np.clip(arr + rng.normal(0, 6, arr.shape), 0, 255).astype("uint8"))
    d = ImageDraw.Draw(img)
    for _ in range(5):  # silhouettes: columns and figures
        x = rng.uniform(0, W)
        w = rng.uniform(60, 220)
        d.rectangle([x, rng.uniform(.25, .5) * H, x + w, H], fill=(10, 8, 7))
    cx = lx * W
    d.ellipse([cx - 70, H * .38, cx + 70, H * .52], fill=(14, 10, 9))
    d.polygon([(cx - 170, H), (cx - 120, H * .55), (cx + 120, H * .55), (cx + 170, H)], fill=(14, 10, 9))
    img.filter(ImageFilter.GaussianBlur(2.2)).save(out, quality=88)


def _normalize(raw: bytes, out: Path) -> None:
    """Cover-crop any returned size to 1920x1080 JPEG."""
    tmp = out.with_suffix(".src")
    tmp.write_bytes(raw)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(tmp), "-vf",
                    f"scale={W}:{H}:force_original_aspect_ratio=increase:flags=lanczos,crop={W}:{H},unsharp=5:5:0.4",
                    "-q:v", "3", str(out)], check=True)
    tmp.unlink(missing_ok=True)


def generate(prompt: str, out: Path, provider: str = IMAGE_PROVIDER, size: str = IMAGE_SIZE) -> Path:
    if provider == "gateway":
        prompt = fit_gateway_prompt(prompt)
    key = hashlib.sha256(f"{provider}|{IMAGE_MODEL}|{IMAGE_QUALITY}|{size}|{prompt}".encode()).hexdigest()[:24]
    cached = CACHE_DIR / "images" / f"{key}.jpg"
    cached.parent.mkdir(parents=True, exist_ok=True)
    if not cached.exists():
        if provider == "placeholder":
            _placeholder(prompt, cached)
        else:
            fn = _gateway if provider == "gateway" else _cloudflare
            last = None
            for attempt in range(4):  # noqa: B007
                try:
                    _normalize(fn(prompt, size), cached)
                    break
                except Exception as e:  # rate limits, transient 5xx
                    last = e
                    print(f"image attempt {attempt + 1} failed: {str(e)[:300]}")
                    if any(f"HTTP {code}" in str(e) for code in (400, 401, 403, 404)) or isinstance(e, urllib.error.HTTPError) and e.code in (400, 401, 403, 404):
                        break
                    if attempt < 3:
                        time.sleep(getattr(e, "retry_after", 62 if "HTTP 429" in str(e) else 3 * (attempt + 1)))
            if not cached.exists():  # never cache a fallback: the next run must try the real art again
                raise RuntimeError(f"Production image generation failed for {out.name}; refusing placeholder") from last
    out.write_bytes(cached.read_bytes())
    return out


def safe_prompt(p: str) -> str:
    # Image models can refuse graphic violence: keep the drama, drop the gore.
    return re.sub(r"\b(blood(y)?|gore|stab(bed|bing)?|corpse|decapitat\w*|severed)\b", "dramatic", p, flags=re.I)


def illustrate(script: dict, out_dir: Path, provider: str = IMAGE_PROVIDER, log=print) -> list[Path]:
    img_dir = out_dir / "images"
    img_dir.mkdir(parents=True, exist_ok=True)
    jobs = []
    for si, seg in enumerate(script["segments"]):
        for ki, shot in enumerate(seg["shots"]):
            path = img_dir / f"s{si:03d}_{ki}.jpg"
            shot["file"] = f"images/{path.name}"
            jobs.append((safe_prompt(expand(shot["image"], script)), path))
    log(f"illustrations: {len(jobs)} shots via {provider}")
    # Prove the provider works before starting parallel requests; cache the real first image.
    if jobs and provider != "placeholder":
        generate(jobs[0][0], jobs[0][1], provider)
        jobs_remaining = jobs[1:]
    else:
        jobs_remaining = jobs
    t0 = time.time()
    with ThreadPoolExecutor(max_workers=1 if provider == "gateway" and IMAGE_MODEL.startswith("recraft/") else IMAGE_WORKERS if provider != "placeholder" else 4) as ex:
        list(ex.map(lambda j: generate(j[0], j[1], provider), jobs_remaining))
    log(f"illustrations done in {time.time() - t0:.0f}s")
    return [p for _, p in jobs]
