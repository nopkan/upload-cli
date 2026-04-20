"""
Meta Upload CLI -- upload to Facebook, Instagram, or both.

Usage:
  python3 meta/upload.py --path photo.jpg --caption "My post" --platform facebook
  python3 meta/upload.py --path video.mov --caption "My Reel" --platform instagram
  python3 meta/upload.py --path video.mov --caption "My Reel" --platform both

Platforms:
  facebook  -- post to FB Page only
  instagram -- post to IG only (images go via FB CDN, videos via resumable upload)
  both      -- post to both FB Page and IG
"""

import argparse
import os
import sys
import time
import requests
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
from token_manager import get_facebook_token, get_instagram_token
from dotenv import load_dotenv

ENV_FILE = Path(__file__).parent.parent / ".env"
load_dotenv(ENV_FILE, override=True)

IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".gif", ".bmp", ".webp"}
VIDEO_EXTS = {".mp4", ".mov", ".avi", ".mkv", ".m4v", ".wmv"}

API = "https://graph.facebook.com/v25.0"


# --- Facebook -------------------------------------------------

def fb_upload_image(access_token, page_id, file_path, caption, published=True):
    with open(file_path, "rb") as f:
        r = requests.post(
            f"{API}/{page_id}/photos",
            params={"access_token": access_token},
            data={"message": caption, "published": str(published).lower()},
            files={"source": (os.path.basename(file_path), f)},
        )
    data = r.json()
    if "id" not in data:
        print(f"[FAIL] Facebook upload failed: {data}")
        sys.exit(1)
    if published:
        print(f"[OK] Facebook photo posted (ID: {data['id']})")
    else:
        print(f"[OK] Uploaded to FB CDN (unpublished, ID: {data['id']})")
    return data["id"]


def fb_upload_reel(access_token, page_id, file_path, caption):
    video_size = os.path.getsize(file_path)
    print(f"[..] Facebook: uploading reel ({video_size / 1024 / 1024:.2f} MB)...")

    resp = requests.post(
        f"{API}/{page_id}/video_reels",
        params={"upload_phase": "start", "access_token": access_token},
    )
    data = resp.json()
    if "video_id" not in data:
        print(f"[FAIL] Init failed: {data}")
        sys.exit(1)
    video_id = data["video_id"]

    with open(file_path, "rb") as f:
        upload_resp = requests.post(
            f"https://rupload.facebook.com/video-upload/v25.0/{video_id}",
            headers={
                "Authorization": f"OAuth {access_token}",
                "offset": "0",
                "file_size": str(video_size),
            },
            data=f,
        )
    if upload_resp.status_code != 200:
        print(f"[FAIL] Upload failed: {upload_resp.text}")
        sys.exit(1)

    pub_resp = requests.post(
        f"{API}/{page_id}/video_reels",
        params={
            "upload_phase": "finish",
            "video_id": video_id,
            "video_state": "PUBLISHED",
            "description": caption,
            "access_token": access_token,
        },
    )
    if pub_resp.json().get("success"):
        print(f"[OK] Facebook reel published (ID: {video_id})")
        print(f"     https://www.facebook.com/reel/{video_id}")
    else:
        print(f"[FAIL] Publish failed: {pub_resp.json()}")
        sys.exit(1)
    return video_id


def fb_get_image_url(access_token, photo_id):
    r = requests.get(
        f"{API}/{photo_id}",
        params={"fields": "images", "access_token": access_token},
    )
    images = r.json().get("images", [])
    if not images:
        print("[FAIL] Could not get image URL from Facebook")
        sys.exit(1)
    return images[0]["source"]


def fb_delete_media(access_token, media_id):
    r = requests.delete(
        f"{API}/{media_id}",
        params={"access_token": access_token},
    )
    if r.json().get("success"):
        print(f"[OK] Cleaned up FB temp media (ID: {media_id})")
    else:
        print(f"[WARN] Could not delete temp media: {r.json()}")


# --- Instagram ------------------------------------------------

def ig_upload_image(access_token, ig_user_id, image_url, caption):
    print("[..] Instagram: creating image container...")
    r = requests.post(
        f"{API}/{ig_user_id}/media",
        params={
            "image_url": image_url,
            "caption": caption,
            "access_token": access_token,
        },
    )
    data = r.json()
    if "id" not in data:
        print(f"[FAIL] Container failed: {data}")
        sys.exit(1)
    _ig_publish(access_token, ig_user_id, data["id"], is_video=False)


