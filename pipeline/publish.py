"""Publishing targets.

- youtube: uploads as private with publishAt (scheduled). Only works once the Google Cloud project has
  passed the YouTube API audit; before that YouTube locks API uploads to private permanently.
- drive:   uploads video, thumbnail and metadata to a Google Drive folder for a 2-minute manual upload.
- none:    nothing here; the GitHub workflow keeps the files as a run artifact.

Credentials come from env: GOOGLE_CLIENT_ID, GOOGLE_CLIENT_SECRET, GOOGLE_REFRESH_TOKEN, DRIVE_FOLDER_ID."""
import datetime as dt
import json
import os
from pathlib import Path

from .config import PUBLISH_MODE, YT_CATEGORY_ID, YT_PRIVACY, YT_PUBLISH_HOUR_UTC

SCOPES = ["https://www.googleapis.com/auth/youtube.upload",
          "https://www.googleapis.com/auth/youtube",
          "https://www.googleapis.com/auth/drive.file"]


def _creds():
    from google.oauth2.credentials import Credentials
    from google.auth.transport.requests import Request
    c = Credentials(None, refresh_token=os.environ["GOOGLE_REFRESH_TOKEN"],
                    client_id=os.environ["GOOGLE_CLIENT_ID"], client_secret=os.environ["GOOGLE_CLIENT_SECRET"],
                    token_uri="https://oauth2.googleapis.com/token", scopes=SCOPES)
    c.refresh(Request())
    return c


def next_slot(now: dt.datetime | None = None) -> str:
    now = now or dt.datetime.now(dt.timezone.utc)
    slot = now.replace(hour=YT_PUBLISH_HOUR_UTC, minute=0, second=0, microsecond=0)
    if slot <= now + dt.timedelta(hours=2):
        slot += dt.timedelta(days=1)
    return slot.isoformat().replace("+00:00", "Z")


def description_with_chapters(script: dict, timeline: dict) -> str:
    lines = []
    for item, seg in zip(timeline["segments"], script["segments"]):
        if seg.get("chapter"):
            s = int(item["start"])
            lines.append(f"{s // 60}:{s % 60:02d} {seg['chapter']}")
    if lines and not lines[0].startswith("0:00"):
        lines.insert(0, "0:00 Intro")
    chapters = "\n".join(lines) if len(lines) >= 3 else ""
    return script["description"] + ("\n\nChapters\n" + chapters if chapters else "")


def credits_block(music: list[str]) -> str:
    lines = ["", "Illustrations: original AI-generated artwork for this channel. Narration: AI voice.",
             "Every fact is checked against the sources listed above."]
    if music:
        lines += ["", "Music"] + [f'"{t}" Kevin MacLeod (incompetech.com)' for t in music] + [
            "Licensed under Creative Commons: By Attribution 4.0 License", "http://creativecommons.org/licenses/by/4.0/"]
    return "\n".join(lines)


def publish(out_dir: Path, script: dict, timeline: dict, mode: str = PUBLISH_MODE, music: list[str] | None = None) -> dict:
    desc = description_with_chapters(script, timeline) + "\n" + credits_block(music or [])
    (out_dir / "description.txt").write_text(desc)
    meta = {"title": script["title"], "description": desc, "tags": script.get("tags", [])[:15],
            "publish_at": next_slot()}
    (out_dir / "upload.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False))
    if mode == "youtube":
        return _youtube(out_dir, meta)
    if mode == "drive":
        return _drive(out_dir, meta)
    return {"mode": "none", **meta}


def _youtube(out_dir: Path, meta: dict) -> dict:
    from googleapiclient.discovery import build
    from googleapiclient.http import MediaFileUpload
    yt = build("youtube", "v3", credentials=_creds(), cache_discovery=False)
    body = {
        "snippet": {"title": meta["title"][:100], "description": meta["description"][:5000],
                    "tags": meta["tags"], "categoryId": YT_CATEGORY_ID, "defaultLanguage": "en",
                    "defaultAudioLanguage": "en"},
        "status": {"privacyStatus": YT_PRIVACY, "publishAt": meta["publish_at"],
                   "selfDeclaredMadeForKids": False, "containsSyntheticMedia": True},
    }
    req = yt.videos().insert(part="snippet,status", body=body,
                             media_body=MediaFileUpload(str(out_dir / "final.mp4"), chunksize=16 * 1024 * 1024,
                                                        resumable=True, mimetype="video/mp4"))
    resp = None
    while resp is None:
        _, resp = req.next_chunk()
    vid = resp["id"]
    try:
        yt.thumbnails().set(videoId=vid, media_body=MediaFileUpload(str(out_dir / "thumbnail.png"),
                                                                     mimetype="image/png")).execute()
    except Exception as e:  # custom thumbnails need a phone-verified channel
        print("thumbnail upload skipped:", e)
    return {"mode": "youtube", "video_id": vid, "url": f"https://youtu.be/{vid}", **meta}


def _drive(out_dir: Path, meta: dict) -> dict:
    from googleapiclient.discovery import build
    from googleapiclient.http import MediaFileUpload
    drive = build("drive", "v3", credentials=_creds(), cache_discovery=False)
    parent = os.environ.get("DRIVE_FOLDER_ID")
    folder = drive.files().create(body={"name": f"{meta['publish_at'][:10]} {meta['title']}",
                                        "mimeType": "application/vnd.google-apps.folder",
                                        **({"parents": [parent]} if parent else {})}, fields="id,webViewLink").execute()
    for name, mime in (("final.mp4", "video/mp4"), ("thumbnail.png", "image/png"),
                       ("thumbnail_alt1.png", "image/png"), ("thumbnail_alt2.png", "image/png"),
                       ("upload.json", "application/json"), ("description.txt", "text/plain"),
                       ("factcheck.md", "text/markdown")):
        p = out_dir / name
        if p.exists():
            drive.files().create(body={"name": name, "parents": [folder["id"]]},
                                 media_body=MediaFileUpload(str(p), mimetype=mime, resumable=True)).execute()
    return {"mode": "drive", "folder": folder["webViewLink"], **meta}
