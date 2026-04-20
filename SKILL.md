# API Upload -- Multi-Platform Social Media Upload Tool

## Overview

A set of Python CLI scripts for uploading images and videos to **TikTok**, **YouTube Shorts**, **Facebook**, and **Instagram** from the command line. All OAuth tokens are stored in a single `.env` file and managed centrally with auto-refresh.

## Project Structure

```
API Upload/
  .env                        # All tokens and credentials (never commit)
  token_manager.py            # Centralized token validation and auto-refresh
  tiktok/
    authen.py                 # TikTok OAuth flow (run once)
    upload.py                 # Upload video to TikTok
  youtube/
    authen.py                 # YouTube OAuth flow (run once)
    client_secrets.json       # Google Cloud OAuth credentials (download manually)
    upload.py                 # Upload video to YouTube Shorts
  meta/
    authen.py                 # Facebook + Instagram OAuth flow (run once)
    upload.py                 # Upload image/video to Facebook, Instagram, or both
```

## Prerequisites

- Python 3.10+
- pip packages: `requests`, `python-dotenv`, `google-auth-oauthlib`, `google-api-python-client`

Install:
```bash
pip install requests python-dotenv google-auth-oauthlib google-api-python-client
```

## Environment Variables (.env)

All commands must be run from the project root directory (`API Upload/`).

### TikTok
| Key | Description |
|-----|-------------|
| `TIKTOK_CLIENT_KEY` | App key from TikTok Developer Portal |
| `TIKTOK_CLIENT_SECRET` | App secret from TikTok Developer Portal |
| `TIKTOK_ACCESS_TOKEN` | Auto-managed. Expires in 24h, auto-refreshed. |
| `TIKTOK_REFRESH_TOKEN` | Auto-managed. Valid 1 year, replaced on each refresh. |
| `TIKTOK_OPEN_ID` | Auto-managed. TikTok user ID. |

### YouTube
| Key | Description |
|-----|-------------|
| `YT_CLIENT_ID` | Auto-saved from client_secrets.json during auth |
| `YT_CLIENT_SECRET` | Auto-saved from client_secrets.json during auth |
| `YT_ACCESS_TOKEN` | Auto-managed. Expires in 1h, auto-refreshed. |
| `YT_REFRESH_TOKEN` | Auto-managed. Persistent (7-day expiry if app in Testing mode). |
| `YT_TOKEN_EXPIRY` | Auto-managed. ISO timestamp. |

### Facebook
| Key | Description |
|-----|-------------|
| `FB_APP_ID` | App ID from Meta Developer Portal |
| `FB_APP_SECRET` | App secret from Meta Developer Portal |
| `FB_ACCESS_TOKEN` | Auto-managed. Page token -- NEVER expires. |
| `FB_PAGE_ID` | Auto-saved during auth. Facebook Page ID. |

### Instagram
| Key | Description |
|-----|-------------|
| `IG_ACCESS_TOKEN` | Auto-managed. Same as FB page token -- NEVER expires. |
| `IG_USER_ID` | Auto-saved during auth. Instagram Business account ID. |

## Authentication (First-Time Setup)

Each platform requires a one-time OAuth flow. Run from project root.

### TikTok
```bash
python3 tiktok/authen.py
```
Opens browser for authorization. After redirect, paste the `code` parameter from the callback URL. Tokens are saved to `.env`.

