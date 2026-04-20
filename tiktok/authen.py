"""
TikTok OAuth Authentication.
Run once to get initial access + refresh tokens saved to .env.

Usage: python3 tiktok/authen.py
"""

import os
import sys
import webbrowser
import urllib.parse
import requests
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
from dotenv import load_dotenv, set_key

ENV_FILE = Path(__file__).parent.parent / ".env"
load_dotenv(ENV_FILE, override=True)

CLIENT_KEY = os.getenv("TIKTOK_CLIENT_KEY")
CLIENT_SECRET = os.getenv("TIKTOK_CLIENT_SECRET")
REDIRECT_URI = "https://www.actracia.com/callback"

if not CLIENT_KEY or not CLIENT_SECRET:
    print("[FAIL] Set TIKTOK_CLIENT_KEY and TIKTOK_CLIENT_SECRET in .env first")
    sys.exit(1)


def get_auth_url():
    params = {
        "client_key": CLIENT_KEY,
        "scope": "user.info.basic,video.publish,video.upload",
        "response_type": "code",
        "redirect_uri": REDIRECT_URI,
        "state": "tiktok_auth",
    }
    url = "https://www.tiktok.com/v2/auth/authorize/?" + urllib.parse.urlencode(params)
    print(f"\nOpen this URL and authorize:\n\n{url}\n")
    webbrowser.open(url)
    return url


def exchange_code(auth_code):
    resp = requests.post(
        "https://open.tiktokapis.com/v2/oauth/token/",
        headers={"Content-Type": "application/x-www-form-urlencoded"},
        data={
            "client_key": CLIENT_KEY,
            "client_secret": CLIENT_SECRET,
            "code": auth_code,
            "grant_type": "authorization_code",
            "redirect_uri": REDIRECT_URI,
        },
    )
    data = resp.json()
    if "access_token" not in data:
        print(f"[FAIL] Token exchange failed: {data}")
        sys.exit(1)

    set_key(str(ENV_FILE), "TIKTOK_ACCESS_TOKEN", data["access_token"])
    set_key(str(ENV_FILE), "TIKTOK_REFRESH_TOKEN", data["refresh_token"])
    set_key(str(ENV_FILE), "TIKTOK_OPEN_ID", data.get("open_id", ""))

    print(f"\n[OK] TikTok authenticated!")
    print(f"     Open ID:       {data.get('open_id')}")
    print(f"     Access Token:  {data['access_token'][:30]}...")
    print(f"     Refresh Token: {data['refresh_token'][:30]}...")
    print(f"     Expires in:    {data.get('expires_in', '?')} seconds")
    print(f"\n     Tokens saved to .env")


if __name__ == "__main__":
    get_auth_url()
    print("After authorizing, you'll be redirected. Copy the 'code' parameter from the URL.\n")
    auth_code = input("Paste the authorization code here: ").strip()
    if auth_code:
        exchange_code(auth_code)
    else:
        print("No code provided. Exiting.")