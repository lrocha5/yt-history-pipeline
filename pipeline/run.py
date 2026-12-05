"""Episode pipeline with an approval gate.

    python -m pipeline.run --preview 45                       # write full script, render only the first ~45 s
    python -m pipeline.run --episode-dir episodes/2026-12-04-x  # render the full video for review
    python -m pipeline.run                                    # no gate: full run in one go
    python -m pipeline.run --script-file tests/fixtures/sample_script.json --tts dummy --images placeholder --publish none
"""
import argparse
import datetime as dt
import json
import shutil
from pathlib import Path

from . import compose, images, music, publish, render, script as scr, tts
from .config import EPISODES_DIR, IMAGE_PROVIDER, PUBLISH_MODE, ROOT, TTS_PROVIDER


def log(msg: str) -> None:
    print(f"[{dt.datetime.now().strftime('%H:%M:%S')}] {msg}", flush=True)


def first_seconds(script: dict, seconds: float) -> dict:
    """Keep the opening segments that cover about `seconds` of narration (2.3 words/s, dramatic pace)."""
    keep, words = [], 0
    for seg in script["segments"]:
        keep.append(seg)
        words += len(seg["narration"].split())
        if words / 2.3 >= seconds:
            break
    return {**script, "segments": keep}


def produce(script: dict, out: Path, a, final_name: str) -> tuple[dict, list[str], Path]:
    timeline = tts.synthesize(script, out, engine=a.tts, log=log)
    log(f"narration: {timeline['total'] / 60:.1f} min")
    credits = music.score(timeline, out, seed=sum(map(ord, script["id"])) % 1000, log=log)
    mix = music.mix(out, timeline)
    images.illustrate(script, out, provider=a.images, log=log)
    render.render_thumbnails(script, out, provider=a.images)
    proj = compose.build(script, timeline, out, mix)
    log("rendering video")
    secs = render.render_video(proj, out / final_name)
    log(f"render took {secs / 60:.1f} min for {timeline['total'] / 60:.1f} min of video")
    shutil.rmtree(proj, ignore_errors=True)
    return timeline, credits, out / final_name


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--topic")
    ap.add_argument("--script-file", help="skip writing; use an existing script.json")
    ap.add_argument("--episode-dir", help="approved episode: reuse its script and render the full video")
    ap.add_argument("--preview", type=float, default=0, help="render only the first N seconds, then wait for approval")
    ap.add_argument("--skip-factcheck", action="store_true")
    ap.add_argument("--tts", default=TTS_PROVIDER, choices=["gateway", "kokoro", "dummy"])
    ap.add_argument("--images", default=IMAGE_PROVIDER, choices=["gateway", "cloudflare", "placeholder"])
    ap.add_argument("--max-segments", type=int, default=0)
    ap.add_argument("--publish", default=PUBLISH_MODE, choices=["youtube", "drive", "none"])
    a = ap.parse_args()
    if (a.images == "placeholder" or a.tts == "dummy") and (a.publish != "none" or not a.script_file):
        ap.error("Placeholder images and dummy narration are only allowed for explicit offline script tests with --publish none.")

    if a.episode_dir:
        out = (ROOT / a.episode_dir) if not Path(a.episode_dir).is_absolute() else Path(a.episode_dir)
        script = json.loads((out / "script.json").read_text())
        topic = {"id": script["id"]}
    elif a.script_file:
        script = json.loads(Path(a.script_file).read_text())
        topic = {"id": script["id"]}
        out = EPISODES_DIR / f"{dt.date.today().isoformat()}-{topic['id']}"
    else:
        topic = scr.next_topic(a.topic)
        out = EPISODES_DIR / f"{dt.date.today().isoformat()}-{topic['id']}"
    out.mkdir(parents=True, exist_ok=True)
    log(f"episode dir: {out}")
    real_topic = not a.script_file

    try:
        if a.script_file:
            scr.validate(script)
            (out / "script.json").write_text(json.dumps(script, indent=2, ensure_ascii=False))
        elif not a.episode_dir:
            if (out / "script.json").exists() and (out / "factcheck.md").exists():
                script = json.loads((out / "script.json").read_text())
            else:
                script = scr.write_script(topic, out, log=log)
                log(f"draft: {scr.word_count(script)} words, {len(script['segments'])} segments")
                if not a.skip_factcheck:
                    log("fact-checking")
                    script = scr.fact_check(out)
        if a.max_segments:
            script["segments"] = script["segments"][: a.max_segments]
        n_shots = sum(len(s["shots"]) for s in script["segments"])
        log(f"script: {scr.word_count(script)} words, {len(script['segments'])} segments, {n_shots} shots")

        if a.preview:
            part = first_seconds(script, a.preview)
            log(f"preview: first {len(part['segments'])} segments")
            timeline, _, video = produce(part, out, a, "preview.mp4")
            info = {"episode_dir": str(out.relative_to(ROOT)) if out.is_relative_to(ROOT) else str(out),
                    "title": script["title"], "thumbnail_text": script.get("thumbnail", {}).get("text", ""),
                    "words": scr.word_count(script), "segments": len(script["segments"]), "shots": n_shots,
                    "est_minutes": round(scr.word_count(script) / 148, 1), "preview_seconds": round(timeline["total"], 1)}
            (out / "preview.json").write_text(json.dumps(info, indent=2, ensure_ascii=False))
            if real_topic:
                scr.set_topic_status(topic["id"], "awaiting_approval", episode_dir=info["episode_dir"])
            log("preview ready: " + json.dumps(info))
            return

        timeline, credits, _ = produce(script, out, a, "final.mp4")
        log(f"publishing ({a.publish})")
        result = publish.publish(out, script, timeline, mode=a.publish, music=credits)
        (out / "result.json").write_text(json.dumps(result, indent=2, ensure_ascii=False))
        if real_topic:
            status = "uploaded_unverified" if result.get("mode") == "youtube" else "rendered_for_review"
            extra = {"pending_upload_url": result["url"]} if status == "uploaded_unverified" else {}
            scr.set_topic_status(topic["id"], status,
                                 episode_dir=str(out.relative_to(ROOT)) if out.is_relative_to(ROOT) else str(out),
                                 **extra)
        log("done: " + json.dumps({k: v for k, v in result.items() if k != "description"}))
    except Exception as e:
        if real_topic:
            scr.set_topic_status(topic["id"], "failed", error=str(e)[:300])
        raise


if __name__ == "__main__":
    main()
