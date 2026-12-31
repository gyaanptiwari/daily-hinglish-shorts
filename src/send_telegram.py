"""Send rendered Short MP4 + _UPLOAD_KIT.txt notepad to Telegram via Bot API (zero extra deps).

Uses standard multipart/form-data uploads via urllib:
  1. sendVideo    — sends the full-quality MP4 (creates a temp ~45 MB copy ONLY if > 49 MB
                    to satisfy Telegram's 50 MB Bot API cap without touching the master MP4!)
  2. sendDocument — attaches output/<run_id>_UPLOAD_KIT.txt (Title, Alt Titles, Description,
                    Hashtags, Pinned Comment, Keywords)
  3. sendMessage  — sends a ready-to-copy summary message (plus live YouTube Shorts URL if uploaded)

Required env vars:
  TELEGRAM_BOT_TOKEN   (from @BotFather)
  TELEGRAM_CHAT_ID     (your numeric user ID, group ID, or @channelusername)
"""

from __future__ import annotations

import argparse
import json
import mimetypes
import os
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUTPUT_DIR = ROOT / "output"
TG_MAX_BYTES = 49 * 1024 * 1024  # Telegram Bot API standard limit is 50 MB


def build_multipart(fields: dict[str, str], files: dict[str, tuple[str, bytes, str]]) -> tuple[bytes, str]:
    boundary = f"----DailyShorts{uuid.uuid4().hex}"
    chunks: list[bytes] = []
    for k, v in fields.items():
        chunks.append(f"--{boundary}\r\n".encode("utf-8"))
        chunks.append(f'Content-Disposition: form-data; name="{k}"\r\n\r\n'.encode("utf-8"))
        chunks.append(str(v).encode("utf-8"))
        chunks.append(b"\r\n")
    for field_name, (filename, data, content_type) in files.items():
        chunks.append(f"--{boundary}\r\n".encode("utf-8"))
        chunks.append(
            f'Content-Disposition: form-data; name="{field_name}"; filename="{filename}"\r\n'.encode("utf-8")
        )
        chunks.append(f"Content-Type: {content_type}\r\n\r\n".encode("utf-8"))
        chunks.append(data)
        chunks.append(b"\r\n")
    chunks.append(f"--{boundary}--\r\n".encode("utf-8"))
    return b"".join(chunks), f"multipart/form-data; boundary={boundary}"


def tg_post_file_curl(
    token: str,
    method: str,
    fields: dict[str, str],
    file_field: str,
    file_path: Path,
    filename: str,
    content_type: str,
) -> dict:
    """Stream multipart file upload via curl (avoids Python ssl.sendall timeouts on >20 MB videos)."""
    url = f"https://api.telegram.org/bot{token}/{method}"
    tmp_files: list[Path] = []
    cmd = [
        "curl", "-sS", "--http1.1", "--connect-timeout", "30", "--max-time", "300",
        "-K", "-",
    ]
    # Build clean stdin config containing ONLY the URL (hiding the bot token from argv)
    stdin_cfg = f'url = "{url}"\n'
    for k, v in fields.items():
        val = str(v)
        if "\n" in val or "\r" in val:
            fd, tname = tempfile.mkstemp(prefix="tg_field_", suffix=".txt")
            os.close(fd)
            tp = Path(tname)
            tp.write_text(val, encoding="utf-8")
            tmp_files.append(tp)
            cmd.extend(["-F", f"{k}=<{tp}"])
        else:
            cmd.extend(["--form-string", f"{k}={val}"])
    # Sanitize filename to avoid semicolons/quotes breaking -F syntax
    safe_name = filename.replace('"', "_").replace(";", "_")
    cmd.extend(["-F", f'{file_field}=@{file_path};filename={safe_name};type={content_type}'])

    try:
        res = subprocess.run(cmd, input=stdin_cfg, capture_output=True, text=True, timeout=330)
    finally:
        for tp in tmp_files:
            tp.unlink(missing_ok=True)

    if res.returncode != 0:
        raise RuntimeError(f"Telegram {method} curl failed ({res.returncode}): {res.stderr.strip()[:400]}")
    try:
        data = json.loads(res.stdout)
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"Telegram {method} invalid JSON: {res.stdout[:300]}") from exc
    if not data.get("ok"):
        raise RuntimeError(f"Telegram {method} error: {data}")
    return data


