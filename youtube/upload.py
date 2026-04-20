"""
YouTube Shorts Upload CLI.

Usage:
  python3 youtube/upload.py --path video.mov
  python3 youtube/upload.py --path video.mov --title "Demo #Shorts" --privacy public

Options:
  --path         Video file path (required)
  --title        Video title -- include #Shorts (default: "My Short #Shorts")
  --description  Video description (default: "")
  --privacy      public | private | unlisted (default: private)
  --tags         Comma-separated tags (default: "Shorts")
  --category     YouTube category ID (default: 22 = People & Blogs)
"""

import argparse
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
from token_manager import get_youtube_client


def upload(args):
    youtube = get_youtube_client()

    video_path = os.path.abspath(args.path)
    if not os.path.exists(video_path):
        print(f"[FAIL] File not found: {video_path}")
        sys.exit(1)

    tags = [t.strip() for t in args.tags.split(",") if t.strip()]

    print(f"\nVideo: {video_path}")
    print(f"  Size:    {os.path.getsize(video_path) / 1024 / 1024:.2f} MB")
    print(f"  Title:   {args.title}")
    print(f"  Privacy: {args.privacy}")
    print(f"  Tags:    {tags}")

    from googleapiclient.http import MediaFileUpload

    body = {
        "snippet": {
            "title": args.title,
            "description": args.description,
            "tags": tags,
            "categoryId": str(args.category),
        },
        "status": {
            "privacyStatus": args.privacy,
            "selfDeclaredMadeForKids": False,
        },
    }

    media = MediaFileUpload(video_path, chunksize=10 * 1024 * 1024, resumable=True)
    insert_request = youtube.videos().insert(
        part=",".join(body.keys()),
        body=body,
        media_body=media,
    )

    print("\n[..] Uploading...")
    response = None
    while response is None:
        status, response = insert_request.next_chunk()
        if status:
            print(f"     Progress: {int(status.progress() * 100)}%")

    if "id" in response:
        video_id = response["id"]
        print(f"\n[OK] Upload complete!")
        print(f"     Video ID: {video_id}")
        print(f"     URL:      https://youtube.com/shorts/{video_id}")
        print(f"     Studio:   https://studio.youtube.com/video/{video_id}/edit")
    else:
        print(f"\n[FAIL] Upload failed: {response}")
        sys.exit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Upload video to YouTube Shorts")
    parser.add_argument("--path", required=True, help="Video file path")
    parser.add_argument("--title", default="My Short #Shorts", help="Video title (include #Shorts)")
    parser.add_argument("--description", default="", help="Video description")
    parser.add_argument(
        "--privacy",
        default="private",
        choices=["public", "private", "unlisted"],
        help="Privacy (default: private)",
    )
    parser.add_argument("--tags", default="Shorts", help="Comma-separated tags (default: Shorts)")
    parser.add_argument("--category", type=int, default=22, help="Category ID (default: 22)")
    args = parser.parse_args()
    upload(args)
