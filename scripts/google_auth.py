"""Run ONCE on your own computer to get the Google refresh token for the pipeline.

    pip install google-auth-oauthlib
    python scripts/google_auth.py path/to/client_secret.json

A browser opens: sign in, then choose the brand channel "The Erased Page" when Google asks which
account or channel to use. The script prints three values; save each as a GitHub secret:
GOOGLE_CLIENT_ID, GOOGLE_CLIENT_SECRET, GOOGLE_REFRESH_TOKEN.

Tip: while the OAuth consent screen is in "Testing" mode, Google expires refresh tokens after 7 days.
Set the consent screen to "In production" (no verification needed for your own use) to keep it valid."""
import json
import sys

from google_auth_oauthlib.flow import InstalledAppFlow

SCOPES = ["https://www.googleapis.com/auth/youtube.upload",
          "https://www.googleapis.com/auth/youtube",
          "https://www.googleapis.com/auth/drive.file"]

if len(sys.argv) != 2:
    sys.exit(__doc__)
flow = InstalledAppFlow.from_client_secrets_file(sys.argv[1], SCOPES)
creds = flow.run_local_server(port=0, prompt="consent", access_type="offline")
cfg = json.load(open(sys.argv[1]))
cfg = cfg.get("installed") or cfg.get("web")
print("\nGOOGLE_CLIENT_ID=" + cfg["client_id"])
print("GOOGLE_CLIENT_SECRET=" + cfg["client_secret"])
print("GOOGLE_REFRESH_TOKEN=" + creds.refresh_token)