def tg_post_multipart(token: str, method: str, fields: dict[str, str], files: dict[str, tuple[str, bytes, str]] | None = None) -> dict:
    url = f"https://api.telegram.org/bot{token}/{method}"
    body, content_type = build_multipart(fields, files or {})
    req = urllib.request.Request(
        url,
        data=body,
        headers={"Content-Type": content_type},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=300) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        err = exc.read().decode("utf-8", errors="replace")[:500]
        raise RuntimeError(f"Telegram {method} failed ({exc.code}): {err}") from exc
    if not data.get("ok"):
        raise RuntimeError(f"Telegram {method} error: {data}")
    return data


def tg_send_message(token: str, chat_id: str, text: str) -> None:
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    payload = json.dumps({
        "chat_id": chat_id,
        "text": text[:4096],
        "disable_web_page_preview": True,
    }).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        err = exc.read().decode("utf-8", errors="replace")[:400]
        raise RuntimeError(f"Telegram sendMessage failed ({exc.code}): {err}") from exc
    if not data.get("ok"):
        raise RuntimeError(f"Telegram sendMessage error: {data}")


def prepare_video_for_telegram(video_path: Path, duration_sec: float) -> tuple[Path, bool]:
    """Return (path_to_send, is_temp). Only transcodes if > 49 MB (Telegram Bot API limit)."""
    size_bytes = video_path.stat().st_size
    if size_bytes <= TG_MAX_BYTES:
        return video_path, False

    size_mb = size_bytes / (1024 * 1024)
    print(f"Master MP4 is {size_mb:.1f} MB (> 49 MB Telegram Bot API limit); creating temp Telegram copy (~42 MB)...")
    # Compute target video bitrate for ~42 MB total leaving 192 kbps for audio
    dur = max(10.0, duration_sec)
    total_kbps = int((42 * 1024 * 8) / dur)
    v_kbps = max(1500, total_kbps - 192)
    fd, tmp_name = tempfile.mkstemp(prefix="tg_video_", suffix=".mp4")
    os.close(fd)
    tmp_path = Path(tmp_name)
    subprocess.run(
        [
            "ffmpeg", "-y", "-loglevel", "error", "-i", str(video_path),
            "-c:v", "libx264", "-preset", "medium",
            "-b:v", f"{v_kbps}k", "-maxrate", f"{int(v_kbps * 1.15)}k", "-bufsize", f"{v_kbps * 2}k",
            "-pix_fmt", "yuv420p",
            "-c:a", "copy", "-movflags", "+faststart",
            str(tmp_path),
        ],
        check=True,
    )
    new_mb = tmp_path.stat().st_size / (1024 * 1024)
    print(f"Temp Telegram copy ready: {new_mb:.1f} MB (original {size_mb:.1f} MB master untouched)")
    return tmp_path, True


def find_latest_meta() -> Path:
    metas = sorted(OUTPUT_DIR.glob("*_meta.json"), key=lambda p: p.stat().st_mtime, reverse=True)
    if not metas:
        raise FileNotFoundError(f"No *_meta.json found in {OUTPUT_DIR}")
    return metas[0]


