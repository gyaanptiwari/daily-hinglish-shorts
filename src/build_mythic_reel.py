"""Mythic Cinema Reel (mythic-cinema-reel) style module for daily-hinglish-shorts.

Models the vertical 9:16 letterboxed storytelling format:
  - Outer matte: #090A19 deep midnight navy-black
  - Top header: persistent 2-line italic hook (Line 1 #F5F0E4 cream, Line 2 #EEC649 gold)
  - Central 4:3 window: edge-to-edge 1080x813 (y: 541-1354) @ 24 fps
  - Subtitles: minimalist single-line sentence-case sans beneath the 4:3 edge
  - Source badge: optional burnt-orange (#D67420) + cream (#F4EFE6) two-part pill
  - Motion layer: Ken Burns camera drift, mist banks, silver motes, crimson embers,
    impact shake, radial shockwave ring, blurred climax chapter card, clean brand-free end

IMPORTANT QUOTA NOTE:
  Automatic generation of 2D cel-shaded anime keyframe plates uses Gemini Image API
  (gemini-3.1-flash-image, fallback gemini-3.1-flash-lite-image) via GEMINI_RAW_API_KEY.
  On the free tier, Google AI Studio returns HTTP 429 (image generation quota = 0).
  Enable paid billing in AI Studio (or pass pre-staged 4:3 images via --plates-dir) to
  activate live mythic-cinema-reel renders. When quota is unavailable, run_daily.py logs
  the quota note and falls back cleanly to `dark-documentary`.
"""

from __future__ import annotations

import base64
import html as html_mod
import json
import os
import re
import shutil
import subprocess
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ASSETS_DIR = ROOT / "assets"

MYTHIC_STYLE = "mythic-cinema-reel"
MYTHIC_FALLBACK_STYLE = "dark-documentary"
MYTHIC_FPS = 24
IMAGE_MODELS = ("gemini-3.1-flash-image", "gemini-3.1-flash-lite-image")

MYTHIC_QUOTA_NOTE = (
    "Gemini Image API (gemini-3.1-flash-image / gemini-3.1-flash-lite-image) returned HTTP 429 "
    "(image generation quota exceeded on free tier). Paid billing in Google AI Studio is required "
    "for automatic daily mythic-cinema-reel anime plates (or pass pre-staged 4:3 images via --plates-dir)."
)

# Keywords indicating a story genuinely benefits from the moonlit mythic anime format.
MYTHIC_POSITIVE_KW = {
    "shiva", "mahadev", "shankar", "krishna", "rama", "ram", "hanuman", "arjun", "arjuna",
    "karna", "bhishma", "ravana", "yama", "yamraj", "markandeya", "parashurama", "vishnu",
    "brahma", "durga", "kali", "ganesh", "indra", "surya", "garuda", "asura", "asur",
    "devta", "rakshasa", "purana", "mahabharata", "mahabharat", "ramayana", "ramayan",
    "veda", "vedic", "upanishad", "katha", "myth", "mythology", "folklore", "legend",
    "prophecy", "curse", "shaap", "boon", "vardaan", "immortal", "amar", "amrit",
    "samudra manthan", "trishul", "kalantaka", "chakra", "temple", "mandir", "shrine",
    "monk", "sage", "rishi", "warrior", "yoddha", "samurai", "sword", "throne", "kingdom",
    "empire", "dynasty", "emperor", "raja", "rani", "king", "queen", "pharaoh", "viking",
    "sparta", "gladiator", "ghost", "spirit", "shadow", "haunted", "bhoot", "aatma",
    "mystery", "rahasya", "forbidden", "ancient", "lost city", "expedition", "shipwreck",
    "ritual", "manuscript", "scroll", "relic", "chronicle", "medieval", "battle", "siege",
}

# Keywords indicating modern science/tech/data topics better suited to graphic/dossier styles.
SCIENCE_NEGATIVE_KW = {
    "dna", "rna", "protein", "cell", "neuron", "hormone", "dopamine", "serotonin",
    "bacteria", "virus", "vaccine", "vitamin", "calorie", "heartbeat", "blood pressure",
    "quantum", "algorithm", "computer", "cpu", "gpu", "battery", "smartphone", "wifi",
    "internet", "satellite", "nasa", "isro", "spacex", "telescope", "black hole",
    "exoplanet", "molecule", "atom", "electron", "laser", "robot", "artificial intelligence",
    "stock market", "gdp", "inflation", "bitcoin", "crypto", "excel", "python",
}

