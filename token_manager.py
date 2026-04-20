"""
Centralized Token Manager -- all tokens live in .env.

Platforms: TikTok, YouTube, Facebook, Instagram.
Each upload script calls this to get a valid access token.
If expired, it auto-refreshes and saves new tokens back to .env.
"""

import os
import requests
from datetime import datetime, timezone
from pathlib import Path
from dotenv import load_dotenv, set_key

BASE_DIR = Path(__file__).parent
ENV_FILE = BASE_DIR / ".env"


def _load_env():
    load_dotenv(ENV_FILE, override=True)


def _save_env(key, value):
    set_key(str(ENV_FILE), key, value)


# === TikTok ===
# Access token: 24 hours. Refresh token: 1 year (replaced on each refresh).

def _refresh_tiktok():
    _load_env()
    resp = requests.post(
        "https://open.tiktokapis.com/v2/oauth/token/",
        headers={"Content-Type": "application/x-www-form-urlencoded"},
        data={
            "client_key": os.getenv("TIKTOK_CLIENT_KEY"),
            "client_secret": os.getenv("TIKTOK_CLIENT_SECRET"),
            "grant_type": "refresh_token",
            "refresh_token": os.getenv("TIKTOK_REFRESH_TOKEN"),
        },
    )
    data = resp.json()
    if "access_token" not in data:
        raise RuntimeError(f"TikTok refresh failed: {data}")

    _save_env("TIKTOK_ACCESS_TOKEN", data["access_token"])
    _save_env("TIKTOK_REFRESH_TOKEN", data["refresh_token"])
    if data.get("open_id"):
        _save_env("TIKTOK_OPEN_ID", data["open_id"])
    print(f"[OK] TikTok token refreshed (expires in {data.get('expires_in', '?')}s)")
    return data["access_token"]


def get_tiktok_token():
    _load_env()
    token = os.getenv("TIKTOK_ACCESS_TOKEN")
    if not token:
        return _refresh_tiktok()

    r = requests.get(
        "https://open.tiktokapis.com/v2/user/info/?fields=open_id",
        headers={"Authorization": f"Bearer {token}"},
    )
    if r.status_code == 200 and r.json().get("error", {}).get("code") == "ok":
        print("[OK] TikTok token valid")
        return token

    print("[..] TikTok token expired, refreshing...")
    return _refresh_tiktok()


# === YouTube ===
# Access token: 1 hour. Refresh token: persistent (7-day expiry if app in Testing mode).

def _refresh_youtube():
    _load_env()
    resp = requests.post(
        "https://oauth2.googleapis.com/token",
        data={
            "client_id": os.getenv("YT_CLIENT_ID"),
            "client_secret": os.getenv("YT_CLIENT_SECRET"),
            "refresh_token": os.getenv("YT_REFRESH_TOKEN"),
            "grant_type": "refresh_token",
        },
    )
    data = resp.json()
    if "access_token" not in data:
        raise RuntimeError(f"YouTube refresh failed: {data}")

    _save_env("YT_ACCESS_TOKEN", data["access_token"])
    _save_env("YT_TOKEN_EXPIRY", datetime.now(timezone.utc).isoformat())
    print(f"[OK] YouTube token refreshed (expires in {data.get('expires_in', 3600)}s)")
    return data["access_token"]


def get_youtube_token():
    _load_env()
    token = os.getenv("YT_ACCESS_TOKEN")
    expiry_str = os.getenv("YT_TOKEN_EXPIRY", "")

    if token and expiry_str:
        try:
            expiry = datetime.fromisoformat(expiry_str)
            if expiry > datetime.now(timezone.utc):
                r = requests.get(
                    "https://www.googleapis.com/youtube/v3/channels?part=id&mine=true",
                    headers={"Authorization": f"Bearer {token}"},
                )
                if r.status_code == 200:
                    print("[OK] YouTube token valid")
                    return token
        except (ValueError, TypeError):
            pass

    if not os.getenv("YT_REFRESH_TOKEN"):
        raise RuntimeError("No YouTube refresh token. Run: python3 youtube/authen.py")

    print("[..] YouTube token expired, refreshing...")
    return _refresh_youtube()


