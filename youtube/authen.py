"""
YouTube OAuth Authentication.
Run once to get initial access + refresh tokens saved to .env.

Requires: youtube/client_secrets.json (download from Google Cloud Console)

Usage: python3 youtube/authen.py
"""

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
from dotenv import load_dotenv, set_key
from google_auth_oauthlib.flow import InstalledAppFlow

BASE_DIR = Path(__file__).parent.parent
ENV_FILE = BASE_DIR / ".env"
CLIENT_SECRETS = Path(__file__).parent / "client_secrets.json"

SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube.readonly",
]

load_dotenv(ENV_FILE, override=True)

if not CLIENT_SECRETS.exists():
    print(f"[FAIL] client_secrets.json not found at {CLIENT_SECRETS}")
    print("       Download from: https://console.cloud.google.com/apis/credentials")
    sys.exit(1)


def authenticate():
    flow = InstalledAppFlow.from_client_secrets_file(str(CLIENT_SECRETS), SCOPES)
    creds = flow.run_local_server(port=8090)

    set_key(str(ENV_FILE), "YT_CLIENT_ID", creds.client_id)
    set_key(str(ENV_FILE), "YT_CLIENT_SECRET", creds.client_secret)
    set_key(str(ENV_FILE), "YT_ACCESS_TOKEN", creds.token)
    set_key(str(ENV_FILE), "YT_REFRESH_TOKEN", creds.refresh_token)
    set_key(str(ENV_FILE), "YT_TOKEN_EXPIRY", creds.expiry.isoformat() if creds.expiry else "")

    print(f"\n[OK] YouTube authenticated!")
    print(f"     Access Token:  {creds.token[:30]}...")
    print(f"     Refresh Token: {creds.refresh_token[:30]}...")
    print(f"     Expires:       {creds.expiry}")
    print(f"\n     Tokens saved to .env")


if __name__ == "__main__":
    authenticate()
