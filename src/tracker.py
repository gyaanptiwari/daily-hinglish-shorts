"""Track every daily Short generation run (READY / FAILED / UPLOADED) in JSON, CSV, and Markdown.

Files maintained in /home/antigravity/daily-shorts/:
  - tracker.json   (machine-readable canonical log)
  - tracker.csv    (Excel / Google Sheets compatible)
  - TRACKER.md     (human-readable dashboard)
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUTPUT_DIR = ROOT / "output"
TRACKER_JSON = ROOT / "tracker.json"
TRACKER_CSV = ROOT / "tracker.csv"
TRACKER_MD = ROOT / "TRACKER.md"

CSV_FIELDS = [
    "id",
    "date",
    "episode",
    "status",
    "style",
    "title",
    "category",
    "duration_sec",
    "size_mb",
    "tts_engine",
    "voice",
    "video_path",
    "upload_kit_path",
    "srt_path",
    "hashtags",
    "uploaded_url",
    "error",
    "updated_at",
]


def load_entries() -> list[dict]:
    if not TRACKER_JSON.exists():
        return []
    return json.loads(TRACKER_JSON.read_text(encoding="utf-8"))


def save_all(entries: list[dict]) -> None:
    entries.sort(key=lambda e: (e.get("date", ""), e.get("updated_at", "")), reverse=True)
    TRACKER_JSON.write_text(json.dumps(entries, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    with open(TRACKER_CSV, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_FIELDS)
        writer.writeheader()
        for e in entries:
            row = {k: e.get(k, "") for k in CSV_FIELDS}
            if isinstance(row["hashtags"], list):
                row["hashtags"] = " ".join(row["hashtags"])
            writer.writerow(row)

    total = len(entries)
    ready = sum(1 for e in entries if e.get("status") == "READY")
    uploaded = sum(1 for e in entries if e.get("status") == "UPLOADED")
    failed = sum(1 for e in entries if e.get("status") == "FAILED")

    lines = [
        "# Daily Hinglish Shorts — Generation Tracker",
        "",
        f"**Total:** {total} · **Ready to Upload:** {ready} · **Uploaded:** {uploaded} · **Failed:** {failed}",
        "",
        "| Date | Ep | Style | Status | Title | Duration | Size | Voice | Video | Upload Kit |",
        "| --- | --- | --- | --- | --- | ---: | ---: | --- | --- | --- |",
    ]
    for e in entries:
        vid_name = Path(e["video_path"]).name if e.get("video_path") else "—"
        kit_name = Path(e["upload_kit_path"]).name if e.get("upload_kit_path") else "—"
        dur = f"{float(e['duration_sec']):.1f}s" if e.get("duration_sec") not in ("", None) else "—"
        sz = f"{float(e['size_mb']):.1f} MB" if e.get("size_mb") not in ("", None) else "—"
        status = e.get("status", "UNKNOWN")
        if e.get("uploaded_url"):
            status = f"[UPLOADED]({e['uploaded_url']})"
        safe_title = str(e.get("title", "")).replace("|", "\\|")
        vid_cell = f"`output/{vid_name}`" if vid_name != "—" else "—"
        kit_cell = f"`output/{kit_name}`" if kit_name != "—" else "—"
        st = e.get("style") or "neon-glass"
        lines.append(
            f"| {e.get('date', '—')} | {e.get('episode', '—')} | `{st}` | {status} | {safe_title} | {dur} | {sz} | {e.get('voice', '—')} | {vid_cell} | {kit_cell} |"
        )
    lines.append("")
    lines.append("_Updated automatically by `src/run_daily.py` and `src/tracker.py`._")
    TRACKER_MD.write_text("\n".join(lines) + "\n", encoding="utf-8")


def upsert_entry(entry: dict) -> dict:
    entries = load_entries()
    entry = dict(entry)
    entry["updated_at"] = dt.datetime.now(dt.timezone.utc).isoformat()
    idx = next((i for i, e in enumerate(entries) if e.get("id") == entry.get("id")), None)
    if idx is not None:
        merged = dict(entries[idx])
        merged.update({k: v for k, v in entry.items() if v is not None})
        entries[idx] = merged
        saved = merged
    else:
        entries.append(entry)
        saved = entry
    save_all(entries)
    return saved


def write_upload_kit(run_id: str, meta: dict, kit_path: Path) -> Path:
    title = meta.get("title", "")
    alt_titles = meta.get("alt_titles") or []
    desc = meta.get("description", "")
    hashtags = meta.get("hashtags") or []
    pinned = meta.get("pinned_comment", "")
    keywords = meta.get("keywords") or []

    hashtags_str = " ".join(hashtags)
    kw_str = ", ".join(keywords) if isinstance(keywords, list) else str(keywords)

    lines = [
        "============================================================",
        f"UPLOAD KIT — {run_id}",
        f"Episode: {meta.get('episode_tag', 'DAILY FACT')} | Category: {meta.get('category', 'science').upper()}",
        f"Duration: {float(meta.get('duration_sec', 0)):.1f}s | Voice: {meta.get('voice', '')}",
        "============================================================",
        "",
        "TITLE (Copy-Paste for YouTube Shorts / Reels):",
        title,
    ]
    if alt_titles:
        lines.extend(["", "ALT VIRAL TITLES (A/B Test):"])
        for i, at in enumerate(alt_titles, start=1):
            lines.append(f"  {i}. {at}")

    lines.extend([
        "",
        "DESCRIPTION:",
        desc,
        "",
        hashtags_str,
        "",
        "HASHTAGS ONLY (for Instagram Reels / YouTube Shorts):",
        hashtags_str,
    ])
    if pinned:
        lines.extend(["", "PINNED COMMENT (Post right after uploading):", pinned])
    if kw_str:
        lines.extend(["", "YOUTUBE STUDIO TAGS / KEYWORDS:", kw_str])

    if meta.get("style_note"):
        lines.extend(["", "STYLE / QUOTA NOTE:", str(meta["style_note"])])
    if meta.get("qc_summary"):
        lines.extend(["", "QC SUMMARY:", str(meta["qc_summary"])])

    lines.extend([
        "",
        "FILES:",
        f"  Video:    {meta.get('video_path', '')}",
        f"  Captions: {meta.get('srt_path', '')}",
        "",
    ])
    kit_path.write_text("\n".join(lines), encoding="utf-8")
    return kit_path


def rebuild_from_output() -> None:
    meta_files = sorted(OUTPUT_DIR.glob("*_meta.json"))
    count = 0
    for mf in meta_files:
        meta = json.loads(mf.read_text(encoding="utf-8"))
        run_id = mf.name.replace("_meta.json", "")
        vid = Path(meta.get("video_path", ""))
        size_mb = round(vid.stat().st_size / (1024 * 1024), 2) if vid.exists() else ""
        kit_path = OUTPUT_DIR / f"{run_id}_UPLOAD_KIT.txt"
        write_upload_kit(run_id, meta, kit_path)
        date_part = run_id[:10] if len(run_id) >= 10 else dt.date.today().isoformat()
        upsert_entry({
            "id": run_id,
            "date": date_part,
            "episode": meta.get("episode_tag", "DAILY FACT"),
            "status": "READY" if vid.exists() else "FAILED",
            "title": meta.get("title", run_id),
            "category": meta.get("category", "science"),
            "duration_sec": round(float(meta.get("duration_sec", 0)), 2),
            "size_mb": size_mb,
            "tts_engine": meta.get("tts_engine") or ("gemini" if "gemini" in str(meta.get("voice", "")) else "edgetts"),
            "voice": meta.get("voice", ""),
            "video_path": str(vid) if vid.exists() else "",
            "upload_kit_path": str(kit_path),
            "srt_path": meta.get("srt_path", ""),
            "hashtags": " ".join(meta.get("hashtags", [])),
            "uploaded_url": "",
            "error": "" if vid.exists() else "Video file missing",
        })
        count += 1
    print(f"Rebuilt tracker and upload kits for {count} video(s).")


def cmd_list() -> None:
    entries = load_entries()
    if not entries:
        print("No tracked videos yet.")
        return
    print(f"{'DATE':<12} {'STATUS':<10} {'DUR':<7} {'SIZE':<9} {'TITLE'}")
    print("-" * 80)
    for e in entries:
        dur = f"{float(e['duration_sec']):.1f}s" if e.get("duration_sec") not in ("", None) else "-"
        sz = f"{float(e['size_mb']):.1f}MB" if e.get("size_mb") not in ("", None) else "-"
        print(f"{e.get('date',''):<12} {e.get('status',''):<10} {dur:<7} {sz:<9} {e.get('title','')[:42]}")


def cmd_mark_uploaded(target: str, url: str = "") -> None:
    entries = load_entries()
    matched = None
    for e in entries:
        if target == e.get("id") or target in e.get("id", "") or target.lower() in e.get("title", "").lower():
            matched = e
            break
    if not matched:
        print(f"No entry matching '{target}'", file=sys.stderr)
        sys.exit(1)
    matched["status"] = "UPLOADED"
    if url:
        matched["uploaded_url"] = url
    matched["updated_at"] = dt.datetime.now(dt.timezone.utc).isoformat()
    save_all(entries)
    print(f"Marked UPLOADED: {matched['id']} {url}".strip())


def main() -> None:
    parser = argparse.ArgumentParser(description="Daily Shorts generation tracker CLI.")
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list", help="Print all tracked videos.")
    sub.add_parser("rebuild", help="Rebuild tracker & upload kits from output/*_meta.json.")
    mk = sub.add_parser("mark-uploaded", help="Mark a generated Short as uploaded.")
    mk.add_argument("target", help="Run ID, slug fragment, or title text.")
    mk.add_argument("--url", default="", help="Optional published YouTube Shorts / Reels URL.")
    args = parser.parse_args()
    if args.cmd == "list":
        cmd_list()
    elif args.cmd == "rebuild":
        rebuild_from_output()
    elif args.cmd == "mark-uploaded":
        cmd_mark_uploaded(args.target, args.url)


if __name__ == "__main__":
    main()