STYLE_SUFFIX = (
    "\nStyle: 2D cel-shaded Indian mythology / historical folklore anime feature film still, "
    "clean confident dark-ink linework, hand-painted matte gouache sky, clouds and water textures, "
    "dramatic high-contrast lunar rim lighting. "
    "Palette strictly limited to: deep midnight indigo (#232B5D), cool slate blue (#333E63), "
    "crisp lunar white/silver (#E6ECFF), deep ink shadows (#0B0D1F), and ONE vivid vermilion crimson "
    "accent (#B82523) used strictly on: {accent}. "
    "Zero golden, orange, green, purple, pink, or rainbow colors anywhere in the scene. "
    "Aspect ratio 4:3 landscape. No text, no letters, no watermark, no border, no frame, no UI."
)


def is_mythic_suitable(script: dict) -> tuple[bool, str]:
    """Return (suitable, reason) indicating whether a script fits mythic-cinema-reel."""
    blob_parts = [
        script.get("title", ""),
        script.get("slug", "").replace("-", " "),
        script.get("description", ""),
        script.get("episode_tag", ""),
    ]
    for sc in script.get("scenes", []):
        blob_parts.extend([
            sc.get("eyebrow", ""),
            sc.get("headline", ""),
            sc.get("subtext", ""),
            sc.get("narration", ""),
        ])
    text = " ".join(str(p) for p in blob_parts).lower()
    category = str(script.get("category", "")).lower().strip()

    pos_hits = sorted(kw for kw in MYTHIC_POSITIVE_KW if re.search(rf"\b{re.escape(kw)}\b", text))
    neg_hits = sorted(kw for kw in SCIENCE_NEGATIVE_KW if re.search(rf"\b{re.escape(kw)}\b", text))

    # Strong science/tech topics never belong in mythic-cinema-reel.
    if len(neg_hits) >= 2 or (category in ("science", "space") and len(pos_hits) < 3):
        return False, f"modern {category or 'science'} topic (matched: {', '.join(neg_hits[:3]) or category})"

    if len(pos_hits) >= 2:
        return True, f"mythic/historical story (matched: {', '.join(pos_hits[:4])})"

    if category in ("history", "mystery") and len(pos_hits) >= 1:
        return True, f"{category} story with mythic atmosphere (matched: {pos_hits[0]})"

    return False, f"topic '{script.get('slug', '')}' ({category}) fits graphic/dossier styles better"


def _get_gemini_key() -> str:
    return (
        os.environ.get("GEMINI_RAW_API_KEY", "").strip()
        or os.environ.get("GOOGLE_API_KEY", "").strip()
        or os.environ.get("GEMINI_API_KEY", "").strip()
    )


