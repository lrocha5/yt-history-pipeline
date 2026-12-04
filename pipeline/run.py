"""Daily episode pipeline.

    python -m pipeline.run                       # next topic, full run
    python -m pipeline.run --topic geta-damnatio # a specific topic
    python -m pipeline.run --script-file tests/fixtures/sample_script.json --tts dummy --images placeholder --publish none
"""
import argparse
import datetime as dt
import json
import shutil
from pathlib import Path

from . import compose, images, music, publish, render, script as scr, tts
from .config import EPISODES_DIR, IMAGE_PROVIDER, PUBLISH_MODE, TTS_PROVIDER


def log(msg: str) -> None:
    print(f"[{dt.datetime.now().strftime('%H:%M:%S')}] {msg}", flush=True)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--topic")
    ap.add_argument("--script-file", help="skip writing; use an existing script.json")
    ap.add_argument("--skip-factcheck", action="store_true")
    ap.add_argument("--tts", default=TTS_PROVIDER, choices=["gateway", "kokoro", "dummy"])
    ap.add_argument("--images", default=IMAGE_PROVIDER, choices=["gateway", "cloudflare", "placeholder"])
    ap.add_argument("--max-segments", type=int, default=0)
    ap.add_argument("--no-render", action="store_true", help="stop after audio + images (preview)")
    ap.add_argument("--publish", default=PUBLISH_MODE, choices=["youtube", "drive", "none"])
    a = ap.parse_args()

    if a.script_file:
        script = json.loads(Path(a.script_file).read_text())
        topic = {"id": script["id"]}
    else:
        topic = scr.next_topic(a.topic)
    out = EPISODES_DIR / f"{dt.date.today().isoformat()}-{topic['id']}"
    out.mkdir(parents=True, exist_ok=True)
    log(f"episode dir: {out}")

    try:
        if a.script_file:
            scr.validate(script)
            (out / "script.json").write_text(json.dumps(script, indent=2, ensure_ascii=False))
        elif (out / "script.json").exists() and (out / "factcheck.md").exists():
            script = json.loads((out / "script.json").read_text())  # resume a failed run without paying twice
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

        timeline = tts.synthesize(script, out, engine=a.tts, log=log)
        log(f"narration: {timeline['total'] / 60:.1f} min")
        credits = music.score(timeline, out, seed=hash(script["id"]) % 1000, log=log)
        mix = music.mix(out, timeline)

        images.illustrate(script, out, provider=a.images, log=log)
        (out / "script.json").write_text(json.dumps(script, indent=2, ensure_ascii=False))
        render.render_thumbnails(script, out, provider=a.images)
        if a.no_render:
            log("preview mode: stopping before render")
            return

        proj = compose.build(script, timeline, out, mix)
        log("rendering video")
        secs = render.render_video(proj, out / "final.mp4")
        log(f"render took {secs / 60:.1f} min for {timeline['total'] / 60:.1f} min of video")

        log(f"publishing ({a.publish})")
        result = publish.publish(out, script, timeline, mode=a.publish, music=credits)
        (out / "result.json").write_text(json.dumps(result, indent=2, ensure_ascii=False))
        if not a.script_file:
            scr.set_topic_status(topic["id"], "done", published=result.get("publish_at", ""),
                                 video=result.get("url", ""))
        log("done: " + json.dumps({k: v for k, v in result.items() if k != "description"}))
        shutil.rmtree(proj, ignore_errors=True)
    except Exception as e:
        if not a.script_file:
            scr.set_topic_status(topic["id"], "failed", error=str(e)[:300])
        raise


if __name__ == "__main__":
    main()
