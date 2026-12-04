"""Central settings. Everything can be overridden with environment variables (GitHub repo Variables)."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CHANNEL_DIR = ROOT / "channel"
PROMPTS_DIR = ROOT / "prompts"
TEMPLATES_DIR = ROOT / "templates"
MUSIC_DIR = ROOT / "music"
CACHE_DIR = Path(os.getenv("CACHE_DIR", Path.home() / ".cache" / "erased-page"))
EPISODES_DIR = Path(os.getenv("EPISODES_DIR", ROOT / "episodes"))

# Length: 4,000 words at a dramatic British pace is about 27 minutes.
TARGET_MINUTES = int(os.getenv("TARGET_MINUTES", "27"))
TARGET_WORDS = int(os.getenv("TARGET_WORDS", str(TARGET_MINUTES * 148)))

# One key for voice and images: Vercel AI Gateway (https://vercel.com/ai-gateway), secret AI_GATEWAY_API_KEY.
GATEWAY_URL = os.getenv("GATEWAY_URL", "https://ai-gateway.vercel.sh")

# Voice. Default: ElevenLabs v4 with "George" (warm British storyteller) + audio tags for emotion.
# Economy: TTS_MODEL=google/gemini-3.8-flash-tts TTS_VOICE=Charon (British accent set via instructions).
TTS_PROVIDER = os.getenv("TTS_PROVIDER", "gateway")  # gateway | kokoro | dummy
TTS_MODEL = os.getenv("TTS_MODEL", "elevenlabs/eleven-v4")
TTS_VOICE = os.getenv("TTS_VOICE", "JBFqnCBsd6RMkjVDRZzb")  # ElevenLabs premade "George"
TTS_BASE_INSTRUCTIONS = os.getenv(
    "TTS_BASE_INSTRUCTIONS",
    "Narrate as a seasoned British documentary storyteller with a refined English accent. "
    "Confident, clearly projected normal speaking voice, conversational authority, natural pauses, never whisper.")
KOKORO_VOICE = os.getenv("KOKORO_VOICE", "bm_george")
SEGMENT_GAP_S = float(os.getenv("SEGMENT_GAP_S", "0.6"))

# Images. FLUX 3.1 "fast" via the gateway is about US$0.0075 per image.
IMAGE_PROVIDER = os.getenv("IMAGE_PROVIDER", "gateway")  # gateway | cloudflare | placeholder
IMAGE_MODEL = os.getenv("IMAGE_MODEL", "bfl/flux-3.1-image")
IMAGE_QUALITY = os.getenv("IMAGE_QUALITY", "standard")
IMAGE_SIZE = os.getenv("IMAGE_SIZE", "1536x864")
IMAGE_WORKERS = int(os.getenv("IMAGE_WORKERS", "6"))
# Art direction (channel/visual-bible.md). The repo variable ART_STYLE overrides it when set.
ART_STYLE = os.getenv("ART_STYLE") or (
    "Museum-quality historical oil painting and investigative archive editorial aesthetic, luminous readable midtones, selective directional chiaroscuro, rich painterly brushwork, "
    "natural stone and ivory, charcoal, restrained oxide red and antique gold, atmospheric depth, "
    "historically accurate costume and architecture, emotional faces, 16:9 widescreen composition. "
    "No text, no letters, no captions, no watermark, no modern objects, no generic silhouettes, no muddy sepia, no excessive vignette.")

# Music bed (Kevin MacLeod, CC BY 4.0, credited automatically in the description).
MUSIC_VOLUME_DB = float(os.getenv("MUSIC_VOLUME_DB", "-17"))

FPS = int(os.getenv("FPS", "30"))
RENDER_QUALITY = os.getenv("RENDER_QUALITY", "standard")
RENDER_WORKERS = os.getenv("RENDER_WORKERS", "auto")

# Publishing: "youtube" (needs an audited API project), "drive", or "none" (GitHub artifact only)
PUBLISH_MODE = os.getenv("PUBLISH_MODE", "none")
YT_PRIVACY = os.getenv("YT_PRIVACY", "private")  # private + publishAt = scheduled
YT_PUBLISH_HOUR_UTC = int(os.getenv("YT_PUBLISH_HOUR_UTC", "22"))
YT_CATEGORY_ID = os.getenv("YT_CATEGORY_ID", "27")  # Education