def _call_image_api(prompt: str, api_key: str, model: str, ref_image: Path | None = None) -> tuple[bytes, str]:
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    parts: list[dict] = []
    if ref_image and ref_image.is_file():
        mime = "image/png" if ref_image.suffix.lower() == ".png" else "image/jpeg"
        b64 = base64.b64encode(ref_image.read_bytes()).decode("ascii")
        parts.append({"inlineData": {"mimeType": mime, "data": b64}})
    parts.append({"text": prompt})
    payload = {
        "contents": [{"parts": parts}],
        "generationConfig": {
            "responseModalities": ["IMAGE"],
            "imageConfig": {"aspectRatio": "4:3"},
        },
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", "x-goog-api-key": api_key},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=120) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    for cand in data.get("candidates", []):
        for p in cand.get("content", {}).get("parts", []):
            inline = p.get("inlineData") or p.get("inline_data")
            if inline and inline.get("data"):
                mime = inline.get("mimeType") or inline.get("mime_type") or "image/png"
                return base64.b64decode(inline["data"]), mime
    raise RuntimeError(f"No image returned from {model}")


def _scene_prompt(scene: dict, idx: int, total: int, title: str) -> tuple[str, str]:
    tpl = scene.get("template", "fact_card")
    headline = scene.get("headline", "")
    subtext = scene.get("subtext", "")
    custom = str(scene.get("image_prompt", "")).strip()
    if custom:
        return custom, str(scene.get("accent_element", "a single dramatic vermilion crimson focal element"))

    if idx == 0:
        shot = f"Wide dramatic establishing moonlit scene for '{title}': {headline}. {subtext}."
        accent = "the protagonist's small crimson waist sash or faint forehead tilak"
    elif idx == total - 2 or tpl == "reveal_twist":
        shot = f"Monumental low-angle epic climax anime shot illustrating: {headline}. {subtext}. Swirling storm clouds and glowing lunar-white fissure light."
        accent = "a single blazing vermilion crimson weapon, energy slash, or lightning arc"
    elif tpl == "big_stat" or tpl == "timeline_year":
        shot = f"Sweeping atmospheric wide shot showing scale and ancient mystery for: {headline}. {subtext}. Giant pale full moon over dark cliff or ocean."
        accent = "one razor-thin distant vermilion crimson horizon glow or crackling arc"
    elif idx == total - 1 or tpl == "cta_outro":
        shot = f"Quiet transcendent aftermath close-up under drifting silver moonlight rays and mist motes: {headline}."
        accent = "one tiny drifting glowing crimson ember"
    else:
        shot = f"Cinematic 2D anime storytelling shot illustrating: {headline}. {subtext}. Dramatic moonlit rim lighting against deep indigo mist."
        accent = "one small vivid vermilion crimson focal detail"
    return shot, accent


def load_prestaged_plates(plates_dir: Path, count: int) -> list[Path]:
    """Load pre-staged 4:3 images sorted by filename if provided via --plates-dir."""
    if not plates_dir.is_dir():
        return []
    files = sorted(
        p for p in plates_dir.iterdir()
        if p.is_file() and p.suffix.lower() in (".jpg", ".jpeg", ".png", ".webp")
    )
    if not files:
        return []
    # Reuse last plate if fewer plates than scenes
    out = [files[min(i, len(files) - 1)] for i in range(count)]
    return out


def generate_mythic_plates(
    timeline: dict,
    plates_dir: Path,
    api_key: str | None = None,
    prestaged_dir: Path | None = None,
) -> tuple[bool, list[Path], str]:
    """Generate (or load pre-staged) 4:3 plates. Returns (ok, plate_paths, note)."""
    scenes = timeline.get("scenes", [])
    n = len(scenes)
    if n == 0:
        return False, [], "No scenes in timeline."

    # 1. Pre-staged plates bypass API quota completely
    if prestaged_dir:
        staged = load_prestaged_plates(prestaged_dir, n)
        if staged:
            print(f"[mythic] Using {len(staged)} pre-staged 4:3 plates from {prestaged_dir}")
            return True, staged, "Used pre-staged 4:3 plates (no image API calls needed)."

    key = (api_key or _get_gemini_key()).strip()
    if not key:
        return False, [], "No GEMINI_RAW_API_KEY configured for Gemini Image API. " + MYTHIC_QUOTA_NOTE

    plates_dir.mkdir(parents=True, exist_ok=True)
    generated: list[Path] = []
    ref_anchor: Path | None = None
    title = str(timeline.get("title", ""))

    for idx, sc in enumerate(scenes):
        out = plates_dir / f"p{idx + 1:02d}.jpg"
        if out.is_file():
            generated.append(out)
            if idx == 0:
                ref_anchor = out
            continue

        # Last scene (blurred chapter card) reuses climax plate cleanly to save API calls
        if idx == n - 1 and len(generated) >= 2:
            generated.append(generated[-2])
            continue

        raw_prompt, accent = _scene_prompt(sc, idx, n, title)
        full_prompt = raw_prompt + STYLE_SUFFIX.format(accent=accent)
        if ref_anchor:
            full_prompt = (
                "Match the exact 2D cel-shaded anime art style, ink linework, and strict "
                "midnight-indigo / lunar-white / single-crimson palette of the attached reference image.\n\n"
                + full_prompt
            )

        ok = False
        last_err = ""
        for model in IMAGE_MODELS:
            try:
                print(f"[mythic] Generating plate {idx + 1}/{n} via {model}...", flush=True)
                img_bytes, mime = _call_image_api(full_prompt, key, model, ref_image=ref_anchor)
                if "jpeg" in mime.lower() or "jpg" in mime.lower():
                    out.write_bytes(img_bytes)
                else:
                    tmp = out.with_suffix(".tmp.png")
                    tmp.write_bytes(img_bytes)
                    subprocess.run(
                        ["ffmpeg", "-y", "-v", "error", "-i", str(tmp), "-q:v", "2", str(out)],
                        check=True,
                    )
                    tmp.unlink(missing_ok=True)
                generated.append(out)
                if idx == 0:
                    ref_anchor = out
                ok = True
                time.sleep(0.8)
                break
            except urllib.error.HTTPError as exc:
                body = exc.read().decode("utf-8", errors="ignore")[:220]
                last_err = f"HTTP {exc.code}: {body}"
                # Fail fast on quota exhaustion (429) so daily runs never stall retrying dead quota
                if exc.code == 429:
                    print(f"[mythic] QUOTA NOTE: {MYTHIC_QUOTA_NOTE}", flush=True)
                    return False, [], MYTHIC_QUOTA_NOTE
            except Exception as exc:
                last_err = str(exc)

        if not ok:
            return False, [], f"Image generation failed on plate {idx + 1}: {last_err}. {MYTHIC_QUOTA_NOTE}"

    return True, generated, "Generated 4:3 anime plates via Gemini Image API."


def _split_hook_lines(title: str) -> tuple[str, str]:
    """Split a short title into 2 balanced uppercase hook lines for the top matte bar."""
    clean = re.sub(r"#\S+", "", title).strip()
    clean = re.sub(r"\s+", " ", clean)
    words = clean.split()
    if len(words) <= 2:
        return clean.upper(), ""
    if len(words) <= 5:
        mid = max(1, len(words) // 2)
        return " ".join(words[:mid]).upper(), " ".join(words[mid:]).upper()
    # Cap around 6 punchy words so lines stay oversized and crisp at 1080px
    trimmed = words[:6]
    mid = 3
    return " ".join(trimmed[:mid]).upper(), " ".join(trimmed[mid:]).upper()


def _build_subtitle_cues(scenes: list[dict], max_words: int = 8) -> list[dict]:
    """Convert scene word_timestamps into calm single-line cinema subtitle cues (<= 8 words)."""
    cues: list[dict] = []
    for sc in scenes:
        if sc.get("template") == "cta_outro":
            continue
        words = sc.get("words") or []
        if not words:
            nar = str(sc.get("narration", "")).strip()
            if not nar:
                continue
            chunks = nar.split()
            start = float(sc.get("vo_start", sc.get("scene_start", 0.0)))
            end = float(sc.get("vo_end", sc.get("scene_end", start + 2.0)))
            groups = [chunks[i:i + max_words] for i in range(0, len(chunks), max_words)]
            dur = max(0.5, end - start)
            per = dur / max(1, len(groups))
            for gi, g in enumerate(groups):
                cues.append({
                    "text": " ".join(g),
                    "start": round(start + gi * per, 3),
                    "end": round(start + (gi + 1) * per - 0.08, 3),
                })
            continue

        cur: list[dict] = []
        for idx, w in enumerate(words):
            cur.append(w)
            txt = str(w.get("word", ""))
            hit_punct = txt.endswith((".", "!", "?", "..."))
            next_gap = 0.0
            if idx + 1 < len(words):
                next_gap = float(words[idx + 1]["start"]) - float(w["end"])
            if len(cur) >= max_words or hit_punct or next_gap >= 0.42:
                line = " ".join(str(x.get("word", "")).strip() for x in cur).strip()
                if line:
                    cues.append({
                        "text": line,
                        "start": round(float(cur[0]["start"]), 3),
                        "end": round(float(cur[-1]["end"]) + 0.08, 3),
                    })
                cur = []
        if cur:
            line = " ".join(str(x.get("word", "")).strip() for x in cur).strip()
            if line:
                cues.append({
                    "text": line,
                    "start": round(float(cur[0]["start"]), 3),
                    "end": round(float(cur[-1]["end"]) + 0.08, 3),
                })
    return cues


def build_mythic_project(
    timeline: dict,
    project_dir: Path,
    cfg: dict,
    plate_paths: list[Path],
) -> Path:
    """Write self-contained 1080x1920 24fps mythic-cinema-reel composition compatible with render_frames.mjs."""
    project_dir.mkdir(parents=True, exist_ok=True)
    fonts_dst = project_dir / "fonts"
    plates_dst = project_dir / "plates"
    fonts_dst.mkdir(parents=True, exist_ok=True)
    plates_dst.mkdir(parents=True, exist_ok=True)

    for fn in ("fraunces-900.woff2", "poppins-600.woff2", "poppins-800.woff2", "jbmono-800.woff2"):
        src = ASSETS_DIR / "fonts" / fn
        if src.is_file():
            shutil.copy2(src, fonts_dst / fn)

    scenes = timeline.get("scenes", [])
    n = len(scenes)
    hook_l1, hook_l2 = _split_hook_lines(str(timeline.get("title", "")))
    if not hook_l2:
        hook_l2 = str(timeline.get("episode_tag", "UNTOLD LEGEND")).upper()

    render_scenes = []
    for idx, sc in enumerate(scenes):
        src_p = plate_paths[min(idx, len(plate_paths) - 1)]
        dst_name = f"p{idx + 1:02d}{src_p.suffix.lower()}"
        shutil.copy2(src_p, plates_dst / dst_name)
        tpl = sc.get("template", "fact_card")
        is_last = idx == n - 1
        is_climax = (idx == n - 2) or tpl == "reveal_twist"
        motions = ("push_in", "drift_right", "push_in_slow", "push_in_tight", "drift_left")
        motion = "blur_hold" if is_last else ("push_in_epic" if is_climax else motions[idx % len(motions)])
        render_scenes.append({
            "id": sc.get("id", idx + 1),
            "plate_src": f"plates/{dst_name}",
            "scene_start": float(sc.get("scene_start", 0.0)),
            "scene_end": float(sc.get("scene_end", 0.0)),
            "motion": motion,
            "transition": "dissolve" if (is_last or idx == n - 2) else "cut",
            "shake": is_climax,
            "is_climax": is_climax,
            "is_chapter": is_last,
        })

    # Optional two-part source badge during middle historical/mythic scene
    badge_idx = min(max(1, n // 2), max(0, n - 2))
    badge_sc = render_scenes[badge_idx] if render_scenes else None
    source_tag = str(timeline.get("source_tag", "HISTORICAL RECORD" if timeline.get("category") == "history" else "CLASSICAL LORE")).upper()
    source_l1 = str(timeline.get("source_title", timeline.get("category", "Archive").title() + " Tradition"))
    source_l2 = str(timeline.get("source_sub", "Traditional retelling"))

    chapter_title = str(timeline.get("chapter_title", hook_l1)).upper()[:22]
    chapter_sub = str(scenes[-1].get("headline", "") if scenes else "")[:46]

    data = {
        "total_dur": float(timeline["total_duration"]),
        "hook_l1": hook_l1,
        "hook_l2": hook_l2,
        "scenes": render_scenes,
        "cues": _build_subtitle_cues(scenes),
        "badge": {
            "enabled": bool(badge_sc),
            "start": (badge_sc["scene_start"] + 0.30) if badge_sc else 0.0,
            "end": (badge_sc["scene_end"] - 0.15) if badge_sc else 0.0,
            "tag": source_tag,
            "line1": source_l1,
            "line2": source_l2,
        },
        "chapter": {"title": chapter_title, "subtitle": chapter_sub},
    }

    esc = html_mod.escape
    payload_json = json.dumps(data)

    html = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=1080,height=1920,initial-scale=1.0" />
<title>{esc(str(timeline.get("title", "Mythic Cinema Reel")))}</title>
<style>
  @font-face {{ font-family: "Fraunces"; src: url("fonts/fraunces-900.woff2") format("woff2"); font-weight: 900; font-display: block; }}
  @font-face {{ font-family: "Poppins"; src: url("fonts/poppins-600.woff2") format("woff2"); font-weight: 600; font-display: block; }}
  @font-face {{ font-family: "Poppins"; src: url("fonts/poppins-800.woff2") format("woff2"); font-weight: 800; font-display: block; }}
  @font-face {{ font-family: "JBMono"; src: url("fonts/jbmono-800.woff2") format("woff2"); font-weight: 800; font-display: block; }}
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  html, body {{ width: 1080px; height: 1920px; overflow: hidden; background: #090A19; color: #F5F0E4; font-family: "Poppins", sans-serif; }}
  #stage {{ position: relative; width: 1080px; height: 1920px; background: radial-gradient(ellipse 90% 42% at 50% 49%, rgba(35,43,93,0.30) 0%, rgba(9,10,25,0) 70%), #090A19; overflow: hidden; }}
  #hook-wrap {{ position: absolute; left: 48px; right: 48px; top: 190px; height: 290px; display: flex; flex-direction: column; align-items: center; justify-content: center; text-align: center; z-index: 20; }}
  .hook-line {{ font-family: "Fraunces", Georgia, serif; font-weight: 900; font-style: italic; font-size: 86px; line-height: 1.04; text-transform: uppercase; transform: skewX(-4deg); text-shadow: 0 8px 34px rgba(0,0,0,0.85); white-space: nowrap; }}
  #hook-1 {{ color: #F5F0E4; }}
  #hook-2 {{ color: #EEC649; font-size: 80px; margin-top: 6px; }}
  .hairline {{ position: absolute; left: 0; width: 1080px; height: 1px; background: linear-gradient(90deg, rgba(230,236,255,0), rgba(230,236,255,0.22), rgba(230,236,255,0)); z-index: 18; }}
  #hair-top {{ top: 540px; }} #hair-bot {{ top: 1354px; }}
  #cinema-window {{ position: absolute; left: 0; top: 541px; width: 1080px; height: 813px; overflow: hidden; background: #0B0D1F; z-index: 10; }}
  .plate-layer {{ position: absolute; inset: 0; width: 1080px; height: 813px; opacity: 0; will-change: transform, opacity, filter; }}
  .plate-layer img {{ width: 100%; height: 100%; object-fit: cover; display: block; }}
  #vignette {{ position: absolute; inset: 0; background: radial-gradient(ellipse 88% 84% at 50% 48%, rgba(9,10,25,0) 56%, rgba(9,10,25,0.52) 100%); z-index: 13; }}
  #fx-canvas {{ position: absolute; inset: 0; width: 1080px; height: 813px; z-index: 14; }}
  #impact-flash {{ position: absolute; inset: 0; opacity: 0; z-index: 15; }}
  #chapter-overlay {{ position: absolute; inset: 0; display: flex; flex-direction: column; align-items: center; justify-content: center; text-align: center; padding: 0 70px; opacity: 0; z-index: 16; background: rgba(9,10,25,0.28); }}
  #chapter-title {{ font-family: "Fraunces", Georgia, serif; font-weight: 900; font-style: italic; font-size: 94px; color: #F5F0E4; transform: skewX(-4deg); text-shadow: 0 12px 44px rgba(0,0,0,0.92); }}
  #chapter-rule {{ width: 120px; height: 3px; background: #B82523; margin: 24px 0 22px; }}
  #chapter-sub {{ font-family: "Poppins", sans-serif; font-weight: 600; font-style: italic; font-size: 34px; color: #EEC649; text-shadow: 0 4px 20px rgba(0,0,0,0.9); }}
  #subtitle-wrap {{ position: absolute; left: 56px; right: 56px; top: 1416px; height: 70px; display: flex; align-items: center; justify-content: center; text-align: center; z-index: 25; }}
  #subtitle-text {{ font-weight: 600; font-size: 36px; color: #E8EAF0; text-shadow: 0 2px 14px rgba(0,0,0,0.9); opacity: 0; white-space: nowrap; }}
  #source-badge {{ position: absolute; left: 50%; top: 1552px; transform: translate(-50%, 16px); display: flex; border-radius: 10px; overflow: hidden; box-shadow: 0 12px 32px rgba(0,0,0,0.55); opacity: 0; z-index: 26; white-space: nowrap; }}
  #badge-left {{ background: #D67420; color: #1A0E03; font-family: "JBMono", monospace; font-weight: 800; font-size: 20px; letter-spacing: 0.08em; padding: 0 22px; display: flex; align-items: center; gap: 10px; }}
  #badge-dot {{ width: 10px; height: 10px; border-radius: 50%; background: #1A0E03; }}
  #badge-right {{ background: #F4EFE6; color: #141622; padding: 12px 26px; display: flex; flex-direction: column; justify-content: center; line-height: 1.22; }}
  #badge-l1 {{ font-weight: 800; font-size: 23px; }}
  #badge-l2 {{ font-weight: 600; font-size: 18px; color: #4A4D5E; }}
  #fade-black {{ position: absolute; inset: 0; background: #090A19; opacity: 0; z-index: 40; }}
</style>
</head>
<body>
<div id="stage">
  <div id="hook-wrap"><div id="hook-1" class="hook-line">{esc(hook_l1)}</div><div id="hook-2" class="hook-line">{esc(hook_l2)}</div></div>
  <div id="hair-top" class="hairline"></div>
  <div id="cinema-window">
    <div id="plates-container"></div>
    <canvas id="fx-canvas" width="1080" height="813"></canvas>
    <div id="vignette"></div>
    <div id="impact-flash"></div>
    <div id="chapter-overlay">
      <div id="chapter-title">{esc(chapter_title)}</div>
      <div id="chapter-rule"></div>
      <div id="chapter-sub">{esc(chapter_sub)}</div>
    </div>
  </div>
  <div id="hair-bot" class="hairline"></div>
  <div id="subtitle-wrap"><div id="subtitle-text"></div></div>
  <div id="source-badge">
    <div id="badge-left"><span id="badge-dot"></span><span>{esc(source_tag)}</span></div>
    <div id="badge-right"><div id="badge-l1">{esc(source_l1)}</div><div id="badge-l2">{esc(source_l2)}</div></div>
  </div>
  <div id="fade-black"></div>
</div>
<script>
const D = {payload_json};
window.DUR = D.total_dur;
window.READY = false;
const pc = document.getElementById("plates-container");
const hookWrap = document.getElementById("hook-wrap");
const subEl = document.getElementById("subtitle-text");
const badgeEl = document.getElementById("source-badge");
const flashEl = document.getElementById("impact-flash");
const chapterEl = document.getElementById("chapter-overlay");
const fadeEl = document.getElementById("fade-black");
const ctx = document.getElementById("fx-canvas").getContext("2d");

const layers = [];
const loads = [];
for (const sc of D.scenes) {{
  const div = document.createElement("div");
  div.className = "plate-layer";
  const img = document.createElement("img");
  img.src = sc.plate_src;
  loads.push(new Promise((res) => {{ if (img.complete && img.naturalWidth > 0) return res(); img.onload = res; img.onerror = res; }}));
  div.appendChild(img);
  pc.appendChild(div);
  layers.push({{ sc, div }});
}}
function hash(n) {{ const x = Math.sin(n * 127.1 + 311.7) * 43758.5453; return x - Math.floor(x); }}
const MOTES = Array.from({{ length: 42 }}, (_, i) => ({{ x0: hash(i * 3.1) * 1080, y0: hash(i * 7.3) * 813, vx: (hash(i * 11.7) - 0.35) * 18, vy: -8 - hash(i * 17.9) * 26, r: 1 + hash(i * 23.3) * 2.5, ph: hash(i * 29.1) * 6.28, cr: i % 5 === 0 }}));
const MISTS = Array.from({{ length: 6 }}, (_, i) => ({{ x0: (i / 5) * 1280 - 100, y: 630 + (i % 3) * 68, rx: 270 + hash(i * 41.2) * 180, ry: 72 + hash(i * 53.7) * 45, sp: 10 + hash(i * 61.1) * 13, a: 0.055 + hash(i * 71.3) * 0.04 }}));
const c01 = (v) => (v < 0 ? 0 : v > 1 ? 1 : v);
const sm = (v) => {{ const x = c01(v); return x * x * (3 - 2 * x); }};

function motion(sc, u, lt) {{
  let s = 1.04, x = 0, y = 0, blur = 0, br = 1;
  if (sc.motion === "push_in") {{ s = 1.01 + 0.09 * u; y = -10 * u; }}
  else if (sc.motion === "drift_right") {{ s = 1.07 + 0.03 * u; x = -24 + 48 * u; }}
  else if (sc.motion === "push_in_slow") {{ s = 1.00 + 0.12 * u; y = 6 - 14 * u; }}
  else if (sc.motion === "push_in_tight") {{ s = 1.02 + 0.10 * u; x = -8 + 16 * u; }}
  else if (sc.motion === "drift_left") {{ s = 1.08 + 0.03 * u; x = 24 - 48 * u; }}
  else if (sc.motion === "push_in_epic") {{ s = 1.14 - 0.09 * sm(lt / 0.65) + 0.05 * u; y = 12 - 20 * u; }}
  else if (sc.motion === "blur_hold") {{ s = 1.10 + 0.03 * u; blur = 18; br = 0.42; }}
  if (sc.shake && lt < 0.34) {{
    const d = Math.exp(-lt * 10.5);
    x += Math.sin(lt * 78) * 16 * d;
    y += Math.cos(lt * 92) * 10 * d;
  }}
  return {{ s, x, y, blur, br }};
}}

window.render = function(t) {{
  let ai = 0;
  for (let i = 0; i < D.scenes.length; i++) if (t >= D.scenes[i].scene_start) ai = i;
  const ac = D.scenes[ai];
  const lt = Math.max(0, t - ac.scene_start);
  const sd = Math.max(0.1, ac.scene_end - ac.scene_start);
  const u = c01(lt / sd);

  for (let i = 0; i < layers.length; i++) {{
    const {{ sc, div }} = layers[i];
    let op = 0, st = null;
    if (i === ai) {{
      op = (ac.transition === "dissolve" && lt < 0.55) ? sm(lt / 0.55) : 1;
      st = motion(sc, u, lt);
    }} else if (i === ai - 1 && ac.transition === "dissolve" && lt < 0.55) {{
      op = 1 - sm(lt / 0.55);
      st = motion(sc, 1, (sc.scene_end - sc.scene_start) + lt);
    }}
    div.style.opacity = op.toFixed(4);
    if (st && op > 0.001) {{
      div.style.transform = `translate3d(${{st.x.toFixed(2)}}px,${{st.y.toFixed(2)}}px,0) scale(${{st.s.toFixed(4)}})`;
      div.style.filter = st.blur > 0 ? `blur(${{st.blur}}px) brightness(${{st.br}})` : "none";
    }}
  }}
  hookWrap.style.opacity = ac.is_chapter ? (1 - sm(lt / 0.55)).toFixed(4) : "1";
  chapterEl.style.opacity = ac.is_chapter ? sm((lt - 0.12) / 0.75).toFixed(4) : "0";
  flashEl.style.opacity = (ac.is_climax && lt < 0.35) ? (Math.exp(-lt * 10) * 0.48).toFixed(4) : "0";
  if (ac.is_climax) flashEl.style.background = "radial-gradient(circle at 50% 55%, rgba(242,246,255,0.95), rgba(184,37,35,0.0) 80%)";

  let stxt = "", sop = 0;
  for (const cue of D.cues) {{
    if (t >= cue.start && t <= cue.end) {{
      stxt = cue.text;
      sop = Math.min(c01((t - cue.start) / 0.12), c01((cue.end - t) / 0.12));
      break;
    }}
  }}
  subEl.textContent = stxt;
  subEl.style.opacity = sop.toFixed(4);

  if (D.badge.enabled && t >= D.badge.start && t <= D.badge.end) {{
    const bi = sm((t - D.badge.start) / 0.4), bo = sm((D.badge.end - t) / 0.35);
    badgeEl.style.opacity = Math.min(bi, bo).toFixed(4);
    badgeEl.style.transform = `translate(-50%, ${{(1 - bi) * 16}}px)`;
  }} else badgeEl.style.opacity = "0";

  const tf = D.total_dur - 1.1;
  fadeEl.style.opacity = t > tf ? sm((t - tf) / 1.0).toFixed(4) : "0";

  ctx.clearRect(0, 0, 1080, 813);
  if (!ac.is_chapter) {{
    for (const m of MISTS) {{
      const mx = ((m.x0 + t * m.sp) % 1560) - 240;
      const g = ctx.createRadialGradient(mx, m.y, 10, mx, m.y, m.rx);
      g.addColorStop(0, `rgba(218,228,255,${{m.a}})`);
      g.addColorStop(1, "rgba(35,43,93,0)");
      ctx.save(); ctx.translate(mx, m.y); ctx.scale(1, m.ry / m.rx); ctx.translate(-mx, -m.y);
      ctx.fillStyle = g; ctx.beginPath(); ctx.arc(mx, m.y, m.rx, 0, 6.283); ctx.fill(); ctx.restore();
    }}
  }}
  if (ac.is_climax && lt < 0.9) {{
    const p = c01(lt / 0.9);
    ctx.strokeStyle = `rgba(230,236,255,${{(1 - p) * (1 - p) * 0.52}})`;
    ctx.lineWidth = Math.max(1.5, 10 * (1 - p));
    ctx.beginPath(); ctx.arc(540, 480, 40 + p * 640, 0, 6.283); ctx.stroke();
  }}
  for (const p of MOTES) {{
    const mult = ac.is_climax ? 2.2 : 1.0;
    const px = ((p.x0 + t * p.vx * mult) % 1080 + 1080) % 1080;
    const py = ((p.y0 + t * p.vy * mult) % 813 + 813) % 813;
    const tw = 0.45 + 0.55 * Math.sin(t * 2.5 + p.ph);
    if (p.cr && !ac.is_climax) continue;
    ctx.fillStyle = p.cr ? `rgba(218,52,48,${{0.7 * tw}})` : `rgba(230,236,255,${{0.34 * tw}})`;
    ctx.beginPath(); ctx.arc(px, py, p.cr ? p.r * 1.3 : p.r, 0, 6.283); ctx.fill();
  }}
}};
window.renderAt = window.render;
Promise.all([document.fonts.ready, ...loads]).then(() => {{ window.render(0); window.READY = true; }});
</script>
</body>
</html>
"""
    out_html = project_dir / "index.html"
    out_html.write_text(html, encoding="utf-8")
    return out_html