def get_youtube_client():
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build

    _load_env()
    token = get_youtube_token()
    creds = Credentials(
        token=token,
        refresh_token=os.getenv("YT_REFRESH_TOKEN"),
        token_uri="https://oauth2.googleapis.com/token",
        client_id=os.getenv("YT_CLIENT_ID"),
        client_secret=os.getenv("YT_CLIENT_SECRET"),
    )
    return build("youtube", "v3", credentials=creds)


# === Facebook ===
# Page access token: NEVER expires.
# Only invalidated by: password change, permission removal, etc.

def _refresh_facebook():
    _load_env()
    resp = requests.get(
        "https://graph.facebook.com/v25.0/oauth/access_token",
        params={
            "grant_type": "fb_exchange_token",
            "client_id": os.getenv("FB_APP_ID"),
            "client_secret": os.getenv("FB_APP_SECRET"),
            "fb_exchange_token": os.getenv("FB_ACCESS_TOKEN"),
        },
    )
    data = resp.json()
    if "access_token" not in data:
        raise RuntimeError(f"Facebook refresh failed: {data}")

    _save_env("FB_ACCESS_TOKEN", data["access_token"])
    print(f"[OK] Facebook token refreshed")
    return data["access_token"]


def get_facebook_token():
    _load_env()
    token = os.getenv("FB_ACCESS_TOKEN")
    if not token:
        raise RuntimeError("No Facebook token. Run: python3 meta/authen.py")

    r = requests.get(
        "https://graph.facebook.com/v25.0/me",
        params={"access_token": token},
    )
    if r.status_code == 200:
        print("[OK] Facebook token valid")
        return token

    print("[..] Facebook token expired, refreshing...")
    return _refresh_facebook()


# === Instagram ===
# Uses same Meta Graph API. Token = FB page token (NEVER expires).

def _refresh_instagram():
    _load_env()
    resp = requests.get(
        "https://graph.facebook.com/v25.0/oauth/access_token",
        params={
            "grant_type": "fb_exchange_token",
            "client_id": os.getenv("FB_APP_ID"),
            "client_secret": os.getenv("FB_APP_SECRET"),
            "fb_exchange_token": os.getenv("IG_ACCESS_TOKEN"),
        },
    )
    data = resp.json()
    if "access_token" not in data:
        raise RuntimeError(f"Instagram refresh failed: {data}")

    _save_env("IG_ACCESS_TOKEN", data["access_token"])
    print("[OK] Instagram token refreshed")
    return data["access_token"]


def get_instagram_token():
    _load_env()
    token = os.getenv("IG_ACCESS_TOKEN")
    if not token:
        raise RuntimeError("No Instagram token. Run: python3 meta/authen.py")

    ig_user_id = os.getenv("IG_USER_ID")
    if not ig_user_id:
        raise RuntimeError("No IG_USER_ID. Run: python3 meta/authen.py")

    r = requests.get(
        f"https://graph.facebook.com/v25.0/{ig_user_id}",
        params={"fields": "username", "access_token": token},
    )
    if r.status_code == 200:
        print("[OK] Instagram token valid")
        return token

    print("[..] Instagram token expired, refreshing...")
    return _refresh_instagram()


# === Status check ===

def check_all():
    _load_env()
    print("=" * 50)
    print("  TOKEN STATUS")
    print("=" * 50)

    has = lambda k: "[OK]" if os.getenv(k) else "[--]"

    print(f"\n  TikTok:")
    print(f"    Access Token:  {has('TIKTOK_ACCESS_TOKEN')}")
    print(f"    Refresh Token: {has('TIKTOK_REFRESH_TOKEN')}")

    print(f"\n  YouTube:")
    print(f"    Access Token:  {has('YT_ACCESS_TOKEN')}")
    print(f"    Refresh Token: {has('YT_REFRESH_TOKEN')}")
    print(f"    Expiry:        {os.getenv('YT_TOKEN_EXPIRY', 'N/A')}")

    print(f"\n  Facebook:")
    print(f"    Access Token:  {has('FB_ACCESS_TOKEN')}")
    print(f"    Page ID:       {os.getenv('FB_PAGE_ID', 'N/A')}")

    print(f"\n  Instagram:")
    print(f"    Access Token:  {has('IG_ACCESS_TOKEN')}")
    print(f"    IG User ID:    {os.getenv('IG_USER_ID', 'N/A')}")

    print("\n" + "=" * 50)


if __name__ == "__main__":
    check_all()
