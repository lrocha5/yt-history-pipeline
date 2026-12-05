"""Prevent exact reuse and repeated source assets within one episode."""
import argparse
import hashlib
import json
import re
from collections import defaultdict
from pathlib import Path


def duplicates(keys):
    positions = defaultdict(list)
    for index, key in enumerate(keys, 1):
        positions[key].append(index)
    return {key: hits for key, hits in positions.items() if len(hits) > 1}


def require_unique(keys, kind):
    hits = duplicates(keys)
    if hits:
        examples = "; ".join(", ".join(map(str, x)) for x in list(hits.values())[:8])
        raise ValueError(f"Repeated {kind}; shot numbers: {examples}. Replace the source visuals before rendering.")


def require_unique_prompts(prompts):
    require_unique((re.sub(r"[^\w\s]", "", re.sub(r"\s+", " ", p.strip().casefold())) for p in prompts),
                   "illustration prompts")


def require_unique_images(paths):
    require_unique((hashlib.sha256(Path(p).read_bytes()).hexdigest() for p in paths), "image files")


def source_key(asset_id):
    if not isinstance(asset_id, str) or not asset_id.split(":", 1)[0].strip():
        raise ValueError("Each shot requires a nonempty canonical source asset ID")
    return asset_id.split(":", 1)[0].strip().casefold()


def audit_sources(asset_ids):
    keys = [source_key(a) for a in asset_ids]
    if not keys:
        raise ValueError("A shot list cannot be empty")
    hits = duplicates(keys)
    return {"shots":len(keys),"unique_sources":len(set(keys)), "repeat_slots":len(keys)-len(set(keys)),
            "consecutive_repeats":sum(a == b for a,b in zip(keys,keys[1:])), "repeated_sources":hits}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--report-only", action="store_true", help="Audit legacy edit without blocking")
    args = parser.parse_args()
    data = json.loads(args.manifest.read_text())
    if isinstance(data, dict):
        assets = [asset for segment in data.values() for asset in segment]
    elif isinstance(data, list):
        assets = [shot["asset_id"] if isinstance(shot, dict) else shot for shot in data]
    else:
        parser.error("Use a list of source assets or a segment-to-assets mapping.")
    result = audit_sources(assets)
    print(json.dumps(result, indent=2))
    if result["repeat_slots"] and not args.report_only:
        parser.exit(1, "Replace repeated source visuals before the final render.\n")


if __name__ == "__main__":
    main()
