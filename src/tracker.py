"""Track every daily Short generation run (READY / FAILED / UPLOADED) in JSON, CSV, Markdown,
plus the Git-mirrored 5-tab Tech_Content_Command_Center database under content_db/:
  - tracker.json / tracker.csv / TRACKER.md  (Content_Log)
  - content_db/topic_backlog.json            (Topic_Backlog)
  - content_db/content_calendar.json         (Content_Calendar)
  - content_db/research_references.json      (Research_References)
  - content_db/performance_log.json          (Performance_Log)

Also writes full A–J production packages to output/<run_id>_PRODUCTION_KIT.md.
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
CONTENT_DB_DIR = ROOT / "content_db"
BACKLOG_PATH = CONTENT_DB_DIR / "topic_backlog.json"
CALENDAR_PATH = CONTENT_DB_DIR / "content_calendar.json"
RESEARCH_PATH = CONTENT_DB_DIR / "research_references.json"
PERF_PATH = CONTENT_DB_DIR / "performance_log.json"

CSV_FIELDS = [
    "id",
    "date",
    "slot",
    "episode",
    "status",
    "style",
    "creative_style",
    "domain",
    "dedup_decision",
    "title",
    "category",
    "duration_sec",
    "size_mb",
    "tts_engine",
    "voice",
    "video_path",
    "upload_kit_path",
    "production_kit_path",
    "srt_path",
    "hashtags",
    "uploaded_url",
    "instagram_url",
    "facebook_url",
    "error",
    "updated_at",
]


def _load_list(path: Path) -> list[dict]:
    if not path.exists():
        return []
    return json.loads(path.read_text(encoding="utf-8"))


def _save_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def load_entries() -> list[dict]:
    return _load_list(TRACKER_JSON)


def save_all(entries: list[dict]) -> None:
    entries.sort(key=lambda e: (e.get("date", ""), e.get("updated_at", "")), reverse=True)
    _save_json(TRACKER_JSON, entries)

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
        "# Daily Hinglish Tech Shorts — Content Log",
        "",
        f"**Total:** {total} · **Ready to Upload:** {ready} · **Uploaded:** {uploaded} · **Failed:** {failed}",
        "",
        "| Date | Slot | Domain | Visual | Mode | Dedup | Status | Title | Dur | Size | Video | Kits |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | ---: | ---: | --- | --- |",
    ]
    for e in entries:
        vid_name = Path(e["video_path"]).name if e.get("video_path") else "—"
        kit_name = Path(e["upload_kit_path"]).name if e.get("upload_kit_path") else "—"
        dur = f"{float(e['duration_sec']):.1f}s" if e.get("duration_sec") not in ("", None) else "—"
        sz = f"{float(e['size_mb']):.1f} MB" if e.get("size_mb") not in ("", None) else "—"
        status_links = []
        if e.get("uploaded_url"):
            status_links.append(f"[YT]({e['uploaded_url']})")
        if e.get("instagram_url"):
            status_links.append(f"[IG]({e['instagram_url']})")
        if e.get("facebook_url"):
            status_links.append(f"[FB]({e['facebook_url']})")
        status = " ".join(status_links) if status_links else e.get("status", "UNKNOWN")
        safe_title = str(e.get("title", "")).replace("|", "\\|")
        vid_cell = f"`output/{vid_name}`" if vid_name != "—" else "—"
        kit_cell = f"`output/{kit_name}`" if kit_name != "—" else "—"
        st = e.get("style") or "neon-glass"
        slot = e.get("slot") or "—"
        dom = (e.get("domain") or e.get("category") or "—")[:20]
        mode = e.get("creative_style") or "—"
        dedup = e.get("dedup_decision") or "—"
        lines.append(
            f"| {e.get('date', '—')} | `{slot}` | {dom} | `{st}` | {mode} | `{dedup}` | {status} | {safe_title} | {dur} | {sz} | {vid_cell} | {kit_cell} |"
        )
    lines.append("")
    lines.append(
        "_Git-mirrored 5-tab DB: `TRACKER.md` (`Content_Log`) · `content_db/topic_backlog.json` · "
        "`content_db/content_calendar.json` · `content_db/research_references.json` · `content_db/performance_log.json`._"
    )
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


def update_content_db(run_id: str, meta: dict, script: dict) -> None:
    """Update Git-mirrored Content_Calendar, Research_References, and Topic_Backlog."""
    date_str = meta.get("date_ist") or (run_id[:10] if len(run_id) >= 10 else dt.date.today().isoformat())
    slot = meta.get("slot") or script.get("slot") or "morning"

    # 1. Content_Calendar
    cal = _load_list(CALENDAR_PATH)
    cal_entry = {
        "run_id": run_id,
        "date": date_str,
        "slot": slot,
        "slot_time_ist": "01:00 AM IST" if slot == "morning" else "11:00 AM IST",
        "domain": script.get("domain", ""),
        "creative_style": script.get("creative_style", ""),
        "visual_style": meta.get("style", ""),
        "audience_level": script.get("audience_level", ""),
        "title": script.get("title", ""),
        "duplication_decision": (script.get("duplication_audit") or {}).get("decision", "PASS"),
        "status": meta.get("status", "READY"),
    }
    idx = next((i for i, c in enumerate(cal) if c.get("run_id") == run_id), None)
    if idx is not None:
        cal[idx] = cal_entry
    else:
        cal.append(cal_entry)
    cal.sort(key=lambda c: (c.get("date", ""), c.get("slot", "")), reverse=True)
    _save_json(CALENDAR_PATH, cal)

    # 2. Research_References
    refs = _load_list(RESEARCH_PATH)
    grounding = script.get("grounding") or {}
    sources = script.get("source_urls") or []
    ref_entry = {
        "run_id": run_id,
        "date": date_str,
        "domain": script.get("domain", ""),
        "topic": script.get("title", ""),
        "grounded": bool(grounding.get("grounded")),
        "grounding_note": grounding.get("note", ""),
        "source_urls": sources,
    }
    r_idx = next((i for i, r in enumerate(refs) if r.get("run_id") == run_id), None)
    if r_idx is not None:
        refs[r_idx] = ref_entry
    else:
        refs.append(ref_entry)
    refs.sort(key=lambda r: r.get("date", ""), reverse=True)
    _save_json(RESEARCH_PATH, refs)

    # 3. Topic_Backlog (mark matched item DONE)
    backlog_id = script.get("backlog_id") or ""
    if backlog_id and BACKLOG_PATH.exists():
        backlog = _load_list(BACKLOG_PATH)
        changed = False
        for item in backlog:
            if item.get("id") == backlog_id and item.get("status") != "DONE":
                item["status"] = "DONE"
                item["used_run_id"] = run_id
                changed = True
                break
        if changed:
            _save_json(BACKLOG_PATH, backlog)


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
        f"Episode: {meta.get('episode_tag', 'TECH EXPLAINER')} | Slot: {str(meta.get('slot', 'daily')).upper()}",
        f"Domain: {meta.get('domain', meta.get('category', 'tech'))} | Mode: {meta.get('creative_style', 'EDUCATIONAL')}",
        f"Visual: {meta.get('style', '')} | Dedup: {meta.get('duplication_decision', '—')}",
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
    if meta.get("cta_text"):
        lines.extend(["", "CTA USED:", str(meta["cta_text"])])
    if meta.get("source_urls"):
        lines.extend(["", "VERIFIED RESEARCH SOURCES:"])
        for u in meta["source_urls"]:
            lines.append(f"  - {u}")
    if meta.get("style_note"):
        lines.extend(["", "STYLE / QUOTA NOTE:", str(meta["style_note"])])
    if meta.get("qc_summary"):
        lines.extend(["", "QC SUMMARY:", str(meta["qc_summary"])])

    lines.extend([
        "",
        "FILES:",
        f"  Video:          {meta.get('video_path', '')}",
        f"  Captions:       {meta.get('srt_path', '')}",
        f"  Production Kit: {meta.get('production_kit_path', '')}",
        "",
    ])
    kit_path.write_text("\n".join(lines), encoding="utf-8")
    return kit_path


def write_production_kit(run_id: str, meta: dict, script: dict, out_md: Path) -> Path:
    """Write complete A–J Production Package Markdown alongside _UPLOAD_KIT.txt."""
    scenes = script.get("scenes") or []
    audit = script.get("duplication_audit") or {}
    dims = audit.get("dimensions") or {}
    vd = script.get("visual_direction") or {}
    sd = script.get("sound_design") or {}
    tc = script.get("thumbnail_concept") or {}
    iq = script.get("internal_qc") or {}
    grounding = script.get("grounding") or {}
    alt_titles = script.get("alt_titles") or []
    source_urls = script.get("source_urls") or []
    full_vo = "\n\n".join(f"**S{s.get('id')}:** {s.get('narration', '')}" for s in scenes)

    lines = [
        f"# Production Package — `{run_id}`",
        "",
        "## A. Video Metadata",
        f"- **Unique Video ID:** `{run_id}`",
        f"- **Slot:** `{meta.get('slot', script.get('slot', 'daily'))}`",
        f"- **Domain:** {script.get('domain', meta.get('category', 'tech'))}",
        f"- **Topic:** {script.get('title', '')}",
        f"- **Core Concept:** {script.get('core_concept', '')}",
        f"- **Target Audience Level:** {script.get('audience_level', 'all')}",
        f"- **Learning Objective:** {script.get('learning_objective', '')}",
        f"- **Creative Style:** {script.get('creative_style', 'EDUCATIONAL')} | **Visual Renderer:** `{meta.get('style', '')}`",
        f"- **Duration:** {float(meta.get('duration_sec', 0)):.1f}s (word count: {sum(len(str(s.get('narration', '')).split()) for s in scenes)})",
        f"- **Originality Decision:** `{audit.get('decision', 'N/A')}` ({audit.get('method', 'not audited')})",
        "",
        "## B. Video Title Options",
        f"1. {script.get('title', '')}",
    ]
    for i, t in enumerate(alt_titles, start=2):
        lines.append(f"{i}. {t}")

    lines.extend([
        "",
        "## C. Opening Hook (0–3s)",
        f"> {script.get('hook_line', '')}",
        "",
        "## D. Complete Voiceover Script (Natural Hinglish)",
        full_vo,
        "",
        f"**Main Takeaway:** {script.get('main_takeaway', '')}",
        f"**CTA:** {script.get('cta_text', '')}",
        "",
        "## E. Scene-by-Scene Storyboard",
        "| # | Template | Eyebrow / On-Screen | Narration | Visual & Animation | Camera | Transition |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ])
    for s in scenes:
        hl = f"{s.get('eyebrow', '')} — {s.get('headline', '')}".replace("|", "\\|")
        vo = str(s.get("narration", "")).replace("|", "\\|")
        vis = str(s.get("visual_direction") or s.get("subtext") or "").replace("|", "\\|")
        cam = str(s.get("camera_movement") or "steady push-in").replace("|", "\\|")
        tr = str(s.get("transition") or "clean cut").replace("|", "\\|")
        lines.append(f"| S{s.get('id')} | `{s.get('template')}` | {hl} | {vo} | {vis} | {cam} | {tr} |")

    lines.extend([
        "",
        "## F. Visual Direction",
        f"- **Mood:** {vd.get('mood', 'Midnight drafting-grid technical explainer')}",
        f"- **Color Palette:** {vd.get('color_palette', '#0C0B19 dark slate with crisp per-concept accents')}",
        f"- **Lighting:** {vd.get('lighting', 'Flat luminous high-contrast diagram glow')}",
        f"- **Typography:** {vd.get('typography', 'Bold display sans + monospace tech labels')}",
        f"- **Motion Graphics:** {vd.get('motion_graphics', 'Animated node diagrams, metric bars, recap cheat-sheet')}",
        "",
        "## G. Sound Design",
        f"- **Voice:** `{meta.get('voice', '')}` (`{meta.get('tts_engine', '')}`)",
        f"- **Music Mood:** {sd.get('music_mood', meta.get('bgm', 'wonder'))}",
        f"- **SFX Plan:** {sd.get('sfx_plan', 'Restrained impact/whoosh/pop/chime')}",
        f"- **Music Intensity:** {sd.get('music_intensity', 'bgm_volume=0.045, target -14 LUFS master')}",
        "",
        "## H. Captions",
        f"- **SRT File:** `{meta.get('srt_path', '')}`",
        "- **Format:** Progressive 4-word Hinglish chunks with accent keyword highlighting inside safe zone.",
        "",
        "## I. Thumbnail Concept",
        f"- **Main Visual:** {tc.get('main_visual', 'High-contrast system diagram')}",
        f"- **Headline (≤ 5 words):** {tc.get('headline', '')}",
        f"- **Composition:** {tc.get('composition', 'Centered hero graphic on dark grid')}",
        f"- **Color Direction:** {tc.get('color_direction', 'Dark slate + cyan/amber accent')}",
        f"- **Curiosity Element:** {tc.get('curiosity_element', 'Visual contrast / unexpected bottleneck')}",
        "",
        "## J. Discovery, Publishing & Research Audit",
        f"- **Caption:** {script.get('description', '')}",
        f"- **Hashtags:** {' '.join(script.get('hashtags') or [])}",
        f"- **Keywords:** {', '.join(script.get('keywords') or [])}",
        f"- **Pinned Comment:** {script.get('pinned_comment', '')}",
        f"- **CTA:** {script.get('cta_text', '')}",
        f"- **Search Grounding:** {grounding.get('note', 'Not run')}",
    ])
    if source_urls:
        lines.append("- **Verified Sources:**")
        for u in source_urls:
            lines.append(f"  - {u}")
    else:
        lines.append("- **Verified Sources:** None attached (evergreen/established fundamentals).")

    if dims:
        lines.extend([
            "",
            "### 8-Dimension Originality Audit",
            f"- **Decision:** `{audit.get('decision', 'N/A')}` · **Max Overall:** `{audit.get('max_overall', 0)}` · **Closest:** {audit.get('closest_title', '—')}",
            f"- **Embedding Status:** `{audit.get('embedding_status', 'unavailable')}`",
            f"- **Dimensions:** " + ", ".join(f"{k}={v}" for k, v in dims.items()),
        ])
    if iq.get("flags"):
        lines.append(f"- **Internal QC Flags:** {', '.join(str(x) for x in iq['flags'])}")
    if meta.get("qc_summary"):
        lines.append(f"- **Automated Video QC:** {meta['qc_summary']}")

    out_md.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return out_md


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
            "slot": meta.get("slot", ""),
            "episode": meta.get("episode_tag", "TECH EXPLAINER"),
            "status": "READY" if vid.exists() else "FAILED",
            "style": meta.get("style", ""),
            "creative_style": meta.get("creative_style", ""),
            "domain": meta.get("domain", ""),
            "dedup_decision": meta.get("duplication_decision", ""),
            "title": meta.get("title", run_id),
            "category": meta.get("category", "tech"),
            "duration_sec": round(float(meta.get("duration_sec", 0)), 2),
            "size_mb": size_mb,
            "tts_engine": meta.get("tts_engine") or ("gemini" if "gemini" in str(meta.get("voice", "")) else "edgetts"),
            "voice": meta.get("voice", ""),
            "video_path": str(vid) if vid.exists() else "",
            "upload_kit_path": str(kit_path),
            "production_kit_path": meta.get("production_kit_path", ""),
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
    print(f"{'DATE':<12} {'SLOT':<10} {'STATUS':<10} {'DUR':<7} {'SIZE':<9} {'TITLE'}")
    print("-" * 92)
    for e in entries:
        dur = f"{float(e['duration_sec']):.1f}s" if e.get("duration_sec") not in ("", None) else "-"
        sz = f"{float(e['size_mb']):.1f}MB" if e.get("size_mb") not in ("", None) else "-"
        print(f"{e.get('date',''):<12} {e.get('slot',''):<10} {e.get('status',''):<10} {dur:<7} {sz:<9} {e.get('title','')[:38]}")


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
