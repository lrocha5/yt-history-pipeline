"""Topic selection, two-stage writing (hero's-journey plan, then act by act) and fact-checking."""
import json
from pathlib import Path

import yaml

from .config import CHANNEL_DIR, TARGET_MINUTES, TARGET_WORDS
from .llm import extract_json, render_prompt, run_claude

CAMERAS = ["push_in", "pull_out", "pan_left", "pan_right", "tilt_up", "tilt_down", "drift"]
FX = {"none", "dust", "embers", "fog", "rain", "candle", "snow"}
MOODS = {"dread", "grief", "epic", "mystery", "hope", "tension"}


def load_topics() -> dict:
    return yaml.safe_load((CHANNEL_DIR / "topics.yaml").read_text())


def save_topics(data: dict) -> None:
    (CHANNEL_DIR / "topics.yaml").write_text(yaml.safe_dump(data, sort_keys=False, allow_unicode=True, width=120))


def next_topic(topic_id: str | None = None) -> dict:
    topics = load_topics()["topics"]
    if topic_id:
        for t in topics:
            if t["id"] == topic_id:
                return t
        raise KeyError(f"topic {topic_id} not in backlog")
    for t in topics:
        if t.get("status") == "todo":
            return t
    raise RuntimeError("Backlog is empty: run the topics workflow")


def set_topic_status(topic_id: str, status: str, **extra) -> None:
    data = load_topics()
    for t in data["topics"]:
        if t["id"] == topic_id:
            t["status"] = status
            t.update(extra)
    save_topics(data)


def write_script(topic: dict, out_dir: Path, log=print) -> dict:
    outline_path = out_dir / "outline.json"
    if not outline_path.exists():
        log("research + hero's journey plan")
        reply = run_claude(render_prompt("outline", target_minutes=TARGET_MINUTES, target_words=TARGET_WORDS, **topic),
                           allowed_tools="WebSearch,WebFetch,Read", max_turns=120)
        outline_path.write_text(json.dumps(extract_json(reply), indent=2, ensure_ascii=False))
    plan = json.loads(outline_path.read_text())

    segments: list = []
    for act in plan["acts"]:
        act_path = out_dir / f"act{act['act']}.json"
        if not act_path.exists():
            words = int(TARGET_WORDS * act.get("minutes", 6) / max(sum(a.get("minutes", 6) for a in plan["acts"]), 1))
            previous = ", ".join(f"act {a['act']}" for a in plan["acts"] if a["act"] < act["act"]) or "none"
            log(f"writing act {act['act']} (~{words} words)")
            reply = run_claude(render_prompt("act", outline_path=outline_path, act=act["act"],
                                             stages=act["stages"], words=words, previous=previous),
                               allowed_tools="WebSearch,WebFetch,Read", max_turns=60)
            act_path.write_text(json.dumps(extract_json(reply), indent=2, ensure_ascii=False))
        segments += json.loads(act_path.read_text())["segments"]

    script = {k: v for k, v in plan.items() if k != "acts"}
    script["segments"] = segments
    script["description"] = script.get("description") or script.get("logline", "")
    validate(script)
    (out_dir / "script.json").write_text(json.dumps(script, indent=2, ensure_ascii=False))
    return script


def fact_check(out_dir: Path) -> dict:
    script_path = out_dir / "script.json"
    reply = run_claude(render_prompt("factcheck", script_path=script_path, report_path=out_dir / "factcheck.md"),
                       allowed_tools="WebSearch,WebFetch,Read,Write,Edit", max_turns=150)
    if "FACTCHECK_FAILED" in reply:
        raise RuntimeError("Fact-check failed: " + reply.split("FACTCHECK_FAILED", 1)[1][:300])
    script = json.loads(script_path.read_text())
    validate(script)
    return script


def word_count(script: dict) -> int:
    return sum(len(s["narration"].split()) for s in script["segments"])


def validate(script: dict) -> None:
    segs = script.get("segments") or []
    if len(segs) < 3:
        raise ValueError("script has fewer than 3 segments")
    last_cam = None
    for i, s in enumerate(segs):
        if not s.get("narration", "").strip():
            raise ValueError(f"segment {i} has empty narration")
        s.setdefault("chapter", "")
        s["mood"] = s.get("mood") if s.get("mood") in MOODS else "mystery"
        s.setdefault("delivery", "")
        shots = s.get("shots") or [{"image": s["narration"][:300]}]
        for sh in shots:
            cam = sh.get("camera")
            if cam not in CAMERAS or cam == last_cam:
                cam = next(c for c in CAMERAS[i % len(CAMERAS):] + CAMERAS if c != last_cam)
            sh["camera"] = last_cam = cam
            sh["fx"] = sh.get("fx") if sh.get("fx") in FX else "none"
            sh.setdefault("label", "")
            sh.setdefault("image", s["narration"][:300])
        s["shots"] = shots
    if not script.get("title"):
        raise ValueError("script missing title")
    script.setdefault("tags", [])
    script.setdefault("characters", [])
    script.setdefault("settings", [])
    script.setdefault("sources", [])
    script.setdefault("thumbnail", {"text": script["title"].upper()[:24], "accent": "", "image": segs[0]["shots"][0]["image"]})
