"""Narration with Kokoro-82M (Apache 2.0, runs on CPU). One WAV per segment, then one joined track.

`engine="dummy"` writes silence sized to the text, for render tests where the model can't be downloaded."""
import json
import subprocess
import wave
from pathlib import Path

import numpy as np

from .config import SEGMENT_GAP_S, TTS_LANG, TTS_SPEED, TTS_VOICE

SR = 24000


def _write_wav(path: Path, audio: np.ndarray) -> None:
    pcm = (np.clip(audio, -1, 1) * 32767).astype(np.int16)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())


def synthesize(script: dict, out_dir: Path, engine: str = "kokoro") -> dict:
    audio_dir = out_dir / "audio"
    audio_dir.mkdir(parents=True, exist_ok=True)
    pipeline = None
    if engine == "kokoro":
        from kokoro import KPipeline  # imported lazily: heavy
        pipeline = KPipeline(lang_code=TTS_LANG)

    gap = np.zeros(int(SR * SEGMENT_GAP_S), dtype=np.float32)
    timeline = []
    chunks = []
    t = 0.0
    for i, seg in enumerate(script["segments"]):
        text = seg["narration"].strip()
        if pipeline is not None:
            parts = [a for _, _, a in pipeline(text, voice=TTS_VOICE, speed=TTS_SPEED) if a is not None]
            audio = np.concatenate([p.numpy() if hasattr(p, "numpy") else np.asarray(p) for p in parts]).astype(np.float32)
        else:
            words = len(text.split())
            audio = np.zeros(int(SR * max(2.0, words / 2.5)), dtype=np.float32)
        _write_wav(audio_dir / f"seg_{i:03d}.wav", audio)
        dur = len(audio) / SR
        timeline.append({"index": i, "start": round(t, 3), "duration": round(dur + SEGMENT_GAP_S, 3)})
        chunks += [audio, gap]
        t += dur + SEGMENT_GAP_S

    full = np.concatenate(chunks)
    lead = np.zeros(int(SR * 0.6), dtype=np.float32)  # breathing room before the first word
    full = np.concatenate([lead, full])
    for item in timeline:
        item["start"] = round(item["start"] + 0.6, 3)
    timeline[0]["start"] = 0.0
    timeline[0]["duration"] = round(timeline[0]["duration"] + 0.6, 3)

    narration_wav = audio_dir / "narration.wav"
    _write_wav(narration_wav, full)
    total = len(full) / SR + 1.5  # tail for the outro fade

    _add_room_tone(narration_wav, audio_dir / "mix.m4a", total)
    meta = {"segments": timeline, "total": round(total, 3), "audio": "audio/mix.m4a"}
    (out_dir / "timeline.json").write_text(json.dumps(meta, indent=2))
    return meta


def _add_room_tone(narration: Path, out: Path, total: float) -> None:
    """Mix a very low brown-noise bed under the voice (generated, so no music rights issues),
    normalize to YouTube's -14 LUFS and encode AAC."""
    subprocess.run([
        "ffmpeg", "-y", "-loglevel", "error",
        "-i", str(narration),
        "-f", "lavfi", "-t", f"{total:.2f}", "-i", "anoisesrc=color=brown:amplitude=0.02:sample_rate=24000",
        "-filter_complex",
        "[1:a]lowpass=f=400,volume=0.35[bed];[0:a]apad[v];[v][bed]amix=inputs=2:duration=shortest:normalize=0,"
        f"afade=t=out:st={max(total - 1.5, 0):.2f}:d=1.5,loudnorm=I=-14:TP=-1.5:LRA=11[out]",
        "-map", "[out]", "-t", f"{total:.2f}", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", str(out),
    ], check=True)
