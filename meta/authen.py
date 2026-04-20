"""
Meta OAuth Authentication (Facebook + Instagram).
Run once to get Page access token + Instagram credentials saved to .env.

Prerequisites:
  - Facebook App created at https://developers.facebook.com/
  - FB_APP_ID and FB_APP_SECRET set in .env
  - For Instagram: IG Business/Creator account linked to a Facebook Page

Usage: python3 meta/authen.py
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

APP_ID = os.getenv("FB_APP_ID")
APP_SECRET = os.getenv("FB_APP_SECRET")
REDIRECT_URI = "https://www.actracia.com/callback"

if not APP_ID or not APP_SECRET:
    print("[FAIL] Set FB_APP_ID and FB_APP_SECRET in .env first")
    sys.exit(1)

API = "https://graph.facebook.com/v25.0"

SCOPES = ",".join([
    "pages_manage_posts",
    "pages_read_engagement",
    "pages_show_list",
    "publish_video",
    "business_management",
    "instagram_basic",
    "instagram_content_publish",
])


def get_auth_url():
    params = {
        "client_id": APP_ID,
        "redirect_uri": REDIRECT_URI,
        "scope": SCOPES,
        "response_type": "code",
        "state": "meta_auth",
    }
    url = "https://www.facebook.com/v25.0/dialog/oauth?" + urllib.parse.urlencode(params)
    print(f"\nOpen this URL and authorize:\n\n{url}\n")
    webbrowser.open(url)
    return url


def get_long_lived_token(code):
    resp = requests.get(
        f"{API}/oauth/access_token",
        params={
            "client_id": APP_ID,
            "client_secret": APP_SECRET,
            "redirect_uri": REDIRECT_URI,
            "code": code,
        },
    )
    data = resp.json()
    if "access_token" not in data:
        print(f"[FAIL] Code exchange failed: {data}")
        sys.exit(1)
    print("[OK] Got short-lived user token")

    resp2 = requests.get(
        f"{API}/oauth/access_token",
        params={
            "grant_type": "fb_exchange_token",
            "client_id": APP_ID,
            "client_secret": APP_SECRET,
            "fb_exchange_token": data["access_token"],
        },
    )
    data2 = resp2.json()
    if "access_token" not in data2:
        print(f"[FAIL] Long-lived exchange failed: {data2}")
        sys.exit(1)
    print(f"[OK] Got long-lived user token (expires in {data2.get('expires_in', '?')}s)")
    return data2["access_token"]


def get_all_pages(long_token):
    resp = requests.get(
        f"{API}/me/accounts",
        params={"access_token": long_token, "limit": 100},
    )
    pages = resp.json().get("data", [])
    page_ids = {p["id"] for p in pages}

    resp_biz = requests.get(
        f"{API}/me/businesses",
        params={"access_token": long_token},
    )
    for biz in resp_biz.json().get("data", []):
        resp_bp = requests.get(
            f"{API}/{biz['id']}/owned_pages",
            params={"access_token": long_token, "limit": 100},
        )
        for bp in resp_bp.json().get("data", []):
            if bp["id"] not in page_ids:
                resp_pt = requests.get(
                    f"{API}/{bp['id']}",
                    params={"access_token": long_token, "fields": "id,name,access_token"},
                )
                pt = resp_pt.json()
                if "access_token" in pt:
                    pages.append(pt)
                    page_ids.add(bp["id"])

    return pages


def pick_page(pages):
    if not pages:
        print("[FAIL] No Facebook Pages found.")
        sys.exit(1)
    if len(pages) == 1:
        return pages[0]

    print("\nYour Pages:")
    for i, p in enumerate(pages):
        print(f"  [{i + 1}] {p['name']} (ID: {p['id']})")
    choice = int(input("\nSelect page number: ")) - 1
    return pages[choice]


def find_instagram(page):
    r = requests.get(
        f"{API}/{page['id']}",
        params={
            "fields": "instagram_business_account",
            "access_token": page["access_token"],
        },
    )
    data = r.json()
    if "instagram_business_account" not in data:
        return None

    ig_id = data["instagram_business_account"]["id"]
    r2 = requests.get(
        f"{API}/{ig_id}",
        params={"fields": "username", "access_token": page["access_token"]},
    )
    return {"ig_user_id": ig_id, "username": r2.json().get("username", "unknown")}


def authenticate(code):
    long_token = get_long_lived_token(code)
    pages = get_all_pages(long_token)
    page = pick_page(pages)

    page_token = page["access_token"]
    page_id = page["id"]

    set_key(str(ENV_FILE), "FB_ACCESS_TOKEN", page_token)
    set_key(str(ENV_FILE), "FB_PAGE_ID", page_id)

    print(f"\n[OK] Facebook authenticated!")
    print(f"     Page:    {page['name']}")
    print(f"     Page ID: {page_id}")
    print(f"     Token:   {page_token[:30]}...")

    ig = find_instagram(page)
    if ig:
        set_key(str(ENV_FILE), "IG_ACCESS_TOKEN", page_token)
        set_key(str(ENV_FILE), "IG_USER_ID", ig["ig_user_id"])
        print(f"\n[OK] Instagram authenticated!")
        print(f"     Username:   @{ig['username']}")
        print(f"     IG User ID: {ig['ig_user_id']}")
    else:
        print(f"\n[WARN] No Instagram Business account linked to this page.")
        print(f"       Link one in Instagram app -> Settings -> Linked Facebook Page")

    print("\n     Tokens saved to .env")


if __name__ == "__main__":
    get_auth_url()
    print("After authorizing, you'll be redirected. Copy the 'code' parameter from the URL.\n")
    code = input("Paste the authorization code here: ").strip()
    if code:
        authenticate(code)
    else:
        print("No code provided.")
