"""Narration.

- gateway: Vercel AI Gateway speech endpoint. ElevenLabs v3/v4 read [audio tags] as acting directions;
           Gemini/OpenAI models get the per-segment `delivery` as instructions instead.
- kokoro:  free local fallback (no emotion control).
- dummy:   silence sized to the text, for offline render tests.

Output: one WAV per segment, a joined narration track and timeline.json with segment and shot timings."""
import base64
import datetime as dt
from email.utils import parsedate_to_datetime
import hashlib
import json
import os
import re
import subprocess
import time
import threading
import urllib.error
import urllib.request
import wave
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

from .config import (CACHE_DIR, GATEWAY_URL, KOKORO_VOICE, SEGMENT_GAP_S, TTS_BASE_INSTRUCTIONS, TTS_MODEL,
                     TTS_PROVIDER, TTS_VOICE)

SR = 24000
TAG = re.compile(r"\[[a-z ]{2,24}\]\s*", re.I)


_REQUEST_LOCK = threading.Lock()
_NEXT_REQUEST = 0.0


def _pace_gateway() -> None:
    global _NEXT_REQUEST
    interval = float(os.getenv("TTS_REQUEST_INTERVAL_SECONDS", "0"))
    if interval <= 0:
        return
    with _REQUEST_LOCK:
        time.sleep(max(0.0, _NEXT_REQUEST - time.monotonic()))
        _NEXT_REQUEST = time.monotonic() + interval


def _rate_limit_wait(error, attempt: int) -> float:
    header = error.headers.get("Retry-After", "") if error.headers else ""
    try:
        wait = float(header)
    except ValueError:
        try:
            stamp = parsedate_to_datetime(header)
            if stamp.tzinfo is None:
                stamp = stamp.replace(tzinfo=dt.timezone.utc)
            wait = (stamp - dt.datetime.now(dt.timezone.utc)).total_seconds()
        except (TypeError, ValueError, OverflowError):
            wait = 0.0
    return max(60.0 * (2 ** min(attempt, 2)), wait) + 2.0


def _read_any(path: Path) -> np.ndarray:
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", str(path), "-f", "s16le", "-ac", "1", "-ar", str(SR), "-"],
                         check=True, capture_output=True).stdout
    return np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768


def _write_wav(path: Path, audio: np.ndarray) -> None:
    pcm = (np.clip(audio, -1, 1) * 32767).astype(np.int16)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())


def _gateway_tts(text: str, delivery: str, out: Path) -> None:
    eleven = TTS_MODEL.startswith("elevenlabs/")
    body = {"text": text if eleven else TAG.sub("", text), "voice": TTS_VOICE,
            "outputFormat": "mp3" if eleven else "wav"}
    if not eleven:
        body["instructions"] = f"{TTS_BASE_INSTRUCTIONS} {delivery}".strip()
    else:
        # v3/v4 run in "dialogue" mode: only stability and similarity are honoured; emotion comes from [audio tags]
        body["providerOptions"] = {"elevenlabs": {"voiceSettings": {"stability": 0.35, "similarityBoost": 0.8}}}
    req = urllib.request.Request(
        f"{GATEWAY_URL}/v4/ai/speech-model", data=json.dumps(body).encode(),
        headers={"Authorization": f"Bearer {os.environ['AI_GATEWAY_API_KEY']}", "ai-gateway-protocol-version": "0.0.1",
                 "ai-speech-model-specification-version": "4", "ai-model-id": TTS_MODEL,
                 "Content-Type": "application/json"})
    for attempt in range(5):
        _pace_gateway()
        try:
            with urllib.request.urlopen(req, timeout=300) as r:
                data = json.load(r)
            for w in data.get("warnings") or []:
                print("tts warning:", w)
            clip = base64.b64decode(data["audio"], validate=True)
            if not clip:
                raise RuntimeError("Speech endpoint returned empty audio.")
            temp = out.with_name(f"{out.name}.{threading.get_ident()}.tmp")
            temp.write_bytes(clip)
            temp.replace(out)
            return
        except urllib.error.HTTPError as e:
            if attempt == 4 or (e.code != 429 and e.code not in (408, 500, 502, 503, 504)):
                raise
            delay = _rate_limit_wait(e, attempt) if e.code == 429 else 4 * (attempt + 1)
            print(f"tts retry {attempt + 1}: HTTP {e.code}; waiting {delay:.0f}s", flush=True)
            time.sleep(delay)
        except (urllib.error.URLError, TimeoutError) as e:
            if attempt == 4:
                raise
            print(f"tts retry {attempt + 1}: {e}", flush=True)
            time.sleep(4 * (attempt + 1))


