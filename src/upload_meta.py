"""Upload rendered vertical Shorts MP4 to Instagram Reels and/or Facebook Page Reels via Meta Graph API.

Zero extra Python dependencies — uses urllib for graph.facebook.com JSON calls and streaming curl
for binary MP4 transfers to rupload.facebook.com (keeps tokens off argv/ps via stdin config).

Required env vars (only the platforms you enable are required):
  META_ACCESS_TOKEN   Long-lived / never-expiring Facebook Page Access Token
  IG_USER_ID          Instagram Business/Creator Account ID (for --instagram)
  FB_PAGE_ID          Facebook Page ID (for --facebook)

Optional env var:
  META_GRAPH_VERSION  Defaults to "v27.0" (override e.g. "v25.0" if needed)
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from tracker import load_entries, upsert_entry

OUTPUT_DIR = ROOT / "output"
DEFAULT_GRAPH_VER = "v27.0"
MAX_IG_RUPLOAD_MB = 30.0  # Keep rupload MP4 safely below Meta's intermittent >34 MB HTTP 400 issue


def graph_request(
    method: str,
    url: str,
    data: dict[str, str] | None = None,
    timeout: int = 60,
) -> dict:
    encoded = urllib.parse.urlencode(data).encode("utf-8") if data is not None else None
    req = urllib.request.Request(url, data=encoded, method=method)
    if encoded is not None:
        req.add_header("Content-Type", "application/x-www-form-urlencoded")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")[:600]
        raise RuntimeError(f"Meta Graph API {method} HTTP {exc.code}: {body}") from exc


def rupload_binary_curl(upload_url: str, token: str, video_path: Path) -> dict:
    """Stream raw MP4 bytes to rupload.facebook.com via curl, hiding token via stdin config."""
    file_size = video_path.stat().st_size
    # Pass URL + Authorization header via stdin (-K -) so token never appears in argv/ps
    cfg_lines = [
        f'url = "{upload_url}"',
        f'header = "Authorization: OAuth {token}"',
    ]
    stdin_cfg = "\n".join(cfg_lines) + "\n"
    cmd = [
        "curl", "-sS", "--http1.1", "--connect-timeout", "30", "--max-time", "300",
        "-X", "POST",
        "-K", "-",
        "-H", "offset: 0",
        "-H", f"file_size: {file_size}",
        "-H", "Content-Type: application/octet-stream",
        "--data-binary", f"@{video_path}",
    ]
    res = subprocess.run(cmd, input=stdin_cfg, capture_output=True, text=True, timeout=330)
    if res.returncode != 0:
        raise RuntimeError(f"rupload curl failed ({res.returncode}): {res.stderr.strip()[:400]}")
    txt = res.stdout.strip()
    if not txt:
        return {"success": True}
    try:
        data = json.loads(txt)
    except json.JSONDecodeError:
        raise RuntimeError(f"rupload returned non-JSON: {txt[:400]}")
    if data.get("debug_info") and not data.get("success", False):
        raise RuntimeError(f"rupload error: {json.dumps(data)[:500]}")
    if "error" in data:
        raise RuntimeError(f"rupload error: {json.dumps(data)[:500]}")
    return data


def maybe_prepare_ig_mp4(video_path: Path, duration_sec: float) -> tuple[Path, bool]:
    """Create a temporary ~24 MB H.264 copy ONLY if master > 30 MB (avoids Meta rupload 400s)."""
    size_mb = video_path.stat().st_size / (1024 * 1024)
    if size_mb <= MAX_IG_RUPLOAD_MB:
        return video_path, False

    print(f"Master MP4 is {size_mb:.1f} MB (> {MAX_IG_RUPLOAD_MB:.0f} MB); creating temp Instagram copy (~24 MB)...")
    dur = max(10.0, duration_sec)
    total_kbps = int((24 * 1024 * 8) / dur)
    v_kbps = max(1200, total_kbps - 160)
    fd, tmp_name = tempfile.mkstemp(prefix="ig_reel_", suffix=".mp4")
    os.close(fd)
    tmp_path = Path(tmp_name)
    subprocess.run(
        [
            "ffmpeg", "-y", "-loglevel", "error", "-i", str(video_path),
            "-c:v", "libx264", "-preset", "medium",
            "-b:v", f"{v_kbps}k", "-maxrate", f"{int(v_kbps * 1.15)}k", "-bufsize", f"{v_kbps * 2}k",
            "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart",
            str(tmp_path),
        ],
        check=True,
    )
    print(f"Temp Instagram copy ready: {tmp_path.stat().st_size / (1024 * 1024):.1f} MB (master untouched)")
    return tmp_path, True


def build_caption(meta: dict, max_len: int = 2100) -> str:
    title = str(meta.get("title", "")).strip()
    desc = str(meta.get("description", "")).strip()
    hashtags = " ".join(str(h).strip() for h in (meta.get("hashtags") or []) if str(h).strip())
    parts = [p for p in (title, desc, hashtags) if p]
    return "\n\n".join(parts)[:max_len]


def upload_instagram_reel(
    token: str,
    ig_user_id: str,
    video_path: Path,
    caption: str,
    duration_sec: float,
    graph_ver: str,
) -> str:
    """3-step Instagram Reels resumable upload -> status poll -> media_publish."""
    api_base = f"https://graph.facebook.com/{graph_ver}"
    send_path, is_temp = maybe_prepare_ig_mp4(video_path, duration_sec)
    try:
        print(f"[IG] Creating resumable REELS container ({send_path.stat().st_size / (1024 * 1024):.2f} MB)...")
        init = graph_request(
            "POST",
            f"{api_base}/{ig_user_id}/media",
            data={
                "media_type": "REELS",
                "upload_type": "resumable",
                "caption": caption,
                "share_to_feed": "true",
                "access_token": token,
            },
        )
        container_id = init.get("id")
        upload_uri = init.get("uri") or f"https://rupload.facebook.com/ig-api-upload/{graph_ver}/{container_id}"
        if not container_id:
            raise RuntimeError(f"[IG] No container id returned: {init}")

        print(f"[IG] Uploading binary MP4 to rupload (container={container_id})...")
        rupload_binary_curl(upload_uri, token, send_path)
    finally:
        if is_temp:
            send_path.unlink(missing_ok=True)

    print("[IG] Waiting for video processing...")
    poll_url = (
        f"{api_base}/{container_id}?fields=status_code,status"
        f"&access_token={urllib.parse.quote(token)}"
    )
    for attempt in range(1, 37):  # up to ~6 minutes
        time.sleep(10)
        st = graph_request("GET", poll_url)
        code = str(st.get("status_code", "")).upper()
        print(f"  [IG] poll {attempt}/36: status_code={code or 'UNKNOWN'}")
        if code == "FINISHED":
            break
        if code in ("ERROR", "EXPIRED"):
            raise RuntimeError(f"[IG] Container processing failed: {st}")
    else:
        raise RuntimeError(f"[IG] Timed out waiting for container {container_id} to finish processing.")

    print(f"[IG] Publishing container {container_id}...")
    pub = graph_request(
        "POST",
        f"{api_base}/{ig_user_id}/media_publish",
        data={"creation_id": str(container_id), "access_token": token},
    )
    media_id = pub.get("id")
    if not media_id:
        raise RuntimeError(f"[IG] media_publish returned no id: {pub}")

    permalink = f"https://www.instagram.com/"
    try:
        info = graph_request(
            "GET",
            f"{api_base}/{media_id}?fields=permalink&access_token={urllib.parse.quote(token)}",
        )
        permalink = info.get("permalink") or permalink
    except Exception:
        pass
    print(f"[IG] Published Reel: {permalink} (media_id={media_id})")
    return permalink


def upload_facebook_reel(
    token: str,
    fb_page_id: str,
    video_path: Path,
    title: str,
    description: str,
    fb_state: str,
    graph_ver: str,
) -> str:
    """3-phase Facebook Page Reels upload: start -> rupload binary -> finish -> status poll."""
    api_base = f"https://graph.facebook.com/{graph_ver}"
    print(f"[FB] Initializing video_reels session (state={fb_state})...")
    start = graph_request(
        "POST",
        f"{api_base}/{fb_page_id}/video_reels",
        data={"upload_phase": "start", "access_token": token},
    )
    video_id = start.get("video_id")
    upload_url = start.get("upload_url") or f"https://rupload.facebook.com/video-upload/{graph_ver}/{video_id}"
    if not video_id:
        raise RuntimeError(f"[FB] No video_id returned: {start}")

    print(f"[FB] Uploading binary MP4 to rupload ({video_path.stat().st_size / (1024 * 1024):.2f} MB, video_id={video_id})...")
    rupload_binary_curl(upload_url, token, video_path)

    print(f"[FB] Finishing & setting video_state={fb_state}...")
    finish = graph_request(
        "POST",
        f"{api_base}/{fb_page_id}/video_reels",
        data={
            "upload_phase": "finish",
            "video_id": str(video_id),
            "video_state": fb_state,
            "title": title[:250],
            "description": description[:2200],
            "access_token": token,
        },
    )
    if not finish.get("success", False) and "error" in finish:
        raise RuntimeError(f"[FB] finish phase failed: {finish}")

    # Poll processing briefly so we catch immediate encode errors
    status_url = (
        f"{api_base}/{video_id}?fields=status,permalink_url"
        f"&access_token={urllib.parse.quote(token)}"
    )
    permalink = f"https://www.facebook.com/reel/{video_id}"
    for attempt in range(1, 19):  # up to ~3 minutes
        time.sleep(10)
        try:
            st = graph_request("GET", status_url)
        except Exception as exc:
            print(f"  [FB] status poll skipped ({exc})")
            break
        status_obj = st.get("status") or {}
        proc = (status_obj.get("processing_phase") or {}).get("status", "")
        pub_st = (status_obj.get("publishing_phase") or {}).get("status", "")
        print(f"  [FB] poll {attempt}/18: processing={proc or '?'} publishing={pub_st or '?'}")
        if st.get("permalink_url"):
            p = str(st["permalink_url"])
            permalink = p if p.startswith("http") else f"https://www.facebook.com{p}"
        if proc == "error" or pub_st == "error":
            raise RuntimeError(f"[FB] Reel processing/publishing error: {status_obj}")
        if fb_state == "DRAFT" and proc == "complete":
            break
        if pub_st == "complete":
            break

    print(f"[FB] Reel ready ({fb_state}): {permalink} (video_id={video_id})")
    return permalink


def find_latest_meta() -> Path:
    metas = sorted(OUTPUT_DIR.glob("*_meta.json"), key=lambda p: p.stat().st_mtime, reverse=True)
    if not metas:
        raise FileNotFoundError(f"No *_meta.json found in {OUTPUT_DIR}")
    return metas[0]


def main() -> None:
    parser = argparse.ArgumentParser(description="Publish Short MP4 to Instagram Reels & Facebook Page Reels.")
    parser.add_argument("--meta", type=Path, help="Path to *_meta.json (defaults to newest in output/).")
    parser.add_argument("--video", type=Path, help="Optional override path to MP4 file.")
    parser.add_argument("--instagram", action="store_true", help="Publish to Instagram Reels.")
    parser.add_argument("--facebook", action="store_true", help="Publish to Facebook Page Reels.")
    parser.add_argument("--fb-state", choices=["PUBLISHED", "DRAFT"], default="PUBLISHED", help="Facebook Reel state.")
    parser.add_argument("--dry-run", action="store_true", help="Show what would be posted without calling Meta APIs.")
    args = parser.parse_args()

    do_ig = args.instagram
    do_fb = args.facebook
    if not do_ig and not do_fb:
        do_ig = bool(os.environ.get("IG_USER_ID", "").strip())
        do_fb = bool(os.environ.get("FB_PAGE_ID", "").strip())
    if not do_ig and not do_fb:
        print("Neither Instagram nor Facebook target configured — skipping Meta Reels upload.")
        return

    meta_path = args.meta.resolve() if args.meta else find_latest_meta()
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    run_id = meta_path.name.replace("_meta.json", "")

    video_path = args.video.resolve() if args.video else Path(meta.get("video_path", ""))
    if not video_path.exists():
        cand = OUTPUT_DIR / f"{run_id}.mp4"
        if cand.exists():
            video_path = cand
        else:
            print(f"ERROR: Video file not found: {video_path}", file=sys.stderr)
            sys.exit(1)

    caption = build_caption(meta)
    title = str(meta.get("title", run_id)).strip()
    duration_sec = float(meta.get("duration_sec", 0) or 0)
    graph_ver = os.environ.get("META_GRAPH_VERSION", "").strip() or DEFAULT_GRAPH_VER

    if args.dry_run:
        size_mb = video_path.stat().st_size / (1024 * 1024)
        print(f"DRY RUN — Run ID: {run_id} | Graph API: {graph_ver}")
        print(f"Video:     {video_path} ({size_mb:.2f} MB, {duration_sec:.1f}s)")
        print(f"IG copy?:  {size_mb > MAX_IG_RUPLOAD_MB} (>{MAX_IG_RUPLOAD_MB:.0f} MB temp copy)")
        print(f"Targets:   instagram={do_ig}, facebook={do_fb} (fb_state={args.fb_state})")
        print("--- Caption ---")
        print(caption)
        return

    token = os.environ.get("META_ACCESS_TOKEN", "").strip()
    ig_user_id = os.environ.get("IG_USER_ID", "").strip()
    fb_page_id = os.environ.get("FB_PAGE_ID", "").strip()
    if not token:
        print("META_ACCESS_TOKEN not configured — skipping Meta Reels upload.")
        return

    updates: dict[str, str] = {}
    errors: list[str] = []

    if do_ig:
        if not ig_user_id:
            print("[IG] IG_USER_ID not set — skipping Instagram Reels.")
        else:
            try:
                updates["instagram_url"] = upload_instagram_reel(
                    token=token,
                    ig_user_id=ig_user_id,
                    video_path=video_path,
                    caption=caption,
                    duration_sec=duration_sec,
                    graph_ver=graph_ver,
                )
            except Exception as exc:
                msg = f"Instagram Reels upload failed: {exc}"
                print(f"WARN: {msg}", file=sys.stderr)
                errors.append(msg)

    if do_fb:
        if not fb_page_id:
            print("[FB] FB_PAGE_ID not set — skipping Facebook Page Reels.")
        else:
            try:
                updates["facebook_url"] = upload_facebook_reel(
                    token=token,
                    fb_page_id=fb_page_id,
                    video_path=video_path,
                    title=title,
                    description=caption,
                    fb_state=args.fb_state,
                    graph_ver=graph_ver,
                )
            except Exception as exc:
                msg = f"Facebook Reels upload failed: {exc}"
                print(f"WARN: {msg}", file=sys.stderr)
                errors.append(msg)

    if updates:
        existing = next((e for e in load_entries() if e.get("id") == run_id), {"id": run_id})
        merged = dict(existing)
        merged.update(updates)
        upsert_entry(merged)
        print(f"Tracker updated for {run_id}: {updates}")

    if errors and not updates:
        sys.exit(1)


if __name__ == "__main__":
    main()
