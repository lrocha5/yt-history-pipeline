"""One-off full Geta build from the approved V3 proof; no publishing side effects."""
import argparse
import hashlib
import json
import os
from pathlib import Path
from shutil import copy2
from types import SimpleNamespace
from copy import deepcopy

from pipeline import images, music, publish, render, render_ffmpeg, script as scr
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


def render_full(archive, alt=None):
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

    planned = {}
    if alt:
        scene_map = json.loads((alt / "scene-map.json").read_text())
        for ix, specs in scene_map.items():
            i = int(ix)
            if not 19 <= i < len(script["segments"]) or not 2 <= len(specs) <= 4:
                raise ValueError(f"Invalid visual plan for segment {ix}")
            shots = []
            for j, spec in enumerate(specs):
                asset = spec["asset"]
                if asset.startswith("proof-"):
                    _, seg, shot = asset.split("-")
                    p = src / "images" / f"s{seg}_{shot}.jpg"
                else:
                    p = alt / f"{asset}.jpg"
                if not p.is_file() or p.stat().st_size < 4000:
                    raise RuntimeError(f"Missing approved fallback image {asset}")
                planned[f"s{i:03d}_{j}.jpg"] = p
                shots.append({"image": f"Edited documentary illustration: {asset}", "camera": spec["camera"],
                              "label": spec["label"], "transition": "cut", "fx": "none"})
            script["segments"][i]["shots"] = shots
        for name, asset in {"s000_0.jpg": "evidence-0", "s000_1.jpg": "tondo-detail",
                            "s002_2.jpg": "evidence-3"}.items():
            fp = alt / f"{asset}.jpg"
            if not fp.is_file() or fp.stat().st_size < 4000:
                raise RuntimeError(f"Missing corrected opening illustration {asset}")
            planned[name] = fp
        if set(map(int, scene_map)) != set(range(19, len(script["segments"]))):
            raise RuntimeError("The new art must cover all remaining segments.")

    def reuse(prompt, out, provider, size=images.IMAGE_SIZE):
        if out.name in planned:
            copy2(planned[out.name], out)
            return out
        if out.name in approved:
            copy2(approved[out.name], out)
            return out
        if alt:
            fitted = images.fit_gateway_prompt(prompt)
            key = hashlib.sha256(
                f"{provider}|{images.IMAGE_MODEL}|{images.IMAGE_QUALITY}|{size}|{fitted}".encode()
            ).hexdigest()[:24]
            restored = images.CACHE_DIR / "images" / f"{key}.jpg"
            if not restored.is_file():
                raise RuntimeError(f"Existing historical illustration missing: {out.name}")
        return orig_generate(prompt, out, provider, size)

    images.generate = reuse
    render.render_thumbnails = lambda *a, **kw: [OUT / "thumbnail.png", OUT / "thumbnail_alt1.png", OUT / "thumbnail_alt2.png"]
    if alt:
        render.render_video = lambda proj, video: render_ffmpeg.render(script, OUT, video, log=log)
    log(f"Reusing {len(approved)} approved shots and three thumbnails; {len(planned)} offline edited shots")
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
    parser.add_argument("--alt", type=Path)
    args = parser.parse_args()
    if args.step == "write":
        write()
    elif args.step == "render":
        render_full(args.proof, args.alt)
    else:
        check_channel()
