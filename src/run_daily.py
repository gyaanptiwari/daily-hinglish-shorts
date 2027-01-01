"""End-to-end daily Hinglish Shorts factory CLI with 7-day rotating visual styles.

Pipeline:
  1. Generate fresh scene-wise script via Gemini/OpenAI API (or load --script JSON)
  2. Pick visual style (auto-rotates daily across 7 distinct styles unless --style is set)
  3. Synthesize expressive voiceover (Gemini 3.8 Flash TTS default, EdgeTTS fallback) + Whisper caption sync
  4. Trim silence, apply studio vocal EQ, mix cut SFX + ducked BGM, normalize to -14 LUFS
  5. Build & render 1080x1920 @ 30fps MP4 (Playwright parallel renderer for 6 Lemo-Opuscar styles,
     HyperFrames for neon-glass) at full crisp master quality (optional --max-mb cap if ever needed)
  6. Export SRT, viral UPLOAD_KIT.txt, meta JSON, and update TRACKER.md / tracker.csv / tracker.json
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from build_composition import build_hyperframes_project
from build_mythic_reel import (
    MYTHIC_FALLBACK_STYLE,
    MYTHIC_FPS,
    MYTHIC_STYLE,
    build_mythic_project,
    generate_mythic_plates,
    is_mythic_suitable,
)
from build_styled_video import ALL_STYLES, CANVAS_STYLES, build_styled_project, pick_next_style
from build_tech_hybrid import (
    TECH_HYBRID_STYLE,
    build_tech_hybrid_project,
    is_tech_hybrid_suitable,
)
from generate_audio import build_audio_pipeline
from generate_script import (
    HISTORY_PATH,
    generate_script,
    ist_today_str,
    load_json,
    resolve_slot,
    save_json,
    validate_script,
)
from qc_check import format_qc_summary, run_qc
from tracker import TRACKER_JSON, update_content_db, upsert_entry, write_production_kit, write_upload_kit

CONFIG_PATH = ROOT / "config.json"
OUTPUT_DIR = ROOT / "output"
PROJECTS_DIR = ROOT / "projects"
RENDER_MJS = ROOT / "src" / "render_frames.mjs"


def run_cmd(cmd: list[str], cwd: Path | None = None, check: bool = True) -> subprocess.CompletedProcess:
    print(f"$ {' '.join(cmd)}")
    return subprocess.run(cmd, cwd=str(cwd) if cwd else None, check=check)


def ensure_under_20mb(mp4_path: Path, max_mb: float = 18.0) -> None:
    """Re-encode only if output exceeds max_mb so chat/mobile playback never fails."""
    size_mb = mp4_path.stat().st_size / (1024 * 1024)
    if size_mb <= max_mb:
        return
    print(f"Video is {size_mb:.1f} MB (> {max_mb:.0f} MB); optimizing bitrate for mobile playback...")
    tmp = mp4_path.with_suffix(".opt.mp4")
    subprocess.run(
        [
            "ffmpeg", "-y", "-loglevel", "error", "-i", str(mp4_path),
            "-c:v", "libx264", "-preset", "medium",
            "-crf", "25", "-maxrate", "2900k", "-bufsize", "5800k", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart",
            str(tmp),
        ],
        check=True,
    )
    tmp.replace(mp4_path)
    new_mb = mp4_path.stat().st_size / (1024 * 1024)
    print(f"Optimized size: {new_mb:.2f} MB")


def main() -> None:
    parser = argparse.ArgumentParser(description="Daily automated Hinglish Shorts video factory.")
    src_group = parser.add_mutually_exclusive_group()
    src_group.add_argument("--script", type=Path, help="Path to an existing scene-wise JSON script.")
    src_group.add_argument("--generate", action="store_true", help="Auto-generate a fresh script via Gemini/OpenAI API.")
    parser.add_argument("--topic", help="Optional topic prompt when using --generate.")
    parser.add_argument("--slot", choices=["auto", "morning", "afternoon"], default="auto", help="Daily schedule slot (morning=1 AM IST, afternoon=11 AM IST).")
    parser.add_argument("--provider", choices=["auto", "gemini", "openai"], default="auto")
    parser.add_argument(
        "--style",
        choices=["rotate", MYTHIC_STYLE] + ALL_STYLES,
        help="Visual style slug, 'mythic-cinema-reel' (if suitable & quota available), or 'rotate' daily.",
    )
    parser.add_argument(
        "--plates-dir",
        type=Path,
        help="Optional directory of pre-staged 4:3 images for mythic-cinema-reel (bypasses Gemini Image API quota).",
    )
    parser.add_argument("--force-mythic", action="store_true", help="Force mythic-cinema-reel even if topic heuristic flags it as science/tech.")
    parser.add_argument("--tts-engine", choices=["gemini", "edgetts"], help="Override TTS engine (default: gemini).")
    parser.add_argument("--voice", help="Override voice (Gemini: Charon/Puck/Orus/Kore/Aoede; EdgeTTS: hi-IN-MadhurNeural).")
    parser.add_argument("--caption-engine", choices=["auto", "edgetts", "whisper"], help="Override word timestamp engine.")
    parser.add_argument("--quality", choices=["draft", "standard", "high"], help="Override render quality (HyperFrames).")
    parser.add_argument("--fps", type=int, help="Override output FPS (default 30; 24 for mythic-cinema-reel).")
    parser.add_argument("--workers", type=int, default=4, help="Parallel render workers for Playwright canvas styles.")
    parser.add_argument("--max-mb", type=float, default=None, help="Optional size cap (MB) to re-encode below; unset keeps full quality.")
    parser.add_argument("--skip-check", action="store_true", help="Skip hyperframes lint/check step.")
    parser.add_argument("--skip-render", action="store_true", help="Build project and audio only, skip MP4 render.")
    parser.add_argument("--snapshot", action="store_true", help="Capture key-frame QA snapshots.")
    args = parser.parse_args()

    cfg = load_json(CONFIG_PATH, {})
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    PROJECTS_DIR.mkdir(parents=True, exist_ok=True)

    style_choice = args.style or cfg.get("video", {}).get("style", "rotate")
    active_slot = resolve_slot(args.slot)

    # Step 1: Script
    if args.script:
        script_path = args.script.resolve()
        if not script_path.exists():
            print(f"Script not found: {script_path}", file=sys.stderr)
            sys.exit(1)
        script = validate_script(load_json(script_path, {}))
        active_slot = script.get("slot") or active_slot
    else:
        script_path = generate_script(topic=args.topic, provider=args.provider, slot=active_slot)
        script = validate_script(load_json(script_path, {}))

    # Step 1b: Resolve visual style with smart mythic-cinema-reel suitability gating
    style_note = ""
    mythic_suitable, mythic_reason = is_mythic_suitable(script)
    recent_style = None
    if TRACKER_JSON.exists():
        try:
            tr = json.loads(TRACKER_JSON.read_text(encoding="utf-8"))
            if tr:
                recent_style = tr[0].get("style")
        except Exception:
            pass

    auto_prefer = bool(cfg.get("video", {}).get("mythic_auto_prefer", False))
    tech_auto_prefer = bool(cfg.get("video", {}).get("tech_hybrid_auto_prefer", True))
    tech_suitable, tech_reason = is_tech_hybrid_suitable(script)
    if style_choice == "rotate":
        if auto_prefer and mythic_suitable and recent_style != MYTHIC_STYLE:
            style_slug = MYTHIC_STYLE
            print(f"Smart style match: {MYTHIC_STYLE} ({mythic_reason})")
        elif tech_auto_prefer and tech_suitable and recent_style != TECH_HYBRID_STYLE:
            style_slug = TECH_HYBRID_STYLE
            print(f"Smart style match: {TECH_HYBRID_STYLE} ({tech_reason})")
        else:
            style_slug = pick_next_style(HISTORY_PATH, TRACKER_JSON)
            if mythic_suitable and recent_style == MYTHIC_STYLE:
                print(f"Skipping back-to-back {MYTHIC_STYLE}; rotating to {style_slug}")
            elif tech_suitable and recent_style == TECH_HYBRID_STYLE:
                print(f"Skipping back-to-back {TECH_HYBRID_STYLE}; rotating to {style_slug}")
    elif style_choice == MYTHIC_STYLE:
        if not mythic_suitable and not args.force_mythic and not args.plates_dir:
            style_slug = MYTHIC_FALLBACK_STYLE
            style_note = (
                f"Requested {MYTHIC_STYLE}, but script did not fit mythic/folklore style "
                f"({mythic_reason}). Switched to {MYTHIC_FALLBACK_STYLE} (use --force-mythic to override)."
            )
            print(f"NOTE: {style_note}")
        else:
            style_slug = MYTHIC_STYLE
    else:
        style_slug = style_choice
    print(f"Selected visual style: {style_slug} | slot: {active_slot}")

    date_prefix = script.get("date_ist") or ist_today_str()
    run_id = f"{date_prefix}_{active_slot}_{script['slug']}"
    work_dir = PROJECTS_DIR / run_id
    comp_dir = work_dir / "composition"
    work_dir.mkdir(parents=True, exist_ok=True)

    print(f"\n=== Building Short [{active_slot}]: {script['title']} ({len(script['scenes'])} scenes, style={style_slug}) ===")

    # Step 2 & 3: Audio, TTS, Timestamps, SFX/BGM Mix
    timeline = build_audio_pipeline(
        script=script,
        work_dir=work_dir,
        cfg=cfg,
        voice_override=args.voice,
        caption_engine_override=args.caption_engine,
        tts_engine_override=args.tts_engine,
    )
    timeline["style"] = style_slug
    timeline["domain"] = script.get("domain", script.get("category", "TECHNOLOGY"))
    timeline["slot"] = active_slot
    timeline["creative_style"] = script.get("creative_style", "EDUCATIONAL")
    if timeline.get("scenes") and script.get("cta_text"):
        timeline["scenes"][-1].setdefault("cta_text", script["cta_text"])

    # Step 4: Build Composition (mythic-cinema-reel, tech-hybrid-reel, Lemo-Opuscar Canvas/SVG, or HyperFrames)
    mythic_plates: list[Path] = []
    if style_slug == MYTHIC_STYLE:
        ok, mythic_plates, note = generate_mythic_plates(
            timeline=timeline,
            plates_dir=work_dir / "plates",
            prestaged_dir=args.plates_dir.resolve() if args.plates_dir else None,
        )
        if not ok:
            style_note = note
            style_slug = MYTHIC_FALLBACK_STYLE
            timeline["style"] = style_slug
            print(f"\n[fallback] Switching to '{style_slug}' cleanly so daily run succeeds.\n  Reason: {style_note}\n")
        elif note:
            style_note = note

    use_mythic = style_slug == MYTHIC_STYLE
    use_tech_hybrid = style_slug == TECH_HYBRID_STYLE
    use_canvas = use_mythic or use_tech_hybrid or (style_slug in CANVAS_STYLES)
    if use_mythic:
        build_mythic_project(timeline=timeline, project_dir=comp_dir, cfg=cfg, plate_paths=mythic_plates)
    elif use_tech_hybrid:
        build_tech_hybrid_project(timeline=timeline, project_dir=comp_dir, cfg=cfg)
    elif use_canvas:
        build_styled_project(timeline=timeline, project_dir=comp_dir, cfg=cfg, style_slug=style_slug)
    else:
        build_hyperframes_project(timeline=timeline, project_dir=comp_dir, cfg=cfg)
        if not args.skip_check:
            print("\nValidating composition with hyperframes lint...")
            run_cmd(["hyperframes", "lint", "."], cwd=comp_dir, check=False)

    # Optional QA Snapshots
    if args.snapshot:
        snap_dir = OUTPUT_DIR / f"{run_id}_snapshots"
        snap_dir.mkdir(parents=True, exist_ok=True)
        if use_canvas:
            dur = float(timeline["total_duration"])
            times = [0.0, round(dur * 0.22, 1), round(dur * 0.50, 1), round(dur * 0.78, 1), round(max(0.5, dur - 0.5), 1)]
            run_cmd(
                ["node", str(RENDER_MJS), str(comp_dir), "--stills", ",".join(map(str, times)), "--stills-dir", str(snap_dir)],
                check=False,
            )
        else:
            run_cmd(["hyperframes", "snapshot", ".", "--output", str(snap_dir)], cwd=comp_dir, check=False)

    # Copy SRT, Metadata JSON, Upload Kit, and A-J Production Kit to output/
    out_mp4 = OUTPUT_DIR / f"{run_id}.mp4"
    out_srt = OUTPUT_DIR / f"{run_id}.srt"
    out_meta = OUTPUT_DIR / f"{run_id}_meta.json"
    out_kit = OUTPUT_DIR / f"{run_id}_UPLOAD_KIT.txt"
    out_prod_kit = OUTPUT_DIR / f"{run_id}_PRODUCTION_KIT.md"
    shutil.copy2(timeline["srt_path"], out_srt)

    dedup_decision = (script.get("duplication_audit") or {}).get("decision", "PASS")
    meta = {
        "title": script["title"],
        "alt_titles": script.get("alt_titles", []),
        "slug": script["slug"],
        "date_ist": date_prefix,
        "slot": active_slot,
        "domain": script.get("domain", script.get("category", "tech")),
        "creative_style": script.get("creative_style", "EDUCATIONAL"),
        "audience_level": script.get("audience_level", "all"),
        "duplication_decision": dedup_decision,
        "cta_text": script.get("cta_text", ""),
        "source_urls": script.get("source_urls", []),
        "episode_tag": script.get("episode_tag"),
        "category": script.get("category"),
        "style": style_slug,
        "style_note": style_note,
        "description": script.get("description", ""),
        "hashtags": script.get("hashtags", []),
        "pinned_comment": script.get("pinned_comment", ""),
        "keywords": script.get("keywords", []),
        "duration_sec": timeline["total_duration"],
        "tts_engine": timeline.get("tts_engine"),
        "voice": timeline["voice"],
        "caption_engine": timeline["caption_engine"],
        "bgm": timeline["bgm"],
        "scene_count": len(script["scenes"]),
        "script_path": str(script_path),
        "video_path": str(out_mp4),
        "srt_path": str(out_srt),
        "upload_kit_path": str(out_kit),
        "production_kit_path": str(out_prod_kit),
        "created_at": dt.datetime.now(dt.timezone.utc).isoformat(),
    }
    save_json(out_meta, meta)
    write_upload_kit(run_id, meta, out_kit)
    write_production_kit(run_id, meta, script, out_prod_kit)

    if args.skip_render:
        print(f"\nProject prepared (render skipped): {comp_dir}")
        print(f"Upload Kit:     {out_kit}")
        print(f"Production Kit: {out_prod_kit}")
        return

    # Step 5: Render MP4 (mythic-cinema-reel defaults to cinematic 24 fps)
    fps = args.fps or (MYTHIC_FPS if use_mythic else int(cfg.get("video", {}).get("fps", 30)))
    width = int(cfg.get("video", {}).get("width", 1080))
    height = int(cfg.get("video", {}).get("height", 1920))
    quality = args.quality or cfg.get("video", {}).get("quality", "high")
    print(f"\nRendering {out_mp4.name} [{style_slug}] ({width}x{height} @ {fps} fps, quality={quality})...")

    try:
        if use_canvas:
            silent_mp4 = work_dir / "video_silent.mp4"
            run_cmd([
                "node", str(RENDER_MJS), str(comp_dir),
                "--fps", str(fps), "--workers", str(args.workers),
                "--size", f"{width}x{height}", "--out", str(silent_mp4),
            ])
            run_cmd([
                "ffmpeg", "-y", "-loglevel", "error",
                "-i", str(silent_mp4), "-i", str(timeline["master_audio"]),
                "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
                "-shortest", "-movflags", "+faststart", str(out_mp4),
            ])
            silent_mp4.unlink(missing_ok=True)
        else:
            run_cmd(
                ["hyperframes", "render", "--fps", str(fps), "--quality", quality, "--no-browser-gpu", "--output", str(out_mp4)],
                cwd=comp_dir,
            )
        if args.max_mb is not None:
            ensure_under_20mb(out_mp4, max_mb=args.max_mb)
    except Exception as exc:
        meta["status"] = "FAILED"
        upsert_entry({
            "id": run_id,
            "date": date_prefix,
            "slot": active_slot,
            "episode": script.get("episode_tag", "TECH EXPLAINER"),
            "status": "FAILED",
            "style": style_slug,
            "creative_style": script.get("creative_style", ""),
            "domain": script.get("domain", ""),
            "dedup_decision": dedup_decision,
            "title": script["title"],
            "category": script.get("category", "tech"),
            "duration_sec": round(timeline["total_duration"], 2),
            "size_mb": "",
            "tts_engine": timeline.get("tts_engine"),
            "voice": timeline["voice"],
            "video_path": "",
            "upload_kit_path": str(out_kit),
            "production_kit_path": str(out_prod_kit),
            "srt_path": str(out_srt),
            "hashtags": " ".join(script.get("hashtags", [])),
            "uploaded_url": "",
            "error": str(exc)[:200],
        })
        update_content_db(run_id, meta, script)
        raise

    size_mb = out_mp4.stat().st_size / (1024 * 1024)

    # Step 6: Automated QC gate (anything2explainer-inspired rules)
    out_qc = OUTPUT_DIR / f"{run_id}_qc.json"
    qc_report = run_qc(video_path=out_mp4, script=script, timeline=timeline, out_json=out_qc)
    qc_summary = format_qc_summary(qc_report)
    meta["status"] = "READY"
    meta["qc_overall"] = qc_report["overall"]
    meta["qc_summary"] = qc_summary
    meta["qc_path"] = str(out_qc)
    save_json(out_meta, meta)
    write_upload_kit(run_id, meta, out_kit)
    write_production_kit(run_id, meta, script, out_prod_kit)
    print(f"\n=== QC CHECK: {qc_summary} ===")
    for item in qc_report["checks"]:
        print(f"  [{item['status']:4s}] {item['rule']:18s} — {item['detail']}")

    upsert_entry({
        "id": run_id,
        "date": date_prefix,
        "slot": active_slot,
        "episode": script.get("episode_tag", "TECH EXPLAINER"),
        "status": "READY",
        "style": style_slug,
        "creative_style": script.get("creative_style", ""),
        "domain": script.get("domain", ""),
        "dedup_decision": dedup_decision,
        "title": script["title"],
        "category": script.get("category", "tech"),
        "duration_sec": round(timeline["total_duration"], 2),
        "size_mb": round(size_mb, 2),
        "tts_engine": timeline.get("tts_engine"),
        "voice": timeline["voice"],
        "video_path": str(out_mp4),
        "upload_kit_path": str(out_kit),
        "production_kit_path": str(out_prod_kit),
        "srt_path": str(out_srt),
        "hashtags": " ".join(script.get("hashtags", [])),
        "uploaded_url": "",
        "error": "",
    })
    update_content_db(run_id, meta, script)
    print("\n=== DONE ===")
    print(f"Slot/Style:     {active_slot} | {style_slug} ({script.get('creative_style', '')})")
    print(f"Domain:         {script.get('domain', '')}")
    print(f"Dedup Audit:    {dedup_decision}")
    print(f"Video:          {out_mp4} ({size_mb:.2f} MB, {timeline['total_duration']:.1f}s)")
    print(f"QC Report:      {out_qc} [{qc_report['overall']}]")
    print(f"Upload Kit:     {out_kit}")
    print(f"Production Kit: {out_prod_kit}")
    print(f"Captions:       {out_srt}")
    print(f"Metadata:       {out_meta}")
    print(f"Tracker & DB:   {ROOT / 'TRACKER.md'} | {ROOT / 'content_db'}")


if __name__ == "__main__":
    main()
