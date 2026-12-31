"""Upload a rendered Short MP4 to YouTube Shorts via YouTube Data API v3 (zero extra deps).

Uses OAuth2 refresh token + Resumable Upload protocol so it runs cleanly in GitHub Actions.
Reads metadata from output/<run_id>_meta.json (title, description, hashtags, keywords, pinned_comment),
uploads the MP4, logs the published https://youtube.com/shorts/<id> URL into tracker.json/csv/md,
and optionally posts the pinned comment if youtube.force-ssl scope is enabled.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from tracker import load_entries, upsert_entry

OUTPUT_DIR = ROOT / "output"
TOKEN_URL = "https://oauth2.googleapis.com/token"
UPLOAD_INIT_URL = "https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status"
COMMENT_URL = "https://www.googleapis.com/youtube/v3/commentThreads?part=snippet"

CATEGORY_MAP = {
    "tech": "28",          # Science & Technology
    "ai": "28",            # Science & Technology
    "database": "28",      # Science & Technology
    "software": "28",      # Science & Technology
    "data": "28",          # Science & Technology
    "ml": "28",            # Science & Technology
    "fabric": "28",        # Science & Technology
    "databricks": "28",    # Science & Technology
    "cloud": "28",         # Science & Technology
    "architecture": "28",  # Science & Technology
    "emerging": "28",      # Science & Technology
    "science": "28",       # Science & Technology
    "space": "28",         # Science & Technology
    "history": "27",       # Education
    "mystery": "27",       # Education
}

CHUNK_SIZE = 8 * 1024 * 1024  # 8 MB (multiple of 256 KB per YouTube resumable spec)


def exchange_refresh_token(client_id: str, client_secret: str, refresh_token: str) -> str:
    data = urllib.parse.urlencode({
        "client_id": client_id,
        "client_secret": client_secret,
        "refresh_token": refresh_token,
        "grant_type": "refresh_token",
    }).encode("utf-8")
    req = urllib.request.Request(
        TOKEN_URL,
        data=data,
        headers={"Content-Type": "application/x-www-form-urlencoded"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")[:400]
        raise RuntimeError(f"OAuth token exchange failed ({exc.code}): {body}") from exc
    token = payload.get("access_token")
    if not token:
        raise RuntimeError(f"No access_token in OAuth response: {payload}")
    return token


def fit_tags(keywords: list[str], hashtags: list[str], max_total_chars: int = 460) -> list[str]:
    seen: set[str] = set()
    tags: list[str] = []
    total = 0
    raw = list(keywords) + [h.lstrip("#") for h in hashtags]
    for item in raw:
        t = str(item).strip().replace(",", "")
        if not t or len(t) > 60:
            continue
        key = t.lower()
        if key in seen:
            continue
        if total + len(t) + 1 > max_total_chars:
            break
        seen.add(key)
        tags.append(t)
        total += len(t) + 1
    return tags


def build_video_metadata(meta: dict, privacy: str) -> dict:
    title = str(meta.get("title", "Daily Hinglish Tech Explainer")).strip()
    if "#shorts" not in title.lower():
        if len(title) + 8 <= 100:
            title = f"{title} #shorts"
    title = title[:100]

    desc = str(meta.get("description", "")).strip()
    hashtags = [str(h).strip() for h in (meta.get("hashtags") or []) if str(h).strip()]
    if hashtags:
        ht_line = " ".join(hashtags)
        if "#shorts" not in ht_line.lower():
            ht_line = f"#shorts {ht_line}"
        desc = f"{desc}\n\n{ht_line}".strip()
    desc = desc[:4900]

    tags = fit_tags(meta.get("keywords") or [], hashtags)
    cat_key = str(meta.get("category", "tech")).lower()
    category_id = CATEGORY_MAP.get(cat_key, "28")

    return {
        "snippet": {
            "title": title,
            "description": desc,
            "tags": tags,
            "categoryId": category_id,
            "defaultLanguage": "hi",
            "defaultAudioLanguage": "hi",
        },
        "status": {
            "privacyStatus": privacy,
            "selfDeclaredMadeForKids": False,
            "embeddable": True,
            "publicStatsViewable": True,
        },
    }


def upload_resumable(access_token: str, video_path: Path, body: dict) -> dict:
    file_size = video_path.stat().st_size
    init_bytes = json.dumps(body).encode("utf-8")
    init_req = urllib.request.Request(
        UPLOAD_INIT_URL,
        data=init_bytes,
        headers={
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json; charset=UTF-8",
            "X-Upload-Content-Length": str(file_size),
            "X-Upload-Content-Type": "video/mp4",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(init_req, timeout=60) as resp:
            upload_url = resp.headers.get("Location")
    except urllib.error.HTTPError as exc:
        err = exc.read().decode("utf-8", errors="replace")[:500]
        raise RuntimeError(f"YouTube upload init failed ({exc.code}): {err}") from exc

    if not upload_url:
        raise RuntimeError("YouTube did not return a resumable upload Location header.")

    print(f"Uploading {video_path.name} ({file_size / (1024 * 1024):.2f} MB)...")
    offset = 0
    with open(video_path, "rb") as f:
        while offset < file_size:
            chunk = f.read(CHUNK_SIZE)
            if not chunk:
                break
            end = offset + len(chunk) - 1
            headers = {
                "Authorization": f"Bearer {access_token}",
                "Content-Length": str(len(chunk)),
                "Content-Type": "video/mp4",
                "Content-Range": f"bytes {offset}-{end}/{file_size}",
            }
            req = urllib.request.Request(upload_url, data=chunk, headers=headers, method="PUT")
            try:
                with urllib.request.urlopen(req, timeout=180) as resp:
                    if resp.status in (200, 201):
                        result = json.loads(resp.read().decode("utf-8"))
                        print(f"Upload complete! Video ID: {result.get('id')}")
                        return result
            except urllib.error.HTTPError as exc:
                if exc.code == 308:
                    rng = exc.headers.get("Range", "")
                    if "-" in rng:
                        offset = int(rng.split("-")[-1]) + 1
                    else:
                        offset = end + 1
                    pct = min(100.0, (offset / file_size) * 100.0)
                    print(f"  uploaded {pct:.0f}% ({offset / (1024 * 1024):.1f} MB)")
                    continue
                err = exc.read().decode("utf-8", errors="replace")[:500]
                raise RuntimeError(f"YouTube chunk upload failed ({exc.code}): {err}") from exc
            offset = end + 1

    raise RuntimeError("YouTube upload finished without returning video resource JSON.")


def post_top_comment(access_token: str, video_id: str, comment_text: str) -> bool:
    payload = {
        "snippet": {
            "videoId": video_id,
            "topLevelComment": {
                "snippet": {
                    "textOriginal": comment_text,
                }
            },
        }
    }
    req = urllib.request.Request(
        COMMENT_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return resp.status in (200, 201)
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")[:300]
        print(f"WARN: Could not post first comment ({exc.code}): {body}")
        return False


def find_latest_meta() -> Path:
    metas = sorted(OUTPUT_DIR.glob("*_meta.json"), key=lambda p: p.stat().st_mtime, reverse=True)
    if not metas:
        raise FileNotFoundError(f"No *_meta.json found in {OUTPUT_DIR}")
    return metas[0]


def main() -> None:
    parser = argparse.ArgumentParser(description="Upload a rendered Short to YouTube Shorts.")
    parser.add_argument("--meta", type=Path, help="Path to *_meta.json (defaults to newest in output/).")
    parser.add_argument("--video", type=Path, help="Optional override path to MP4 file.")
    parser.add_argument(
        "--privacy",
        choices=["public", "unlisted", "private"],
        default=os.environ.get("YOUTUBE_PRIVACY", "public").strip() or "public",
        help="YouTube privacy status (default: public).",
    )
    parser.add_argument(
        "--post-comment",
        action="store_true",
        help="Post pinned_comment as first comment (requires youtube.force-ssl OAuth scope).",
    )
    parser.add_argument("--dry-run", action="store_true", help="Print payload without uploading.")
    args = parser.parse_args()

    meta_path = args.meta.resolve() if args.meta else find_latest_meta()
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    run_id = meta_path.name.replace("_meta.json", "")
    video_path = args.video.resolve() if args.video else Path(meta.get("video_path", ""))
    if not video_path.exists():
        candidate = OUTPUT_DIR / f"{run_id}.mp4"
        if candidate.exists():
            video_path = candidate
        else:
            print(f"ERROR: Video file not found: {video_path}", file=sys.stderr)
            sys.exit(1)

    body = build_video_metadata(meta, privacy=args.privacy)
    if args.dry_run:
        print(f"DRY RUN — Run ID: {run_id}")
        print(f"Video:   {video_path} ({video_path.stat().st_size / (1024 * 1024):.2f} MB)")
        print(json.dumps(body, indent=2, ensure_ascii=False))
        return

    client_id = os.environ.get("YOUTUBE_CLIENT_ID", "").strip()
    client_secret = os.environ.get("YOUTUBE_CLIENT_SECRET", "").strip()
    refresh_token = os.environ.get("YOUTUBE_REFRESH_TOKEN", "").strip()
    missing = [
        name for name, val in (
            ("YOUTUBE_CLIENT_ID", client_id),
            ("YOUTUBE_CLIENT_SECRET", client_secret),
            ("YOUTUBE_REFRESH_TOKEN", refresh_token),
        ) if not val
    ]
    if missing:
        print(f"ERROR: Missing YouTube OAuth env vars: {', '.join(missing)}", file=sys.stderr)
        sys.exit(1)

    access_token = exchange_refresh_token(client_id, client_secret, refresh_token)
    result = upload_resumable(access_token, video_path, body)
    video_id = result["id"]
    shorts_url = f"https://youtube.com/shorts/{video_id}"
    print(f"Published URL: {shorts_url} (privacy={args.privacy})")

    pinned = str(meta.get("pinned_comment", "")).strip()
    if args.post_comment and pinned:
        if post_top_comment(access_token, video_id, pinned):
            print("First comment posted (pin it in YouTube Studio if desired).")

    # Update tracker cleanly with uploaded status and Shorts URL
    existing = next((e for e in load_entries() if e.get("id") == run_id), None)
    entry = dict(existing) if existing else {
        "id": run_id,
        "date": run_id[:10],
        "episode": meta.get("episode_tag", "DAILY FACT"),
        "title": meta.get("title", run_id),
        "category": meta.get("category", "science"),
        "duration_sec": round(float(meta.get("duration_sec", 0)), 2),
        "size_mb": round(video_path.stat().st_size / (1024 * 1024), 2),
        "tts_engine": meta.get("tts_engine", "gemini"),
        "voice": meta.get("voice", ""),
        "video_path": str(video_path),
        "upload_kit_path": str(OUTPUT_DIR / f"{run_id}_UPLOAD_KIT.txt"),
        "srt_path": str(OUTPUT_DIR / f"{run_id}.srt"),
        "hashtags": " ".join(meta.get("hashtags", [])),
    }
    entry["status"] = "UPLOADED"
    entry["uploaded_url"] = shorts_url
    entry["error"] = ""
    upsert_entry(entry)
    print(f"Tracker updated: {run_id} -> UPLOADED ({shorts_url})")


if __name__ == "__main__":
    main()