def ig_upload_reel(access_token, ig_user_id, file_path, caption):
    print("[..] Instagram: creating reel container (resumable)...")
    r = requests.post(
        f"{API}/{ig_user_id}/media",
        params={
            "media_type": "REELS",
            "upload_type": "resumable",
            "caption": caption,
            "share_to_feed": "true",
            "access_token": access_token,
        },
    )
    data = r.json()
    if "id" not in data:
        print(f"[FAIL] Container failed: {data}")
        sys.exit(1)

    container_id = data["id"]
    file_size = os.path.getsize(file_path)
    print(f"[..] Uploading video ({file_size / 1024 / 1024:.2f} MB)...")
    with open(file_path, "rb") as f:
        upload_resp = requests.post(
            f"https://rupload.facebook.com/ig-api-upload/v25.0/{container_id}",
            headers={
                "Authorization": f"OAuth {access_token}",
                "offset": "0",
                "file_size": str(file_size),
            },
            data=f,
        )
    if upload_resp.status_code != 200:
        print(f"[FAIL] Upload failed ({upload_resp.status_code}): {upload_resp.text[:500]}")
        sys.exit(1)
    print("[OK] Upload complete")
    _ig_publish(access_token, ig_user_id, container_id, is_video=True)


def _ig_publish(access_token, ig_user_id, container_id, is_video=False):
    if is_video:
        print("[..] Waiting for video processing...")
        for attempt in range(30):
            sr = requests.get(
                f"{API}/{container_id}",
                params={"fields": "status_code", "access_token": access_token},
            )
            status = sr.json().get("status_code", "UNKNOWN")
            if status == "FINISHED":
                print(f"[OK] Processed (attempt {attempt + 1})")
                break
            elif status == "ERROR":
                print(f"[FAIL] Processing failed: {sr.json()}")
                sys.exit(1)
            print(f"     Status: {status} ({attempt + 1}/30)")
            time.sleep(5)
        else:
            print("[FAIL] Timeout waiting for processing")
            sys.exit(1)

    r = requests.post(
        f"{API}/{ig_user_id}/media_publish",
        params={"creation_id": container_id, "access_token": access_token},
    )
    data = r.json()
    if "id" not in data:
        print(f"[FAIL] Publish failed: {data}")
        sys.exit(1)

    r2 = requests.get(
        f"{API}/{data['id']}",
        params={"fields": "permalink", "access_token": access_token},
    )
    permalink = r2.json().get("permalink", "N/A")
    print(f"[OK] Instagram posted: {permalink}")


# --- Main -----------------------------------------------------

def main():
    parser = argparse.ArgumentParser(description="Upload to Facebook, Instagram, or both")
    parser.add_argument("--path", required=True, help="Path to image or video file")
    parser.add_argument("--caption", default="", help="Post caption")
    parser.add_argument("--platform", required=True, choices=["facebook", "instagram", "both"])
    args = parser.parse_args()

    file_path = os.path.abspath(args.path)
    if not os.path.exists(file_path):
        print(f"[FAIL] File not found: {file_path}")
        sys.exit(1)

    ext = Path(file_path).suffix.lower()
    is_image = ext in IMAGE_EXTS
    is_video = ext in VIDEO_EXTS
    if not is_image and not is_video:
        print(f"[FAIL] Unsupported file type: {ext}")
        sys.exit(1)

    fb_token = get_facebook_token()
    page_id = os.getenv("FB_PAGE_ID")
    if not page_id:
        print("[FAIL] FB_PAGE_ID not set. Run: python3 meta/authen.py")
        sys.exit(1)

    print(f"\n{'='*50}")
    print(f"  File:     {os.path.basename(file_path)}")
    print(f"  Type:     {'Image' if is_image else 'Video'}")
    print(f"  Caption:  {args.caption}")
    print(f"  Platform: {args.platform}")
    print(f"{'='*50}")

    if args.platform == "facebook":
        if is_image:
            fb_upload_image(fb_token, page_id, file_path, args.caption)
        else:
            fb_upload_reel(fb_token, page_id, file_path, args.caption)

    elif args.platform == "instagram":
        ig_token = get_instagram_token()
        ig_user_id = os.getenv("IG_USER_ID")
        if not ig_user_id:
            print("[FAIL] IG_USER_ID not set. Run: python3 meta/authen.py")
            sys.exit(1)
        if is_image:
            photo_id = fb_upload_image(fb_token, page_id, file_path, args.caption, published=False)
            image_url = fb_get_image_url(fb_token, photo_id)
            ig_upload_image(ig_token, ig_user_id, image_url, args.caption)
            fb_delete_media(fb_token, photo_id)
        else:
            ig_upload_reel(ig_token, ig_user_id, file_path, args.caption)

    elif args.platform == "both":
        ig_token = get_instagram_token()
        ig_user_id = os.getenv("IG_USER_ID")
        if not ig_user_id:
            print("[FAIL] IG_USER_ID not set. Run: python3 meta/authen.py")
            sys.exit(1)
        if is_image:
            photo_id = fb_upload_image(fb_token, page_id, file_path, args.caption, published=True)
            image_url = fb_get_image_url(fb_token, photo_id)
            ig_upload_image(ig_token, ig_user_id, image_url, args.caption)
        else:
            fb_upload_reel(fb_token, page_id, file_path, args.caption)
            ig_upload_reel(ig_token, ig_user_id, file_path, args.caption)

    print(f"\n{'='*50}")
    print("  Done!")
    print(f"{'='*50}")


if __name__ == "__main__":
    main()