def lookup_published_urls(run_id: str) -> dict[str, str]:
    tracker_path = ROOT / "tracker.json"
    out = {"youtube": "", "instagram": "", "facebook": ""}
    if not tracker_path.exists():
        return out
    try:
        entries = json.loads(tracker_path.read_text(encoding="utf-8"))
        for e in entries:
            if e.get("id") == run_id:
                out["youtube"] = str(e.get("uploaded_url") or "")
                out["instagram"] = str(e.get("instagram_url") or "")
                out["facebook"] = str(e.get("facebook_url") or "")
                break
    except Exception:
        pass
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description="Send rendered Short MP4 + Upload Kit notepad to Telegram.")
    parser.add_argument("--meta", type=Path, help="Path to *_meta.json (defaults to newest in output/).")
    parser.add_argument("--video", type=Path, help="Optional override path to MP4 file.")
    parser.add_argument("--dry-run", action="store_true", help="Print what would be sent without calling Telegram.")
    args = parser.parse_args()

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

    kit_raw = str(meta.get("upload_kit_path", "")).strip()
    kit_path = Path(kit_raw) if kit_raw else (OUTPUT_DIR / f"{run_id}_UPLOAD_KIT.txt")
    if not kit_path.is_file():
        cand_kit = OUTPUT_DIR / f"{run_id}_UPLOAD_KIT.txt"
        if cand_kit.is_file():
            kit_path = cand_kit

    duration_sec = float(meta.get("duration_sec", 0) or 0)
    title = str(meta.get("title", run_id)).strip()
    style = str(meta.get("style", "")).strip()
    desc = str(meta.get("description", "")).strip()
    hashtags = " ".join(str(h).strip() for h in (meta.get("hashtags") or []) if str(h).strip())
    alt_titles = meta.get("alt_titles") or []
    urls = lookup_published_urls(run_id)
    yt_url = urls["youtube"]
    ig_url = urls["instagram"]
    fb_url = urls["facebook"]

    video_caption = f"{title}\n\nStyle: {style or 'default'} · {duration_sec:.1f}s"
    if yt_url:
        video_caption += f"\nYouTube: {yt_url}"
    if ig_url:
        video_caption += f"\nInstagram: {ig_url}"
    if fb_url:
        video_caption += f"\nFacebook: {fb_url}"
    video_caption = video_caption[:1020]

    summary_lines = [
        f"TITLE:\n{title}",
    ]
    if alt_titles:
        summary_lines.append("\nALT TITLES:\n" + "\n".join(f"• {a}" for a in alt_titles))
    if desc:
        summary_lines.append(f"\nDESCRIPTION:\n{desc}")
    if hashtags:
        summary_lines.append(f"\nHASHTAGS:\n{hashtags}")
    if yt_url:
        summary_lines.append(f"\nYOUTUBE SHORTS:\n{yt_url}")
    if ig_url:
        summary_lines.append(f"\nINSTAGRAM REELS:\n{ig_url}")
    if fb_url:
        summary_lines.append(f"\nFACEBOOK REELS:\n{fb_url}")
    summary_text = "\n".join(summary_lines).strip()

    if args.dry_run:
        size_mb = video_path.stat().st_size / (1024 * 1024)
        print(f"DRY RUN — Run ID: {run_id}")
        print(f"Video:    {video_path} ({size_mb:.2f} MB, >49MB temp copy? {video_path.stat().st_size > TG_MAX_BYTES})")
        print(f"Notepad:  {kit_path if kit_path.is_file() else 'MISSING'}")
        print("--- Video Caption ---")
        print(video_caption)
        print("--- Copy-Paste Summary Message ---")
        print(summary_text)
        return

    token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    chat_id = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
    if not token or not chat_id:
        print("ERROR: Missing TELEGRAM_BOT_TOKEN or TELEGRAM_CHAT_ID env vars.", file=sys.stderr)
        sys.exit(1)

    vid_w = str(int(meta.get("width", 1080) or 1080))
    vid_h = str(int(meta.get("height", 1920) or 1920))

    send_path, is_temp = prepare_video_for_telegram(video_path, duration_sec)
    try:
        print(f"Sending video to Telegram ({send_path.stat().st_size / (1024 * 1024):.2f} MB, {vid_w}x{vid_h}) via streaming curl...")
        tg_post_file_curl(
            token,
            "sendVideo",
            fields={
                "chat_id": chat_id,
                "caption": video_caption,
                "supports_streaming": "true",
                "width": vid_w,
                "height": vid_h,
                "duration": str(int(round(duration_sec))),
            },
            file_field="video",
            file_path=send_path,
            filename=video_path.name,
            content_type="video/mp4",
        )
    finally:
        if is_temp:
            send_path.unlink(missing_ok=True)

    if kit_path.is_file():
        print(f"Sending Upload Kit notepad ({kit_path.name})...")
        mime = mimetypes.guess_type(kit_path.name)[0] or "text/plain"
        tg_post_file_curl(
            token,
            "sendDocument",
            fields={"chat_id": chat_id, "caption": f"Upload Kit — {run_id}"},
            file_field="document",
            file_path=kit_path,
            filename=kit_path.name,
            content_type=mime,
        )

    prod_kit_raw = str(meta.get("production_kit_path", "")).strip()
    prod_kit_path = Path(prod_kit_raw) if prod_kit_raw else (OUTPUT_DIR / f"{run_id}_PRODUCTION_KIT.md")
    if not prod_kit_path.is_file():
        cand_pk = OUTPUT_DIR / f"{run_id}_PRODUCTION_KIT.md"
        if cand_pk.is_file():
            prod_kit_path = cand_pk
    if prod_kit_path.is_file():
        print(f"Sending A-J Production Kit ({prod_kit_path.name})...")
        tg_post_file_curl(
            token,
            "sendDocument",
            fields={"chat_id": chat_id, "caption": f"Production Kit (A-J) — {run_id}"},
            file_field="document",
            file_path=prod_kit_path,
            filename=prod_kit_path.name,
            content_type="text/markdown",
        )

    print("Sending copy-paste title/description/hashtags message...")
    tg_send_message(token, chat_id, summary_text)
    print("Telegram delivery complete!")


if __name__ == "__main__":
    main()
