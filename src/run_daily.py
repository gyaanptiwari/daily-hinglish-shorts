"""End-to-end daily Hinglish Shorts factory CLI.

Pipeline:
  1. Generate fresh scene-wise script via Gemini/OpenAI API (or load --script JSON)
  2. Synthesize per-scene EdgeTTS voiceover + word timestamps (EdgeTTS or Whisper)
  3. Trim silence tightly, place cut SFX, mix ducked ambient BGM, normalize to -14 LUFS
  4. Build self-contained 1080x1920 HyperFrames composition with GSAP animations & karaoke captions
  5. Run `hyperframes lint` + render final MP4 + export SRT & upload metadata JSON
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
from generate_audio import build_audio_pipeline
from generate_script import generate_script, load_json, save_json, validate_script

CONFIG_PATH = ROOT / "config.json"
OUTPUT_DIR = ROOT / "output"
PROJECTS_DIR = ROOT / "projects"


def run_cmd(cmd: list[str], cwd: Path | None = None, check: bool = True) -> subprocess.CompletedProcess:
    print(f"$ {' '.join(cmd)}")
    return subprocess.run(cmd, cwd=str(cwd) if cwd else None, check=check)


def main() -> None:
    parser = argparse.ArgumentParser(description="Daily automated Hinglish Shorts video factory.")
    src_group = parser.add_mutually_exclusive_group()
    src_group.add_argument("--script", type=Path, help="Path to an existing scene-wise JSON script.")
    src_group.add_argument("--generate", action="store_true", help="Auto-generate a fresh script via Gemini/OpenAI API.")
    parser.add_argument("--topic", help="Optional topic prompt when using --generate.")
    parser.add_argument("--provider", choices=["auto", "gemini", "openai"], default="auto")
    parser.add_argument("--tts-engine", choices=["gemini", "edgetts"], help="Override TTS engine (default: gemini).")
    parser.add_argument("--voice", help="Override voice (Gemini: Charon/Puck/Orus/Kore/Aoede; EdgeTTS: hi-IN-MadhurNeural).")
    parser.add_argument("--caption-engine", choices=["auto", "edgetts", "whisper"], help="Override word timestamp engine.")
    parser.add_argument("--quality", choices=["draft", "standard", "high"], help="Override HyperFrames render quality.")
    parser.add_argument("--fps", type=int, help="Override output FPS (default 30).")
    parser.add_argument("--skip-check", action="store_true", help="Skip hyperframes lint/check step.")
    parser.add_argument("--skip-render", action="store_true", help="Build project and audio only, skip MP4 render.")
    parser.add_argument("--snapshot", action="store_true", help="Capture key-frame PNG snapshots for visual QA.")
    args = parser.parse_args()

    cfg = load_json(CONFIG_PATH, {})
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    PROJECTS_DIR.mkdir(parents=True, exist_ok=True)

    # Step 1: Script
    if args.script:
        script_path = args.script.resolve()
        if not script_path.exists():
            print(f"Script not found: {script_path}", file=sys.stderr)
            sys.exit(1)
        script = validate_script(load_json(script_path, {}))
    else:
        script_path = generate_script(topic=args.topic, provider=args.provider)
        script = validate_script(load_json(script_path, {}))

    date_prefix = dt.date.today().isoformat()
    run_id = f"{date_prefix}_{script['slug']}"
    work_dir = PROJECTS_DIR / run_id
    hf_dir = work_dir / "composition"
    work_dir.mkdir(parents=True, exist_ok=True)

    print(f"\n=== Building Short: {script['title']} ({len(script['scenes'])} scenes) ===")

    # Step 2 & 3: Audio, TTS, Timestamps, SFX/BGM Mix
    timeline = build_audio_pipeline(
        script=script,
        work_dir=work_dir,
        cfg=cfg,
        voice_override=args.voice,
        caption_engine_override=args.caption_engine,
        tts_engine_override=args.tts_engine,
    )

    # Step 4: Build HyperFrames Composition
    build_hyperframes_project(timeline=timeline, project_dir=hf_dir, cfg=cfg)

    # Optional: Lint / Validate composition
    if not args.skip_check:
        print("\nValidating composition with hyperframes lint...")
        res = run_cmd(["hyperframes", "lint", "."], cwd=hf_dir, check=False)
        if res.returncode != 0:
            print("WARN: hyperframes lint reported issues (continuing).", file=sys.stderr)

    # Optional QA Snapshots
    if args.snapshot:
        snap_dir = OUTPUT_DIR / f"{run_id}_snapshots"
        snap_dir.mkdir(parents=True, exist_ok=True)
        run_cmd(["hyperframes", "snapshot", ".", "--output", str(snap_dir)], cwd=hf_dir, check=False)

    # Copy SRT, Metadata JSON, and Upload Kit to output/
    from tracker import upsert_entry, write_upload_kit

    out_mp4 = OUTPUT_DIR / f"{run_id}.mp4"
    out_srt = OUTPUT_DIR / f"{run_id}.srt"
    out_meta = OUTPUT_DIR / f"{run_id}_meta.json"
    out_kit = OUTPUT_DIR / f"{run_id}_UPLOAD_KIT.txt"
    shutil.copy2(timeline["srt_path"], out_srt)

    meta = {
        "title": script["title"],
        "alt_titles": script.get("alt_titles", []),
        "slug": script["slug"],
        "episode_tag": script.get("episode_tag"),
        "category": script.get("category"),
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
        "created_at": dt.datetime.now(dt.timezone.utc).isoformat(),
    }
    save_json(out_meta, meta)
    write_upload_kit(run_id, meta, out_kit)

    if args.skip_render:
        print(f"\nProject prepared (render skipped): {hf_dir}")
        print(f"Upload Kit: {out_kit}")
        return

    # Step 5: Render MP4 with HyperFrames
    fps = args.fps or int(cfg.get("video", {}).get("fps", 30))
    quality = args.quality or cfg.get("video", {}).get("quality", "standard")
    print(f"\nRendering {out_mp4.name} ({fps} fps, quality={quality})...")
    try:
        run_cmd(
            [
                "hyperframes",
                "render",
                "--fps",
                str(fps),
                "--quality",
                quality,
                "--no-browser-gpu",
                "--output",
                str(out_mp4),
            ],
            cwd=hf_dir,
        )
    except Exception as exc:
        upsert_entry({
            "id": run_id,
            "date": date_prefix,
            "episode": script.get("episode_tag", "DAILY FACT"),
            "status": "FAILED",
            "title": script["title"],
            "category": script.get("category", "science"),
            "duration_sec": round(timeline["total_duration"], 2),
            "size_mb": "",
            "tts_engine": timeline.get("tts_engine"),
            "voice": timeline["voice"],
            "video_path": "",
            "upload_kit_path": str(out_kit),
            "srt_path": str(out_srt),
            "hashtags": " ".join(script.get("hashtags", [])),
            "uploaded_url": "",
            "error": str(exc)[:200],
        })
        raise

    size_mb = out_mp4.stat().st_size / (1024 * 1024)
    upsert_entry({
        "id": run_id,
        "date": date_prefix,
        "episode": script.get("episode_tag", "DAILY FACT"),
        "status": "READY",
        "title": script["title"],
        "category": script.get("category", "science"),
        "duration_sec": round(timeline["total_duration"], 2),
        "size_mb": round(size_mb, 2),
        "tts_engine": timeline.get("tts_engine"),
        "voice": timeline["voice"],
        "video_path": str(out_mp4),
        "upload_kit_path": str(out_kit),
        "srt_path": str(out_srt),
        "hashtags": " ".join(script.get("hashtags", [])),
        "uploaded_url": "",
        "error": "",
    })
    print("\n=== DONE ===")
    print(f"Video:      {out_mp4} ({size_mb:.2f} MB, {timeline['total_duration']:.1f}s)")
    print(f"Upload Kit: {out_kit}")
    print(f"Captions:   {out_srt}")
    print(f"Metadata:   {out_meta}")
    print(f"Tracker:    {ROOT / 'TRACKER.md'} | {ROOT / 'tracker.csv'}")


if __name__ == "__main__":
    main()
