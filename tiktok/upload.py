"""
TikTok Video Upload CLI.

Usage:
  python3 tiktok/upload.py --path video.mov
  python3 tiktok/upload.py --path video.mov --title "My Video #fyp" --privacy PUBLIC_TO_EVERYONE

Options:
  --path        Video file path (required)
  --title       Video title/caption (default: "")
  --privacy     SELF_ONLY | MUTUAL_FOLLOW_FRIENDS | FOLLOWER_OF_CREATOR | PUBLIC_TO_EVERYONE
  --cover-time  Cover image timestamp in ms (default: 2000)
  --no-comment  Disable comments
"""

import argparse
import json
import os
import sys
import time
import requests
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
from token_manager import get_tiktok_token


def upload(args):
    access_token = get_tiktok_token()

    video_path = os.path.abspath(args.path)
    if not os.path.exists(video_path):
        print(f"[FAIL] File not found: {video_path}")
        sys.exit(1)

    video_size = os.path.getsize(video_path)
    print(f"\nVideo: {video_path}")
    print(f"  Size:    {video_size / 1024 / 1024:.2f} MB")
    print(f"  Title:   {args.title}")
    print(f"  Privacy: {args.privacy}")

    headers = {
        "Authorization": f"Bearer {access_token}",
        "Content-Type": "application/json; charset=UTF-8",
    }
    payload = {
        "post_info": {
            "title": args.title,
            "privacy_level": args.privacy,
            "disable_comment": args.no_comment,
            "ai_generated_content": False,
            "video_cover_timestamp_ms": args.cover_time,
        },
        "source_info": {
            "source": "FILE_UPLOAD",
            "video_size": video_size,
            "chunk_size": video_size,
            "total_chunk_count": 1,
        },
    }

    print("\n[..] Step 1: Initializing upload...")
    resp = requests.post(
        "https://open.tiktokapis.com/v2/post/publish/video/init/",
        headers=headers,
        data=json.dumps(payload),
    )
    init_data = resp.json()
    if init_data.get("error", {}).get("code") != "ok":
        print(f"[FAIL] Init failed: {init_data}")
        sys.exit(1)

    upload_url = init_data["data"]["upload_url"]
    publish_id = init_data["data"]["publish_id"]
    print(f"     Publish ID: {publish_id}")

    print("[..] Step 2: Uploading video...")
    ext = os.path.splitext(video_path)[1].lower()
    content_types = {".mov": "video/quicktime", ".mp4": "video/mp4", ".webm": "video/webm"}
    content_type = content_types.get(ext, "video/mp4")

    with open(video_path, "rb") as f:
        upload_resp = requests.put(
            upload_url,
            headers={
                "Content-Type": content_type,
                "Content-Length": str(video_size),
                "Content-Range": f"bytes 0-{video_size - 1}/{video_size}",
            },
            data=f,
        )
    if upload_resp.status_code not in [200, 201]:
        print(f"[FAIL] Upload failed (HTTP {upload_resp.status_code}): {upload_resp.text}")
        sys.exit(1)
    print("[OK] Upload complete")

    print("[..] Step 3: Checking publish status...")
    for attempt in range(10):
        time.sleep(5)
        status_resp = requests.post(
            "https://open.tiktokapis.com/v2/post/publish/status/fetch/",
            headers=headers,
            data=json.dumps({"publish_id": publish_id}),
        )
        status_data = status_resp.json()
        pub_status = status_data.get("data", {}).get("status", "PROCESSING")
        print(f"     [{attempt + 1}/10] Status: {pub_status}")

        if pub_status == "PUBLISH_COMPLETE":
            print("\n[OK] Video published successfully!")
            return
        elif pub_status.startswith("FAILED"):
            print(f"\n[FAIL] Publish failed: {status_data}")
            sys.exit(1)

    print("\n[WARN] Still processing. Check TikTok app later.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Upload video to TikTok")
    parser.add_argument("--path", required=True, help="Video file path")
    parser.add_argument("--title", default="", help="Video title/caption with hashtags")
    parser.add_argument(
        "--privacy",
        default="SELF_ONLY",
        choices=["SELF_ONLY", "MUTUAL_FOLLOW_FRIENDS", "FOLLOWER_OF_CREATOR", "PUBLIC_TO_EVERYONE"],
        help="Privacy level (default: SELF_ONLY)",
    )
    parser.add_argument("--cover-time", type=int, default=2000, help="Cover timestamp in ms (default: 2000)")
    parser.add_argument("--no-comment", action="store_true", help="Disable comments")
    args = parser.parse_args()
    upload(args)
