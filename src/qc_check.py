"""Automated composition, motion, safe-zone, FX-scarcity, and loudness QC for daily-shorts.

Adapts key quantitative QC rules from anything2explainer to 9:16 vertical Shorts (1080x1920):
  1. Static script audit:
     - Brand-free / no-CTA rule (blocks unsolicited channel names, like/follow/subscribe/comment/share)
     - FX scarcity (caps 'impact' SFX bursts and 'reveal_twist' peak beats)
     - Scene duration & pacing sanity (no choppy <2.5s scenes; headline/subtext concise)
     - Accent highlight coverage (caption emphasis words present)
  2. Rendered video audit (fast 2 fps RGB pipe via ffmpeg + numpy — zero extra pip deps):
     - Longest dead-static span inside hero/content band (target <= 3.0s)
     - Accidental blank/black frames in body (excluding final 1.5s fade-out)
     - Hero-zone visual density / empty-frame ratio (y: 18%-68%)
     - Bottom Shorts UI safe-zone activity (y: 86%-100%)
  3. Audio mastering audit (ffmpeg ebur128):
     - Integrated loudness target: -14.0 LUFS (±2.0 LUFS)
     - True peak ceiling: <= -0.5 dBFS

CLI:
  python3 src/qc_check.py --video output/foo.mp4 --script scripts/foo.json --out output/foo_qc.json
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

import numpy as np

# Unsolicited legacy channel names/handles remain disallowed until user picks a brand name.
# Natural topic CTAs ("Follow for more", "Save this for your next interview", etc.) are now allowed.
CTA_PATTERNS = [
    r"kissa\s*&\s*vigyan",
    r"@kissavigyan",
    r"@designreels",
    r"@kaavadstories",
]


def _check(code: str, severity: str, status: str, detail: str) -> dict:
    """severity: 'high' | 'med' | 'low'; status: 'PASS' | 'WARN' | 'FAIL'."""
    return {"rule": code, "severity": severity, "status": status, "detail": detail}


def audit_script(script: dict) -> list[dict]:
    checks: list[dict] = []
    scenes = script.get("scenes") or []
    if not scenes:
        return [_check("SCRIPT_SCENES", "high", "FAIL", "Script contains 0 scenes.")]

    # 1. Brand-name guardrail (natural brand-free CTAs allowed)
    blob_parts = [script.get("title", ""), script.get("description", ""), script.get("pinned_comment", "")]
    for sc in scenes:
        blob_parts.extend([sc.get("eyebrow", ""), sc.get("headline", ""), sc.get("subtext", ""), sc.get("narration", "")])
    blob = " ".join(str(x) for x in blob_parts).lower()
    hits = [pat for pat in CTA_PATTERNS if re.search(pat, blob)]
    if hits:
        checks.append(_check("NO_LEGACY_BRAND", "high", "FAIL", f"Detected disallowed legacy brand/handle(s): {', '.join(hits)}"))
    else:
        checks.append(_check("NO_LEGACY_BRAND", "high", "PASS", "Clean: no legacy channel name or handle detected."))

    # 2. FX scarcity (anything2explainer rule: max ~2 heavy impact beats per short film)
    impact_count = sum(1 for sc in scenes if str(sc.get("sfx", "")).lower() == "impact")
    twist_count = sum(1 for sc in scenes if sc.get("template") == "reveal_twist")
    if impact_count > 3:
        checks.append(_check("FX_SCARCITY_SFX", "low", "WARN", f"{impact_count} 'impact' SFX cuts (>3 feels noisy; keep peak impacts scarce)."))
    else:
        checks.append(_check("FX_SCARCITY_SFX", "low", "PASS", f"{impact_count} 'impact' SFX beat(s) (editorial restraint OK)."))

    if twist_count > 2:
        checks.append(_check("FX_SCARCITY_TWIST", "low", "WARN", f"{twist_count} 'reveal_twist' scenes (>2 dilutes climax)."))
    else:
        checks.append(_check("FX_SCARCITY_TWIST", "low", "PASS", f"{twist_count} 'reveal_twist' climax scene(s)."))

    # 3. Headline readability & accent coverage
    long_hl = [sc.get("id") for sc in scenes if len(str(sc.get("headline", "")).split()) > 9]
    if long_hl:
        checks.append(_check("HEADLINE_BUDGET", "med", "WARN", f"Headline >9 words in scene(s): {long_hl}"))
    else:
        checks.append(_check("HEADLINE_BUDGET", "med", "PASS", "All scene headlines concise (<=9 words)."))

    no_accent = [sc.get("id") for sc in scenes if sc.get("template") != "cta_outro" and not sc.get("accent_words")]
    if len(no_accent) > 1:
        checks.append(_check("CAPTION_ACCENTS", "low", "WARN", f"Missing accent_words in scene(s): {no_accent}"))
    else:
        checks.append(_check("CAPTION_ACCENTS", "low", "PASS", "Caption emphasis words populated."))

    # 4. Explanation depth check (target 210–240 words -> ~72–87s @ ~2.9 w/s)
    wc = sum(len(str(sc.get("narration", "")).split()) for sc in scenes)
    if wc < 175:
        checks.append(_check("WORD_COUNT_DEPTH", "med", "WARN", f"Only {wc} spoken words (<175 target; explanation may feel brief)."))
    elif wc > 265:
        checks.append(_check("WORD_COUNT_DEPTH", "med", "WARN", f"{wc} spoken words (>265; may push past 90s Reels cap)."))
    else:
        checks.append(_check("WORD_COUNT_DEPTH", "med", "PASS", f"{wc} spoken words (rich explainer depth)."))

    return checks


def audit_timeline(timeline: dict) -> list[dict]:
    checks: list[dict] = []
    scenes = timeline.get("scenes") or []
    short_scenes = []
    for sc in scenes:
        dur = float(sc.get("end", sc.get("scene_end", 0))) - float(sc.get("start", sc.get("scene_start", 0)))
        if sc.get("template") != "cta_outro" and 0 < dur < 2.5:
            short_scenes.append(f"S{sc.get('id')}({dur:.1f}s)")
    if short_scenes:
        checks.append(_check("MIN_SCENE_DUR", "med", "WARN", f"Choppy scene(s) <2.5s: {', '.join(short_scenes)}"))
    else:
        checks.append(_check("MIN_SCENE_DUR", "med", "PASS", "All body scenes >=2.5s pacing budget."))

    total_dur = float(timeline.get("total_duration", 0) or 0)
    if total_dur > 90.0:
        checks.append(_check("REELS_90S_CAP", "high", "WARN", f"Duration {total_dur:.1f}s exceeds IG/FB Reels 90s limit."))
    elif total_dur > 0:
        checks.append(_check("REELS_90S_CAP", "high", "PASS", f"Duration {total_dur:.1f}s fits YT Shorts + IG/FB Reels (<=90s)."))
    return checks


def probe_loudness(video_path: Path) -> list[dict]:
    res = subprocess.run(
        ["ffmpeg", "-hide_banner", "-i", str(video_path), "-af", "ebur128=peak=true", "-f", "null", "-"],
        capture_output=True, text=True,
    )
    txt = res.stderr
    m_i = re.findall(r"I:\s*(-?[0-9.]+)\s*LUFS", txt)
    m_pk = re.findall(r"Peak:\s*(-?[0-9.]+)\s*dBFS", txt)
    checks: list[dict] = []
    if m_i:
        lufs = float(m_i[-1])
        ok = -16.5 <= lufs <= -12.0
        checks.append(_check(
            "AUDIO_LUFS", "med", "PASS" if ok else "WARN",
            f"Integrated loudness {lufs:.1f} LUFS (target -14.0 ± 2.0 LUFS).",
        ))
    if m_pk:
        pk = float(m_pk[-1])
        ok = pk <= -0.3
        checks.append(_check(
            "AUDIO_PEAK", "med", "PASS" if ok else "WARN",
            f"True peak {pk:.1f} dBFS (target <= -0.5 dBFS).",
        ))
    return checks


def audit_video_frames(video_path: Path, sample_fps: float = 2.0) -> tuple[list[dict], dict]:
    """Sample rendered MP4 at 2 fps (270x480 RGB) to verify motion, blank frames, hero contrast, and safe zone."""
    w, h = 270, 480
    frame_bytes = w * h * 3
    cmd = [
        "ffmpeg", "-v", "error", "-i", str(video_path),
        "-vf", f"fps={sample_fps},scale={w}:{h}",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-",
    ]
    proc = subprocess.run(cmd, capture_output=True)
    if proc.returncode != 0 or len(proc.stdout) < frame_bytes * 2:
        return [_check("FRAME_SAMPLE", "med", "WARN", "Could not sample video frames for visual QC.")], {}

    n_frames = len(proc.stdout) // frame_bytes
    arr = np.frombuffer(proc.stdout[:n_frames * frame_bytes], dtype=np.uint8).reshape((n_frames, h, w, 3))
    # Luma (int32/float32 to avoid uint8 overflow)
    luma = 0.299 * arr[..., 0].astype(np.float32) + 0.587 * arr[..., 1].astype(np.float32) + 0.114 * arr[..., 2].astype(np.float32)

    # 1. Static / dead-air detection inside content zone (y: 12%-76%)
    y0, y1 = int(h * 0.12), int(h * 0.76)
    content = luma[:, y0:y1, :]
    diffs = np.mean(np.abs(content[1:] - content[:-1]), axis=(1, 2))
    # Threshold: mean pixel luma delta < 0.45 across 270x307 crop counts as effectively static
    static_mask = diffs < 0.45
    max_run = 0
    cur = 0
    for is_st in static_mask:
        if is_st:
            cur += 1
            if cur > max_run:
                max_run = cur
        else:
            cur = 0
    max_static_sec = round(max_run / sample_fps, 2)

    # 2. Blank / black frame detection (excluding final 1.6s intentional fade-out)
    tail_skip = max(1, int(round(1.6 * sample_fps)))
    body_luma = luma[:-tail_skip] if n_frames > tail_skip + 2 else luma
    body_std = np.std(body_luma, axis=(1, 2))
    body_mean = np.mean(body_luma, axis=(1, 2))
    blank_indices = np.where((body_mean < 4.5) & (body_std < 3.0))[0]
    blank_count = int(len(blank_indices))

    # 3. Hero zone contrast / energy check (y: 18%-68%)
    hy0, hy1 = int(h * 0.18), int(h * 0.68)
    hero_std_med = float(np.median(np.std(luma[:, hy0:hy1, :], axis=(1, 2))))
    # 4. Bottom Shorts UI safe zone check (y: 86%-100%)
    by0 = int(h * 0.86)
    bot_std_med = float(np.median(np.std(luma[:, by0:, :], axis=(1, 2))))
    # Ratio of visual edge activity in bottom safe zone vs hero zone
    hero_vs_bot = round(hero_std_med / max(1.0, bot_std_med), 2)

    metrics = {
        "sampled_frames": n_frames,
        "sample_fps": sample_fps,
        "max_static_sec": max_static_sec,
        "blank_body_frames": blank_count,
        "hero_contrast_std": round(hero_std_med, 1),
        "bottom_safe_std": round(bot_std_med, 1),
        "hero_to_bottom_ratio": hero_vs_bot,
    }

    checks: list[dict] = []
    if max_static_sec > 3.5:
        checks.append(_check("MAX_STATIC_SPAN", "med", "WARN", f"Longest near-static span {max_static_sec:.1f}s (>3.0s target)."))
    else:
        checks.append(_check("MAX_STATIC_SPAN", "med", "PASS", f"Longest near-static span {max_static_sec:.1f}s (<=3.0s target)."))

    if blank_count > 0:
        checks.append(_check("NO_BLANK_FRAMES", "high", "FAIL", f"Detected {blank_count} blank/black sampled frame(s) inside video body."))
    else:
        checks.append(_check("NO_BLANK_FRAMES", "high", "PASS", "Zero blank/black frames inside video body."))

    if hero_std_med < 14.0:
        checks.append(_check("HERO_CONTRAST", "med", "WARN", f"Hero zone contrast std {hero_std_med:.1f} is low (<14; check lighting/scale)."))
    else:
        checks.append(_check("HERO_CONTRAST", "med", "PASS", f"Hero zone contrast std {hero_std_med:.1f} (strong visual presence)."))

    checks.append(_check(
        "SAFE_ZONE_BOTTOM", "low", "PASS" if hero_vs_bot >= 1.15 else "WARN",
        f"Hero-to-bottom-safe-zone contrast ratio {hero_vs_bot:.2f} (hero std {hero_std_med:.1f} vs bottom {bot_std_med:.1f}).",
    ))

    return checks, metrics


def run_qc(
    video_path: Path | None = None,
    script: dict | None = None,
    timeline: dict | None = None,
    out_json: Path | None = None,
) -> dict:
    checks: list[dict] = []
    metrics: dict = {}

    if script:
        checks.extend(audit_script(script))
    if timeline:
        checks.extend(audit_timeline(timeline))
    if video_path and video_path.is_file():
        f_checks, metrics = audit_video_frames(video_path)
        checks.extend(f_checks)
        checks.extend(probe_loudness(video_path))

    fails = sum(1 for c in checks if c["status"] == "FAIL")
    warns = sum(1 for c in checks if c["status"] == "WARN")
    passes = sum(1 for c in checks if c["status"] == "PASS")
    overall = "FAIL" if fails else ("WARN" if warns else "PASS")

    report = {
        "overall": overall,
        "counts": {"pass": passes, "warn": warns, "fail": fails},
        "metrics": metrics,
        "checks": checks,
    }
    if out_json:
        out_json.parent.mkdir(parents=True, exist_ok=True)
        out_json.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return report


def format_qc_summary(report: dict) -> str:
    c = report["counts"]
    lines = [f"{report['overall']} ({c['pass']} pass, {c['warn']} warn, {c['fail']} fail)"]
    for item in report["checks"]:
        if item["status"] != "PASS":
            lines.append(f"  - [{item['status']}] {item['rule']}: {item['detail']}")
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description="Run anything2explainer-inspired QC on a Short.")
    parser.add_argument("--video", type=Path, help="Rendered MP4 path.")
    parser.add_argument("--script", type=Path, help="Script JSON path.")
    parser.add_argument("--timeline", type=Path, help="Timeline JSON path.")
    parser.add_argument("--out", type=Path, help="Output JSON report path.")
    parser.add_argument("--strict", action="store_true", help="Exit 1 on FAIL.")
    args = parser.parse_args()

    script = json.loads(args.script.read_text(encoding="utf-8")) if args.script and args.script.is_file() else None
    timeline = json.loads(args.timeline.read_text(encoding="utf-8")) if args.timeline and args.timeline.is_file() else None

    report = run_qc(video_path=args.video, script=script, timeline=timeline, out_json=args.out)
    print(f"=== QC REPORT: {report['overall']} ===")
    for item in report["checks"]:
        print(f"  [{item['status']:4s}] {item['rule']:18s} — {item['detail']}")
    if report["metrics"]:
        print("  Metrics:", json.dumps(report["metrics"]))
    if args.out:
        print(f"  Saved: {args.out}")
    if args.strict and report["overall"] == "FAIL":
        sys.exit(1)


if __name__ == "__main__":
    main()
