"""One-off full Geta build from the approved V3 proof; no publishing side effects."""
import argparse
import json
import os
from pathlib import Path
from shutil import copy2
from types import SimpleNamespace
from copy import deepcopy

from pipeline import images, music, publish, render, script as scr
from pipeline.run import log, produce

OUT = Path(os.getenv("GETA_OUTPUT", "episodes/geta-full")).resolve()
SCRIPT = OUT / "script.json"
PROOF = Path("tests/fixtures/geta_v3_preview.json")
COLD_OPEN = "The short opening already establishes the missing face, Geta and Caracalla sharing power after their father died, the erasure, and the surviving coins and inscriptions. Start the story immediately after that opening with the Severan succession and do not repeat the opening hook. Do not invent dialogue. Make clear what is visible in surviving evidence and what comes from later written accounts."


def write():
    OUT.mkdir(parents=True, exist_ok=True)
    proof = json.loads(PROOF.read_text())
    topic = deepcopy(scr.next_topic("geta-damnatio"))
    topic["angle"] += " " + COLD_OPEN
    original = scr.write_script(topic, OUT, log=log)
    original["title"] = proof["title"]
    original["thumbnail"] = proof["thumbnail"]
    original["segments"] = proof["segments"] + original["segments"]
    original["characters"] = proof["characters"] + [
        c for c in original.get("characters", []) if c.get("name", "").casefold() not in {"geta", "caracalla"}
    ]
    SCRIPT.write_text(json.dumps(original, ensure_ascii=False, indent=2))
    checked = scr.fact_check(OUT)
    if not (OUT / "factcheck.md").exists():
        raise RuntimeError("Missing fact-check report; refusing to render.")
    if not 3350 <= scr.word_count(checked) <= 4600:
        raise RuntimeError(f"Script is not full length: {scr.word_count(checked)} words")
    if sum(bool(s["chapter"]) for s in checked["segments"]) < 4:
        raise RuntimeError("Full episode has insufficient chapter structure.")
    if len(checked.get("sources", [])) < 5:
        raise RuntimeError("Insufficient documented sources.")
    checked["title"] = proof["title"]
    checked["thumbnail"] = proof["thumbnail"]
    SCRIPT.write_text(json.dumps(checked, ensure_ascii=False, indent=2))
    log(f"Fact-checked full script: {scr.word_count(checked)} words, {len(checked['segments'])} segments")


def checked_copy_thumbnails(src):
    for name in ("thumbnail.png", "thumbnail_alt1.png", "thumbnail_alt2.png"):
        p = src / name
        if not p.is_file():
            raise RuntimeError(f"Approved proof is missing {name}")
        copy2(p, OUT / name)


def render_full(archive):
    proof = json.loads(PROOF.read_text())
    script = json.loads(SCRIPT.read_text())
    src = next(archive.rglob("thumbnail.png")).parent
    checked_copy_thumbnails(src)
    # Reuse the exact approved artwork only where the reviewed shot still matches the proof.
    orig_generate = images.generate
    approved = {}
    for i, (old, new) in enumerate(zip(proof["segments"], script["segments"])):
        for j, (a, b) in enumerate(zip(old["shots"], new["shots"])):
            original = src / "images" / f"s{i:03d}_{j}.jpg"
            if a["image"] == b["image"] and original.is_file():
                approved[f"s{i:03d}_{j}.jpg"] = original

    def reuse(prompt, out, provider, size=images.IMAGE_SIZE):
        if out.name in approved:
            copy2(approved[out.name], out)
            return out
        return orig_generate(prompt, out, provider, size)

    images.generate = reuse
    render.render_thumbnails = lambda *a, **kw: [OUT / "thumbnail.png", OUT / "thumbnail_alt1.png", OUT / "thumbnail_alt2.png"]
    log(f"Reusing {len(approved)} approved shots and three thumbnails")
    timeline, credits, _ = produce(script, OUT, SimpleNamespace(tts="gateway", images="gateway"), "final.mp4")
    publish.publish(OUT, script, timeline, "none", music=credits)


def check_channel():
    from googleapiclient.discovery import build
    keys = ("GOOGLE_CLIENT_ID", "GOOGLE_CLIENT_SECRET", "GOOGLE_REFRESH_TOKEN")
    if not all(os.getenv(k) for k in keys):
        print("YouTube OAuth secrets are not all configured. Studio sign-in is needed.")
        return
    yt = build("youtube", "v3", credentials=publish._creds(), cache_discovery=False)
    target = yt.channels().list(part="id,snippet", forHandle="@erasedpagehistory").execute()["items"]
    owned = yt.channels().list(part="id,snippet", mine=True).execute()["items"]
    if len(target) != 1 or len(owned) != 1 or target[0]["id"] != owned[0]["id"]:
        raise RuntimeError("OAuth does not uniquely match The Erased Page (@erasedpagehistory).")
    print(f"YouTube OAuth verified for {target[0]['snippet']['title']} (@erasedpagehistory). No upload was attempted.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("step", choices=("write", "render", "check-channel"))
    parser.add_argument("--proof", type=Path)
    args = parser.parse_args()
    if args.step == "write":
        write()
    elif args.step == "render":
        render_full(args.proof)
    else:
        check_channel()