### YouTube
Requires `youtube/client_secrets.json` downloaded from [Google Cloud Console](https://console.cloud.google.com/apis/credentials).
```bash
python3 youtube/authen.py
```
Opens browser for Google OAuth. Tokens are saved to `.env` automatically.

### Facebook + Instagram (Meta)
```bash
python3 meta/authen.py
```
Opens browser for Facebook OAuth. After redirect, the script expects you to call `authenticate(code)` with the code from the callback URL. It will:
1. Exchange code for long-lived token
2. List all pages (including business-owned)
3. Let you pick a page
4. Save FB page token and page ID
5. Auto-detect linked Instagram Business account and save IG credentials

**Important:** Instagram must be a Business or Creator account linked to the selected Facebook Page.

## Upload Commands

All commands run from project root. Tokens auto-refresh if expired.

### TikTok -- Video Only

```bash
# Basic upload (private by default)
python3 tiktok/upload.py --path /path/to/video.mov

# With title and public privacy
python3 tiktok/upload.py --path video.mov --title "My Video #fyp" --privacy PUBLIC_TO_EVERYONE

# All options
python3 tiktok/upload.py \
  --path video.mov \
  --title "My Video #fyp" \
  --privacy PUBLIC_TO_EVERYONE \
  --cover-time 3000 \
  --no-comment
```

| Argument | Required | Default | Description |
|----------|----------|---------|-------------|
| `--path` | Yes | -- | Video file path |
| `--title` | No | `""` | Caption with hashtags |
| `--privacy` | No | `SELF_ONLY` | `SELF_ONLY`, `MUTUAL_FOLLOW_FRIENDS`, `FOLLOWER_OF_CREATOR`, `PUBLIC_TO_EVERYONE` |
| `--cover-time` | No | `2000` | Cover image timestamp in milliseconds |
| `--no-comment` | No | `false` | Disable comments |

### YouTube Shorts -- Video Only

```bash
# Basic upload (private by default)
python3 youtube/upload.py --path /path/to/video.mov

# With title and public privacy
python3 youtube/upload.py --path video.mov --title "Demo #Shorts" --privacy public

# All options
python3 youtube/upload.py \
  --path video.mov \
  --title "My Short #Shorts" \
  --description "Check this out" \
  --privacy public \
  --tags "coding,tech,shorts" \
  --category 22
```

| Argument | Required | Default | Description |
|----------|----------|---------|-------------|
| `--path` | Yes | -- | Video file path |
| `--title` | No | `My Short #Shorts` | Title (include `#Shorts` for Shorts classification) |
| `--description` | No | `""` | Video description |
| `--privacy` | No | `private` | `public`, `private`, `unlisted` |
| `--tags` | No | `Shorts` | Comma-separated tags |
| `--category` | No | `22` | YouTube category ID (22 = People & Blogs) |

### Facebook / Instagram -- Image + Video

```bash
# Facebook only -- image
python3 meta/upload.py --path photo.jpg --caption "My post" --platform facebook

# Facebook only -- video (Reel)
python3 meta/upload.py --path video.mov --caption "My Reel" --platform facebook

# Instagram only -- image
python3 meta/upload.py --path photo.jpg --caption "My post" --platform instagram

# Instagram only -- video (Reel, direct upload)
python3 meta/upload.py --path video.mov --caption "My Reel" --platform instagram

# Both platforms at once
python3 meta/upload.py --path video.mov --caption "My Reel" --platform both
```

| Argument | Required | Default | Description |
|----------|----------|---------|-------------|
| `--path` | Yes | -- | Image or video file path |
| `--caption` | No | `""` | Post caption |
| `--platform` | Yes | -- | `facebook`, `instagram`, `both` |

#### Supported file types
- **Images:** .png, .jpg, .jpeg, .gif, .bmp, .webp
- **Videos:** .mp4, .mov, .avi, .mkv, .m4v, .wmv

#### How uploads work internally

| Platform | Image | Video |
|----------|-------|-------|
| Facebook | Direct binary upload to `/{page_id}/photos` | 3-step Reels API: init, upload to `rupload.facebook.com`, publish |
| Instagram | Upload to FB as unpublished -> get CDN URL -> create IG container -> publish -> delete temp FB media | Resumable upload: create container -> upload binary to `rupload.facebook.com/ig-api-upload` -> wait for processing -> publish |
| Both (image) | Publish to FB -> get CDN URL -> create IG container -> publish | -- |
| Both (video) | Publish Reel to FB + separate resumable upload to IG | -- |

**Note:** Instagram image uploads require a public URL. The tool handles this by uploading to Facebook as unpublished, getting the CDN URL, then cleaning up. Video uploads go directly to IG servers via resumable upload -- no URL workaround needed. IG handles transcoding (4K, any resolution) automatically.

## Token Manager

Check all token statuses:
```bash
python3 token_manager.py
```

The token manager is called automatically by every upload script. It:
1. Loads tokens from `.env`
2. Validates the token against the platform API
3. If expired, refreshes using the refresh token
4. Saves new tokens back to `.env`

### Token lifetimes
| Platform | Access Token | Refresh Token |
|----------|-------------|---------------|
| TikTok | 24 hours | 1 year (replaced on each refresh) |
| YouTube | 1 hour | Persistent (7 days if app in Testing mode) |
| Facebook | Never expires (page token) | N/A |
| Instagram | Never expires (same as FB page token) | N/A |

## Troubleshooting

### "Run authen.py first"
Tokens are missing from `.env`. Run the auth script for that platform.

### TikTok refresh fails
The refresh token (1-year lifetime) may have expired. Re-run `python3 tiktok/authen.py`.

### YouTube refresh fails with "invalid_grant"
If the Google Cloud app is in **Testing** mode, refresh tokens expire after 7 days of no use. Re-run `python3 youtube/authen.py`.

### Instagram image container fails
The IG API requires `image_url` (a public URL). The tool uses FB CDN as an intermediary. If this fails, check that the FB page token has `pages_manage_posts` permission.

### Instagram reel processing ERROR
Check that the video codec is supported (H.264 recommended). The resumable upload handles any resolution -- IG transcodes server-side.

### Facebook "No Pages found"
Ensure:
1. The FB app has `pages_manage_posts` and `business_management` permissions
2. Your user has admin access to the Page
3. For business-owned pages, your user is added to the Business Portfolio

### Meta callback URL
The OAuth redirect URI is `https://www.actracia.com/callback`. This must match the "Valid OAuth Redirect URIs" in the Facebook App settings under Facebook Login.
