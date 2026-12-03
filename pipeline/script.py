"""Topic selection, script writing and fact-checking."""
import json
import random
from pathlib import Path

import yaml

from .config import CHANNEL_DIR, STRUCTURE_VARIATIONS, TARGET_WORDS
from .llm import extract_json, render_prompt, run_claude

SCENE_TYPES = {"title", "date", "document", "quote", "fact", "map", "figure", "list", "chapter"}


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


def write_script(topic: dict, out_dir: Path) -> dict:
    variation = random.choice(STRUCTURE_VARIATIONS)
    prompt = render_prompt("script", target_words=TARGET_WORDS, variation=variation, **topic)
    reply = run_claude(prompt, allowed_tools="WebSearch,WebFetch,Read", max_turns=80)
    script = extract_json(reply)
    script["variation"] = variation
    validate(script)
    path = out_dir / "script.json"
    path.write_text(json.dumps(script, indent=2, ensure_ascii=False))
    return script


def fact_check(out_dir: Path) -> dict:
    script_path = out_dir / "script.json"
    report_path = out_dir / "factcheck.md"
    prompt = render_prompt("factcheck", script_path=script_path, report_path=report_path)
    reply = run_claude(prompt, allowed_tools="WebSearch,WebFetch,Read,Write,Edit", max_turns=100)
    if "FACTCHECK_FAILED" in reply:
        raise RuntimeError("Fact-check failed: " + reply.split("FACTCHECK_FAILED", 1)[1][:300])
    script = json.loads(script_path.read_text())
    validate(script)
    return script


def validate(script: dict) -> None:
    segs = script.get("segments") or []
    if len(segs) < 3:
        raise ValueError("script has fewer than 3 segments")
    run = 0
    last = None
    for i, s in enumerate(segs):
        sc = s.setdefault("scene", {})
        t = sc.get("type", "document")
        if t not in SCENE_TYPES:
            sc["type"] = t = "document"
        run = run + 1 if t == last else 1
        if run >= 3:  # break monotony instead of failing
            sc["type"] = t = "fact" if t != "fact" else "document"
            run = 1
        last = t
        for k in ("heading", "body", "reveal", "date", "place", "attribution", "chapter"):
            sc.setdefault(k, "") if k != "chapter" else s.setdefault("chapter", "")
        sc.setdefault("items", [])
        if not s.get("narration", "").strip():
            raise ValueError(f"segment {i} has empty narration")
    for k in ("title", "description"):
        if not script.get(k):
            raise ValueError(f"script missing {k}")
    script.setdefault("tags", [])
    script.setdefault("thumbnail", {"text": script["title"][:30], "redact": "", "kicker": ""})
