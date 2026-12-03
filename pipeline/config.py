"""Central settings. Everything can be overridden with environment variables."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CHANNEL_DIR = ROOT / "channel"
PROMPTS_DIR = ROOT / "prompts"
TEMPLATES_DIR = ROOT / "templates"
EPISODES_DIR = Path(os.getenv("EPISODES_DIR", ROOT / "episodes"))

TARGET_WORDS = int(os.getenv("TARGET_WORDS", "1800"))  # about 12 minutes at 150 wpm

# Kokoro voice. bm_george = British male documentary tone. Try am_michael for American.
TTS_VOICE = os.getenv("TTS_VOICE", "bm_george")
TTS_LANG = os.getenv("TTS_LANG", "b")  # 'a' American, 'b' British (must match the voice prefix)
TTS_SPEED = float(os.getenv("TTS_SPEED", "0.95"))
SEGMENT_GAP_S = float(os.getenv("SEGMENT_GAP_S", "0.45"))

FPS = int(os.getenv("FPS", "30"))
RENDER_QUALITY = os.getenv("RENDER_QUALITY", "standard")
RENDER_WORKERS = os.getenv("RENDER_WORKERS", "auto")

# Publishing: "youtube" (needs an audited API project), "drive", or "none" (GitHub artifact only)
PUBLISH_MODE = os.getenv("PUBLISH_MODE", "none")
YT_PRIVACY = os.getenv("YT_PRIVACY", "private")  # private + publishAt = scheduled
YT_PUBLISH_HOUR_UTC = int(os.getenv("YT_PUBLISH_HOUR_UTC", "22"))  # 17:00 US Eastern in winter
YT_CATEGORY_ID = os.getenv("YT_CATEGORY_ID", "27")  # Education

STRUCTURE_VARIATIONS = [
    "chronological with a cold open on the erasure",
    "start at the modern recovery of the evidence and flash back",
    "told through five surviving documents",
    "told through one minor witness",
    "countdown of the steps of the erasure or the disaster",
]