def _segment_audio(i: int, seg: dict, engine: str, audio_dir: Path, kokoro=None) -> np.ndarray:
    text = seg["narration"].strip()
    delivery = seg.get("delivery", "")
    if i == 0:
        text = TAG.sub("", text)
        delivery = "Confident, natural documentary speech at normal volume; never whisper or use breathy delivery."
    else:
        text = re.sub(r"\[(?:whispers?|whispering|sighs?|softly|hushed)\]\s*", "", text, flags=re.I)
    if engine == "dummy":
        return np.zeros(int(SR * max(2.0, len(TAG.sub("", text).split()) / 2.4)), dtype=np.float32)
    if engine == "kokoro":
        parts = [a for _, _, a in kokoro(TAG.sub("", text), voice=KOKORO_VOICE, speed=0.92) if a is not None]
        return np.concatenate([p.numpy() if hasattr(p, "numpy") else np.asarray(p) for p in parts]).astype(np.float32)
    key = hashlib.sha256(f"{TTS_MODEL}|{TTS_VOICE}|{delivery}|{text}".encode()).hexdigest()[:24]
    cached = CACHE_DIR / "tts" / f"{key}.bin"
    cached.parent.mkdir(parents=True, exist_ok=True)
    if not cached.exists():
        _gateway_tts(text, delivery, cached)
    audio = _read_any(cached)
    # trim leading/trailing silence so the edit stays tight
    nz = np.where(np.abs(audio) > 0.01)[0]
    return audio[max(0, nz[0] - 1200): nz[-1] + 2400] if len(nz) else audio


def synthesize(script: dict, out_dir: Path, engine: str = TTS_PROVIDER, log=print) -> dict:
    audio_dir = out_dir / "audio"
    audio_dir.mkdir(parents=True, exist_ok=True)
    kokoro = None
    if engine == "kokoro":
        from kokoro import KPipeline
        kokoro = KPipeline(lang_code="b")
    segs = script["segments"]
    workers = 1 if engine != "gateway" or float(os.getenv("TTS_REQUEST_INTERVAL_SECONDS", "0")) > 0 else 4
    t0 = time.time()
    with ThreadPoolExecutor(max_workers=workers) as ex:
        clips = list(ex.map(lambda p: _segment_audio(p[0], p[1], engine, audio_dir, kokoro), enumerate(segs)))
    log(f"voice: {len(clips)} segments in {time.time() - t0:.0f}s ({engine})")

    lead = 0.15  # immediate documentary hook
    t = lead
    chunks = [np.zeros(int(SR * lead), dtype=np.float32)]
    timeline = []
    for i, (seg, audio) in enumerate(zip(segs, clips)):
        gap = SEGMENT_GAP_S + (1.4 if i + 1 < len(segs) and segs[i + 1].get("chapter") else 0.0)
        dur = len(audio) / SR
        start = t if i else 0.0
        seg_len = (t + dur + gap) - start
        shots = []
        n = len(seg["shots"])
        for k in range(n):  # spread shots evenly over the segment
            shots.append({"start": round(start + seg_len * k / n, 3), "duration": round(seg_len / n, 3)})
        timeline.append({"index": i, "start": round(start, 3), "duration": round(seg_len, 3),
                         "voice_start": round(t, 3), "shots": shots, "mood": seg.get("mood"), "chapter": seg.get("chapter", "")})
        chunks += [audio, np.zeros(int(SR * gap), dtype=np.float32)]
        t += dur + gap
    narration = np.concatenate(chunks)
    _write_wav(audio_dir / "narration.wav", narration)
    total = round(len(narration) / SR + 3.0, 3)
    meta = {"segments": timeline, "total": total, "narration": "audio/narration.wav"}
    (out_dir / "timeline.json").write_text(json.dumps(meta, indent=2))
    return meta
