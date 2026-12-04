"""Dramatic score: one track per chapter, picked by the chapter's mood, crossfaded, ducked under the voice.

Tracks: Kevin MacLeod (incompetech.com), CC BY 4.0. Credits are returned for the video description."""
import json
import os
import random
import subprocess
import urllib.parse
import urllib.request
from pathlib import Path

import numpy as np

from .config import CACHE_DIR, MUSIC_DIR, MUSIC_VOLUME_DB

SR = 48000
XFADE = 3.0


def _download(file: str) -> Path | None:
    cat = json.loads((MUSIC_DIR / "catalog.json").read_text())
    dest = CACHE_DIR / "music" / file
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists() and dest.stat().st_size > 100_000:
        return dest
    url = cat["source"] + urllib.parse.quote(file)
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 erased-page-pipeline"})
        with urllib.request.urlopen(req, timeout=120) as r:
            dest.write_bytes(r.read())
        return dest if dest.stat().st_size > 100_000 else None
    except Exception as e:
        print(f"music download failed {file}: {e}")
        return None


def _decode(path: Path) -> np.ndarray:
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", str(path), "-f", "f32le", "-ac", "2", "-ar", str(SR), "-"],
                         check=True, capture_output=True).stdout
    return np.frombuffer(raw, dtype=np.float32).reshape(-1, 2)


def _drone(seconds: float, seed: int) -> np.ndarray:
    """Fallback bed if no track can be downloaded: low strings-like pad from sines + filtered noise."""
    rng = np.random.default_rng(seed)
    t = np.arange(int(seconds * SR)) / SR
    base = rng.choice([55.0, 58.27, 61.74, 65.41])
    pad = sum(np.sin(2 * np.pi * base * m * t + rng.random() * 6) * a for m, a in ((1, .5), (1.5, .25), (2, .18), (3, .08)))
    pad *= 0.6 + 0.4 * np.sin(2 * np.pi * t / 11)
    return np.stack([pad, np.roll(pad, 400)], 1).astype(np.float32) * 0.15


def _blocks(timeline: dict) -> list[dict]:
    blocks = []
    for s in timeline["segments"]:
        if not blocks or s["chapter"]:
            blocks.append({"start": s["start"], "mood": s["mood"] or "mystery"})
    for b, nxt in zip(blocks, blocks[1:] + [None]):
        b["end"] = nxt["start"] if nxt else timeline["total"]
    return blocks


def score(timeline: dict, out_dir: Path, seed: int = 7, log=print) -> list[str]:
    config = json.loads((MUSIC_DIR / "catalog.json").read_text())
    profile_name = os.getenv("MUSIC_PROFILE")
    profile = config["profiles"][profile_name] if profile_name else None
    cat = profile["moods"] if profile else config["moods"]
    rng = random.Random(seed)
    total = int(timeline["total"] * SR)
    bed = np.zeros((total, 2), dtype=np.float32)
    used, credits = set(), []
    for bi, b in enumerate(_blocks(timeline)):
        options = [t for t in cat.get(b["mood"], cat["mystery"]) if t["title"] not in used] or cat.get(b["mood"], cat["mystery"])
        if profile:
            options = profile["opening"] if bi == 0 else options
        else:
            rng.shuffle(options)
        clip = None
        for t in options:
            p = _download(t["file"])
            if p:
                clip, title = _decode(p), t["title"]
                if len(clip):
                    log(f"music cue @ {b['start']:.1f}s ({b['mood']}): {title}")
                    break
                clip = None
        if clip is None and profile:
            raise RuntimeError(f"No licensed cue available for {profile_name}: {b['mood']}")
        if clip is None:
            clip, title = _drone(b["end"] - b["start"] + XFADE, seed + bi), None
        need = int((b["end"] - b["start"] + XFADE) * SR)
        offset = rng.randint(0, len(clip) - need) if not profile and len(clip) > need else 0
        piece = np.concatenate([clip] * (need // max(len(clip), 1) + 2))[offset:offset + need]
        f = int(XFADE * SR)
        ramp = np.linspace(0, 1, f, dtype=np.float32)[:, None]
        piece[:f] *= ramp
        piece[-f:] *= ramp[::-1]
        a = int(b["start"] * SR)
        end = min(a + len(piece), total)
        bed[a:end] += piece[: end - a]
        if title:
            used.add(title)
            if title not in credits:
                credits.append(title)
    # tail fade
    tail = min(total, int(4 * SR))
    if tail:
        bed[-tail:] *= np.linspace(1, 0, tail, dtype=np.float32)[:, None]
    bed_path = out_dir / "audio" / "music_bed.wav"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "f32le", "-ac", "2", "-ar", str(SR), "-i", "-",
                    str(bed_path)], input=bed.tobytes(), check=True)
    log(f"score: {len(credits)} tracks: {', '.join(credits) or 'generated pad'}")
    return credits


def mix(out_dir: Path, timeline: dict) -> Path:
    """Voice up front; music at MUSIC_VOLUME_DB, swelling in pauses and ducking under speech."""
    a = out_dir / "audio"
    out = a / "mix.m4a"
    subprocess.run([
        "ffmpeg", "-y", "-loglevel", "error",
        "-i", str(a / "narration.wav"), "-i", str(a / "music_bed.wav"),
        "-filter_complex",
        "[0:a]aresample=48000,pan=stereo|c0=c0|c1=c0,highpass=f=70,acompressor=threshold=-20dB:ratio=3:attack=8:release=120,"
        "apad,asplit=2[v][key];"
        f"[1:a]volume={MUSIC_VOLUME_DB}dB[m];"
        "[m][key]sidechaincompress=threshold=0.02:ratio=6:attack=40:release=900:makeup=1[duck];"
        f"[v][duck]amix=inputs=2:duration=longest:normalize=0,atrim=0:{timeline['total']:.2f},"
        "loudnorm=I=-14:TP=-1.5:LRA=11[out]",
        "-map", "[out]", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", str(out)], check=True)
    return out
