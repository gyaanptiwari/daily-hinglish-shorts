"""Build a kinetic, broadcast-ready 1080x1920 HyperFrames composition from timeline.json.

Features:
- 7 distinct animated scene templates (hook_impact, big_stat, timeline_year,
  split_compare, fact_card, reveal_twist, cta_outro)
- Category-tailored color themes (science, history, space, mystery)
- Local offline fonts (Space Grotesk, Poppins, Noto Sans Devanagari) and local GSAP
- Animated atmospheric backgrounds, floating particles, grid overlay, flash cuts
- Word-by-word karaoke highlighted captions in YouTube Shorts / Reels safe zone
- Top progress bar, episode pill, scene counter, custom animated SVG icons
"""

from __future__ import annotations

import html
import json
import re
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ASSETS_DIR = ROOT / "assets"

THEMES = {
    "science": {
        "bg1": "#040b18",
        "bg2": "#0a1d36",
        "primary": "#38bdf8",
        "secondary": "#fbbf24",
        "accent_soft": "rgba(56, 189, 248, 0.16)",
        "card_bg": "rgba(10, 24, 48, 0.72)",
        "card_border": "rgba(56, 189, 248, 0.38)",
        "orb1": "rgba(14, 165, 233, 0.34)",
        "orb2": "rgba(251, 191, 36, 0.20)",
        "pill_text": "#03101d",
    },
    "history": {
        "bg1": "#120a07",
        "bg2": "#2a140d",
        "primary": "#f59e0b",
        "secondary": "#fb7185",
        "accent_soft": "rgba(245, 158, 11, 0.16)",
        "card_bg": "rgba(38, 19, 12, 0.74)",
        "card_border": "rgba(245, 158, 11, 0.42)",
        "orb1": "rgba(245, 158, 11, 0.30)",
        "orb2": "rgba(244, 63, 94, 0.24)",
        "pill_text": "#1f0e02",
    },
    "space": {
        "bg1": "#070414",
        "bg2": "#180d33",
        "primary": "#a78bfa",
        "secondary": "#34d399",
        "accent_soft": "rgba(167, 139, 250, 0.18)",
        "card_bg": "rgba(20, 11, 44, 0.72)",
        "card_border": "rgba(167, 139, 250, 0.40)",
        "orb1": "rgba(139, 92, 246, 0.34)",
        "orb2": "rgba(52, 211, 153, 0.20)",
        "pill_text": "#100626",
    },
    "mystery": {
        "bg1": "#13060c",
        "bg2": "#2c0d1b",
        "primary": "#fb7185",
        "secondary": "#fbbf24",
        "accent_soft": "rgba(251, 113, 133, 0.16)",
        "card_bg": "rgba(36, 11, 23, 0.74)",
        "card_border": "rgba(251, 113, 133, 0.40)",
        "orb1": "rgba(244, 63, 94, 0.32)",
        "orb2": "rgba(251, 191, 36, 0.22)",
        "pill_text": "#1e040c",
    },
}

SVG_ICONS = {
    "flame": '<path d="M12 2c1.5 3.5 5 5.6 5 10a5 5 0 0 1-10 0c0-2 1-3.8 2-5-.2 1.8.8 3 2 3 0-3 0-5.5 1-8z" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round" fill="none"/><path d="M12 13c1 1.2 2 2.2 2 3.6a2 2 0 1 1-4 0c0-1.4 1-2.4 2-3.6z" fill="currentColor" opacity="0.45"/>',
    "globe": '<circle cx="12" cy="12" r="9" stroke="currentColor" stroke-width="1.8" fill="none"/><ellipse cx="12" cy="12" rx="4" ry="9" stroke="currentColor" stroke-width="1.6" fill="none"/><path d="M3 9h18M3 15h18" stroke="currentColor" stroke-width="1.6"/>',
    "flask": '<path d="M9 3h6M10 3v5l-5.2 9.2A2.5 2.5 0 0 0 7 21h10a2.5 2.5 0 0 0 2.2-3.8L14 8V3" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" fill="none"/><path d="M7.5 15h9" stroke="currentColor" stroke-width="1.8" opacity="0.6"/>',
    "clock": '<circle cx="12" cy="12" r="9" stroke="currentColor" stroke-width="1.8" fill="none"/><path d="M12 7v5l3.5 2" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>',
    "bolt": '<path d="M13 2L4 14h7l-1 8 9-12h-7l1-8z" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round" fill="currentColor" fill-opacity="0.2"/>',
    "atom": '<circle cx="12" cy="12" r="2" fill="currentColor"/><ellipse cx="12" cy="12" rx="9.5" ry="3.8" stroke="currentColor" stroke-width="1.6" fill="none"/><ellipse cx="12" cy="12" rx="9.5" ry="3.8" stroke="currentColor" stroke-width="1.6" fill="none" transform="rotate(60 12 12)"/><ellipse cx="12" cy="12" rx="9.5" ry="3.8" stroke="currentColor" stroke-width="1.6" fill="none" transform="rotate(120 12 12)"/>',
    "compass": '<circle cx="12" cy="12" r="9" stroke="currentColor" stroke-width="1.8" fill="none"/><polygon points="15.5,8.5 13.5,13.5 8.5,15.5 10.5,10.5" stroke="currentColor" stroke-width="1.6" fill="currentColor" fill-opacity="0.28"/>',
    "eye": '<path d="M2.5 12s3.5-6.5 9.5-6.5S21.5 12 21.5 12s-3.5 6.5-9.5 6.5S2.5 12 2.5 12z" stroke="currentColor" stroke-width="1.8" fill="none"/><circle cx="12" cy="12" r="3" stroke="currentColor" stroke-width="1.8" fill="currentColor" fill-opacity="0.28"/>',
    "mountain": '<path d="M3 19l6.5-11 4.5 7 3-4.5L21 19H3z" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round" fill="currentColor" fill-opacity="0.16"/><path d="M9.5 8l1.7 2.6-1.7 1.2-1.7-1.2L9.5 8z" fill="currentColor" opacity="0.6"/>',
    "rocket": '<path d="M12 2.5c3.5 2.5 5 6.5 5 11.5H7c0-5 1.5-9 5-11.5z" stroke="currentColor" stroke-width="1.8" fill="currentColor" fill-opacity="0.16"/><circle cx="12" cy="9.5" r="1.8" fill="currentColor"/><path d="M7 14l-2.5 3.5L7 17m10-3l2.5 3.5L17 17M10 18l2 3.5 2-3.5" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" fill="none"/>',
    "crown": '<path d="M3 18l1.8-9 4.7 4L12 6l2.5 7 4.7-4L21 18H3z" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round" fill="currentColor" fill-opacity="0.2"/><path d="M4 21h16" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/>',
    "wave": '<path d="M3 10c2.2 0 2.2-3 4.5-3s2.3 3 4.5 3 2.3-3 4.5-3 2.3 3 4.5 3M3 16c2.2 0 2.2-3 4.5-3s2.3 3 4.5 3 2.3-3 4.5-3 2.3 3 4.5 3" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" fill="none"/>',
    "sparkles": '<path d="M12 3l1.8 5.2L19 10l-5.2 1.8L12 17l-1.8-5.2L5 10l5.2-1.8L12 3z" stroke="currentColor" stroke-width="1.7" stroke-linejoin="round" fill="currentColor" fill-opacity="0.2"/><path d="M18.5 16l.8 2.2 2.2.8-2.2.8-.8 2.2-.8-2.2-2.2-.8 2.2-.8.8-2.2z" fill="currentColor"/>',
    "skull": '<circle cx="12" cy="10" r="6.5" stroke="currentColor" stroke-width="1.8" fill="none"/><path d="M9 16v3.5h6V16" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round" fill="none"/><circle cx="9.8" cy="10.2" r="1.4" fill="currentColor"/><circle cx="14.2" cy="10.2" r="1.4" fill="currentColor"/>',
    "book": '<path d="M4 5.5A2.5 2.5 0 0 1 6.5 3H12v17H6.5A2.5 2.5 0 0 0 4 22.5v-17zM20 5.5A2.5 2.5 0 0 0 17.5 3H12v17h5.5a2.5 2.5 0 0 1 2.5 2.5v-17z" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round" fill="currentColor" fill-opacity="0.1"/>',
    "heart": '<path d="M12 20.5s-7.5-4.7-7.5-10.3a4.3 4.3 0 0 1 7.5-2.8 4.3 4.3 0 0 1 7.5 2.8c0 5.6-7.5 10.3-7.5 10.3z" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round" fill="currentColor" fill-opacity="0.22"/>',
}


def norm_word(w: str) -> str:
    return re.sub(r"[^a-z0-9]", "", w.lower())


def icon_svg(name: str, cls: str = "hero-icon-svg") -> str:
    body = SVG_ICONS.get(name, SVG_ICONS["sparkles"])
    return f'<svg class="{cls}" viewBox="0 0 24 24" aria-hidden="true">{body}</svg>'


def esc(val: object) -> str:
    return html.escape(str(val or ""))


def render_scene_html(scene: dict, total_scenes: int, handle: str) -> str:
    sid = scene["id"]
    tpl = scene.get("template", "fact_card")
    eyebrow = esc(scene.get("eyebrow", "AMAZING FACT"))
    headline = esc(scene.get("headline", ""))
    subtext = esc(scene.get("subtext", ""))
    icon = icon_svg(scene.get("icon", "sparkles"))
    start = scene["start"]
    dur = scene["duration"]
    progress_label = f"{sid:02d} / {total_scenes:02d}"

    inner = ""
    if has_visual_spec(scene):
        vtype = scene["visual"]["type"]
        vis_html = render_visual_html(scene, dark_surface=True)
        sub_html = f'<p class="hero-sub anim-rise" style="font-size:28px;margin-top:16px;">{subtext}</p>' if (subtext and vtype != "recap_table") else ""
        inner = f"""
          <div class="eyebrow-pill anim-drop">{eyebrow}</div>
          <h2 class="scene-headline anim-slam" style="font-size:58px;line-height:1.08;margin:14px 0 22px;">{headline}</h2>
          <div class="anim-pop" style="width:100%;--vc-surface:rgba(15,23,42,0.82);--vc-node-bg:rgba(30,41,59,0.86);--vc-ink:#F8FAFC;--vc-muted:#CBD5E1;--vc-border:var(--primary,#38bdf8);--vc-border-soft:rgba(148,163,184,0.32);--vc-accent:var(--primary,#38bdf8);--vc-accent-ink:#040b18;--vc-th-bg:rgba(56,189,248,0.16);--vc-code-bg:#070d1a;--vc-radius:20px;--vc-border-w:2px;--vc-font-mono:monospace;--vc-font-sans:'Poppins',sans-serif;">
            {vis_html}
          </div>
          {sub_html}
        """
    elif tpl == "hook_impact":
        inner = f"""
          <div class="hook-badge anim-pop">
            <span class="pulse-dot"></span>
            <span>{eyebrow}</span>
          </div>
          <div class="icon-ring hook-ring anim-pop">
            <div class="ring-outer"></div>
            {icon}
          </div>
          <h1 class="hero-headline hook-headline anim-slam">{headline}</h1>
          {f'<p class="hero-sub anim-rise">{subtext}</p>' if subtext else ''}
          <div class="accent-bar anim-bar"></div>
        """
    elif tpl == "big_stat":
        raw_val = str(scene.get("stat_value", "100"))
        suffix = esc(scene.get("stat_suffix", ""))
        stat_label = esc(scene.get("stat_label", eyebrow))
        inner = f"""
          <div class="eyebrow-pill anim-drop">{eyebrow}</div>
          <div class="stat-stage anim-pop">
            <div class="stat-glow"></div>
            <div class="stat-number" id="stat-val-{sid}" data-target="{esc(raw_val)}">{esc(raw_val)}</div>
            {f'<div class="stat-suffix">{suffix}</div>' if suffix else ''}
            <div class="stat-label">{stat_label}</div>
          </div>
          <h2 class="scene-headline anim-rise">{headline}</h2>
          {f'<p class="hero-sub anim-rise">{subtext}</p>' if subtext else ''}
        """
    elif tpl == "timeline_year":
        year = esc(scene.get("year", "1911"))
        ev_label = esc(scene.get("event_label", eyebrow))
        inner = f"""
          <div class="eyebrow-pill anim-drop">{eyebrow}</div>
          <div class="timeline-card anim-pop">
            <div class="timeline-rail">
              <div class="timeline-node"></div>
            </div>
            <div class="timeline-body">
              <div class="timeline-year">{year}</div>
              <div class="timeline-event">{ev_label}</div>
            </div>
          </div>
          <div class="mini-icon-chip anim-pop">{icon}</div>
          <h2 class="scene-headline anim-rise">{headline}</h2>
          {f'<p class="hero-sub anim-rise">{subtext}</p>' if subtext else ''}
        """
    elif tpl == "split_compare":
        lt = esc(scene.get("left_title", "BEFORE"))
        lv = esc(scene.get("left_value", "—"))
        rt = esc(scene.get("right_title", "AFTER"))
        rv = esc(scene.get("right_value", "—"))
        inner = f"""
          <div class="eyebrow-pill anim-drop">{eyebrow}</div>
          <h2 class="scene-headline compact-hl anim-slam">{headline}</h2>
          <div class="compare-grid">
            <div class="compare-card cmp-left anim-left">
              <div class="cmp-title">{lt}</div>
              <div class="cmp-val">{lv}</div>
            </div>
            <div class="vs-badge anim-pop">VS</div>
            <div class="compare-card cmp-right anim-right">
              <div class="cmp-title">{rt}</div>
              <div class="cmp-val">{rv}</div>
            </div>
          </div>
          {f'<p class="hero-sub anim-rise">{subtext}</p>' if subtext else ''}
        """
    elif tpl == "reveal_twist":
        inner = f"""
          <div class="twist-banner anim-drop">{eyebrow}</div>
          <div class="icon-ring twist-ring anim-pop">
            <div class="ring-outer"></div>
            {icon}
          </div>
          <div class="glass-card twist-card anim-slam">
            <h2 class="scene-headline">{headline}</h2>
            {f'<p class="hero-sub card-sub">{subtext}</p>' if subtext else ''}
          </div>
        """
    elif tpl == "cta_outro":
        pill_html = f'<div class="cta-pill anim-pop">{esc(handle)}</div>' if handle else ""
        inner = f"""
          <div class="icon-ring cta-ring anim-pop">
            <div class="ring-outer"></div>
            {icon}
          </div>
          <div class="eyebrow-pill anim-drop">{eyebrow}</div>
          <h1 class="hero-headline cta-headline anim-slam">{headline}</h1>
          {f'<p class="hero-sub anim-rise">{subtext}</p>' if subtext else ''}
          {pill_html}
        """
    else:  # fact_card
        bullets = scene.get("bullets") or []
        bullet_html = ""
        if bullets:
            items = "".join(
                f'<div class="fact-bullet anim-bullet"><span class="bullet-dot"></span><span>{esc(b)}</span></div>'
                for b in bullets[:3]
            )
            bullet_html = f'<div class="bullet-list">{items}</div>'
        badge = esc(scene.get("badge", eyebrow))
        inner = f"""
          <div class="eyebrow-pill anim-drop">{badge}</div>
          <div class="glass-card fact-card anim-pop">
            <div class="card-icon-row">
              <div class="card-icon-box">{icon}</div>
              <span class="card-step">SCENE {progress_label}</span>
            </div>
            <h2 class="scene-headline card-hl">{headline}</h2>
            {f'<p class="hero-sub card-sub">{subtext}</p>' if subtext else ''}
            {bullet_html}
          </div>
        """

    return f"""
      <section class="clip scene scene-{esc(tpl)}" id="scene-{sid}" data-start="{start:.3f}" data-duration="{dur:.3f}" data-track-index="1">
        <div class="scene-inner">
          {inner}
        </div>
      </section>
    """


def render_captions_html(chunks: list[dict], scenes: list[dict]) -> tuple[str, list[dict]]:
    accent_map: dict[int, set[str]] = {}
    for s in scenes:
        tokens: set[str] = set()
        for phrase in s.get("accent_words", []):
            for tok in str(phrase).split():
                nt = norm_word(tok)
                if nt:
                    tokens.add(nt)
        accent_map[s["id"]] = tokens

    html_parts: list[str] = []
    anim_meta: list[dict] = []
    for ci, ch in enumerate(chunks):
        words = ch["words"]
        if not words:
            continue
        scene_id = words[0].get("scene_id", 1)
        accents = accent_map.get(scene_id, set())
        start = ch["start"]
        end = ch["end"] + 0.08
        dur = max(0.18, end - start)

        word_spans: list[str] = []
        word_timings: list[dict] = []
        for wi, w in enumerate(words):
            wid = f"cw-{ci}-{wi}"
            is_accent = norm_word(w["word"]) in accents
            cls = "cap-word is-accent" if is_accent else "cap-word"
            word_spans.append(f'<span class="{cls}" id="{wid}">{esc(w["word"])}</span>')
            word_timings.append({
                "id": wid,
                "start": w["start"],
                "end": max(w["start"] + 0.06, w["end"]),
                "accent": is_accent,
            })

        cid = f"cap-{ci}"
        html_parts.append(
            f'<div class="clip cap-chunk" id="{cid}" data-start="{start:.3f}" data-duration="{dur:.3f}" data-track-index="3">'
            f'<div class="cap-box">{" ".join(word_spans)}</div>'
            f'</div>'
        )
        anim_meta.append({"id": cid, "start": start, "end": end, "words": word_timings})

    return "\n".join(html_parts), anim_meta


def build_hyperframes_project(timeline: dict, project_dir: Path, cfg: dict) -> Path:
    """Create a complete self-contained HyperFrames project directory."""
    if project_dir.exists():
        shutil.rmtree(project_dir)
    (project_dir / "fonts").mkdir(parents=True, exist_ok=True)

    # Copy local assets (100% offline deterministic rendering)
    shutil.copy2(ASSETS_DIR / "gsap.min.js", project_dir / "gsap.min.js")
    for f in (ASSETS_DIR / "fonts").glob("*.woff2"):
        shutil.copy2(f, project_dir / "fonts" / f.name)
    master_audio_src = Path(timeline["master_audio"])
    shutil.copy2(master_audio_src, project_dir / "master_audio.mp3")

    video_cfg = cfg.get("video", {})
    width = int(video_cfg.get("width", 1080))
    height = int(video_cfg.get("height", 1920))
    total_dur = float(timeline["total_duration"])
    category = timeline.get("category", "science")
    theme = THEMES.get(category, THEMES["science"])
    handle = cfg.get("channel_handle", "").strip()
    ep_tag = timeline.get("episode_tag", "DAILY FACT")
    scenes = timeline["scenes"]
    captions = timeline["captions"]

    scenes_html = "\n".join(render_scene_html(s, len(scenes), handle) for s in scenes)
    captions_html, cap_meta = render_captions_html(captions, scenes)

    # Deterministic floating ambient particles
    particles = []
    for i in range(18):
        px = (i * 197 + 60) % 980 + 50
        py = (i * 311 + 140) % 1720 + 100
        sz = 4 + (i % 4) * 3
        op = 0.14 + (i % 3) * 0.08
        particles.append(
            f'<div class="particle" id="pt-{i}" style="left:{px}px;top:{py}px;width:{sz}px;height:{sz}px;opacity:{op:.2f};"></div>'
        )
    particles_html = "\n".join(particles)

    # Serialize metadata safely for inline GSAP timeline script
    scenes_js_data = json.dumps(
        [
            {
                "id": s["id"],
                "template": s.get("template", "fact_card"),
                "start": s["start"],
                "end": s["end"],
                "duration": s["duration"],
                "stat_value": s.get("stat_value"),
            }
            for s in scenes
        ]
    )
    caps_js_data = json.dumps(cap_meta)

    index_html = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <title>{esc(timeline['title'])}</title>
  <style>
    @font-face {{
      font-family: 'Space Grotesk';
      src: url('./fonts/space-grotesk-500.woff2') format('woff2');
      font-weight: 500;
      font-style: normal;
      font-display: block;
    }}
    @font-face {{
      font-family: 'Space Grotesk';
      src: url('./fonts/space-grotesk-700.woff2') format('woff2');
      font-weight: 700;
      font-style: normal;
      font-display: block;
    }}
    @font-face {{
      font-family: 'Poppins';
      src: url('./fonts/poppins-400.woff2') format('woff2');
      font-weight: 400;
      font-style: normal;
      font-display: block;
    }}
    @font-face {{
      font-family: 'Poppins';
      src: url('./fonts/poppins-600.woff2') format('woff2');
      font-weight: 600;
      font-style: normal;
      font-display: block;
    }}
    @font-face {{
      font-family: 'Poppins';
      src: url('./fonts/poppins-800.woff2') format('woff2');
      font-weight: 800;
      font-style: normal;
      font-display: block;
    }}
    @font-face {{
      font-family: 'Noto Sans Devanagari';
      src: url('./fonts/noto-deva-700.woff2') format('woff2');
      font-weight: 700;
      font-style: normal;
      font-display: block;
    }}

    :root {{
      --bg1: {theme['bg1']};
      --bg2: {theme['bg2']};
      --primary: {theme['primary']};
      --secondary: {theme['secondary']};
      --accent-soft: {theme['accent_soft']};
      --card-bg: {theme['card_bg']};
      --card-border: {theme['card_border']};
      --orb1: {theme['orb1']};
      --orb2: {theme['orb2']};
      --pill-text: {theme['pill_text']};
    }}

    * {{ box-sizing: border-box; margin: 0; padding: 0; }}

    html, body {{
      width: {width}px;
      height: {height}px;
      overflow: hidden;
      background: var(--bg1);
      color: #f8fafc;
      font-family: 'Poppins', 'Noto Sans Devanagari', sans-serif;
    }}

    #root {{
      position: relative;
      width: {width}px;
      height: {height}px;
      overflow: hidden;
      background: linear-gradient(160deg, var(--bg1) 0%, var(--bg2) 55%, var(--bg1) 100%);
    }}

    /* Background Atmosphere */
    .bg-layer {{
      position: absolute;
      inset: 0;
      z-index: 0;
      overflow: hidden;
    }}
    .bg-grid {{
      position: absolute;
      inset: -40px;
      background-image:
        radial-gradient(rgba(255,255,255,0.11) 1.5px, transparent 1.5px);
      background-size: 56px 56px;
      opacity: 0.32;
    }}
    .orb {{
      position: absolute;
      border-radius: 999px;
      filter: blur(110px);
    }}
    #orb-1 {{
      width: 760px;
      height: 760px;
      top: -120px;
      left: -180px;
      background: var(--orb1);
    }}
    #orb-2 {{
      width: 680px;
      height: 680px;
      bottom: 180px;
      right: -200px;
      background: var(--orb2);
    }}
    .bg-vignette {{
      position: absolute;
      inset: 0;
      background: radial-gradient(circle at 50% 42%, transparent 32%, rgba(0, 0, 0, 0.58) 100%);
      pointer-events: none;
    }}
    .particle {{
      position: absolute;
      border-radius: 999px;
      background: var(--primary);
      box-shadow: 0 0 18px var(--primary);
    }}

    /* Persistent Chrome (Top Safe Area) */
    .top-chrome {{
      position: absolute;
      top: 0;
      left: 0;
      right: 0;
      z-index: 20;
      padding: 62px 68px 0 68px;
      pointer-events: none;
    }}
    .progress-track {{
      width: 100%;
      height: 8px;
      border-radius: 999px;
      background: rgba(255,255,255,0.14);
      overflow: hidden;
      margin-bottom: 28px;
    }}
    #progress-fill {{
      width: 100%;
      height: 100%;
      background: linear-gradient(90deg, var(--primary), var(--secondary));
      transform-origin: left center;
      transform: scaleX(0);
      border-radius: 999px;
    }}
    .meta-row {{
      display: flex;
      align-items: center;
      justify-content: space-between;
    }}
    .ep-badge {{
      display: inline-flex;
      align-items: center;
      gap: 12px;
      padding: 12px 24px;
      border-radius: 999px;
      background: rgba(255,255,255,0.08);
      border: 1.5px solid rgba(255,255,255,0.20);
      font-family: 'Space Grotesk', sans-serif;
      font-size: 26px;
      font-weight: 700;
      letter-spacing: 0.1em;
      color: #f8fafc;
      text-transform: uppercase;
    }}
    .ep-dot {{
      width: 12px;
      height: 12px;
      border-radius: 999px;
      background: var(--secondary);
      box-shadow: 0 0 12px var(--secondary);
    }}
    .handle-tag {{
      font-family: 'Space Grotesk', sans-serif;
      font-size: 26px;
      font-weight: 500;
      color: rgba(248, 250, 252, 0.72);
      letter-spacing: 0.04em;
    }}

    /* Scene Layer */
    .clip {{
      position: absolute;
      inset: 0;
    }}
    .scene {{
      z-index: 10;
      display: flex;
      align-items: flex-start;
      justify-content: center;
      padding: 235px 78px 540px 78px;
    }}
    .scene-inner {{
      width: 100%;
      height: 100%;
      display: flex;
      flex-direction: column;
      align-items: center;
      justify-content: center;
      text-align: center;
      gap: 34px;
    }}

    /* Typography & Badges */
    .hook-badge, .eyebrow-pill, .twist-banner {{
      display: inline-flex;
      align-items: center;
      gap: 14px;
      padding: 14px 32px;
      border-radius: 999px;
      font-family: 'Space Grotesk', sans-serif;
      font-size: 28px;
      font-weight: 700;
      letter-spacing: 0.12em;
      text-transform: uppercase;
    }}
    .hook-badge {{
      background: var(--secondary);
      color: var(--pill-text);
      box-shadow: 0 14px 36px rgba(0, 0, 0, 0.35);
    }}
    .pulse-dot {{
      width: 14px;
      height: 14px;
      border-radius: 999px;
      background: #ef4444;
    }}
    .eyebrow-pill {{
      background: var(--accent-soft);
      border: 2px solid var(--card-border);
      color: var(--primary);
    }}
    .twist-banner {{
      background: linear-gradient(90deg, var(--primary), var(--secondary));
      color: var(--pill-text);
    }}

    .hero-headline {{
      font-family: 'Poppins', 'Noto Sans Devanagari', sans-serif;
      font-weight: 800;
      font-size: 86px;
      line-height: 1.07;
      letter-spacing: -0.025em;
      color: #ffffff;
      text-shadow: 0 12px 34px rgba(0,0,0,0.48);
    }}
    .hook-headline {{
      font-size: 92px;
      background: linear-gradient(180deg, #ffffff 30%, var(--primary) 125%);
      -webkit-background-clip: text;
      -webkit-text-fill-color: transparent;
      text-shadow: none;
    }}
    .cta-headline {{
      font-size: 82px;
    }}
    .scene-headline {{
      font-weight: 800;
      font-size: 64px;
      line-height: 1.12;
      letter-spacing: -0.02em;
      color: #ffffff;
    }}
    .compact-hl {{
      font-size: 58px;
    }}
    .hero-sub {{
      font-size: 36px;
      font-weight: 400;
      line-height: 1.38;
      color: rgba(241, 245, 249, 0.86);
      max-width: 840px;
    }}
    .accent-bar {{
      width: 240px;
      height: 10px;
      border-radius: 999px;
      background: linear-gradient(90deg, var(--primary), var(--secondary));
      transform-origin: center center;
    }}

    /* Icon Medallions */
    .icon-ring {{
      position: relative;
      width: 230px;
      height: 230px;
      border-radius: 999px;
      background: var(--card-bg);
      border: 3px solid var(--card-border);
      display: flex;
      align-items: center;
      justify-content: center;
      color: var(--primary);
      box-shadow: 0 24px 64px rgba(0,0,0,0.48), inset 0 0 42px var(--accent-soft);
    }}
    .hook-ring {{
      color: var(--secondary);
      border-color: var(--secondary);
    }}
    .twist-ring {{
      width: 200px;
      height: 200px;
    }}
    .cta-ring {{
      width: 190px;
      height: 190px;
      color: var(--secondary);
    }}
    .ring-outer {{
      position: absolute;
      inset: -20px;
      border-radius: 999px;
      border: 2px dashed var(--card-border);
      opacity: 0.7;
    }}
    .hero-icon-svg {{
      width: 112px;
      height: 112px;
    }}
    .mini-icon-chip {{
      width: 110px;
      height: 110px;
      border-radius: 30px;
      background: var(--accent-soft);
      border: 2px solid var(--card-border);
      display: flex;
      align-items: center;
      justify-content: center;
      color: var(--primary);
    }}
    .mini-icon-chip .hero-icon-svg {{
      width: 58px;
      height: 58px;
    }}

    /* Glass Cards */
    .glass-card {{
      width: 100%;
      padding: 58px 52px;
      border-radius: 42px;
      background: var(--card-bg);
      border: 2px solid var(--card-border);
      box-shadow: 0 30px 80px rgba(0,0,0,0.5);
      text-align: left;
      display: flex;
      flex-direction: column;
      gap: 26px;
    }}
    .twist-card {{
      text-align: center;
      align-items: center;
      border-color: var(--secondary);
      padding: 54px 48px;
    }}
    .card-icon-row {{
      display: flex;
      align-items: center;
      justify-content: space-between;
    }}
    .card-icon-box {{
      width: 96px;
      height: 96px;
      border-radius: 26px;
      background: var(--accent-soft);
      border: 2px solid var(--card-border);
      display: flex;
      align-items: center;
      justify-content: center;
      color: var(--primary);
    }}
    .card-icon-box .hero-icon-svg {{
      width: 54px;
      height: 54px;
    }}
    .card-step {{
      font-family: 'Space Grotesk', sans-serif;
      font-size: 26px;
      font-weight: 700;
      letter-spacing: 0.12em;
      color: rgba(248, 250, 252, 0.56);
    }}
    .card-hl {{
      font-size: 62px;
    }}
    .card-sub {{
      font-size: 34px;
      text-align: inherit;
    }}
    .bullet-list {{
      display: flex;
      flex-direction: column;
      gap: 18px;
      margin-top: 8px;
    }}
    .fact-bullet {{
      display: flex;
      align-items: center;
      gap: 20px;
      padding: 20px 26px;
      border-radius: 22px;
      background: rgba(255,255,255,0.06);
      border: 1.5px solid rgba(255,255,255,0.12);
      font-size: 33px;
      font-weight: 600;
      color: #f8fafc;
    }}
    .bullet-dot {{
      flex-shrink: 0;
      width: 16px;
      height: 16px;
      border-radius: 999px;
      background: var(--secondary);
      box-shadow: 0 0 12px var(--secondary);
    }}

    /* Big Stat Template */
    .stat-stage {{
      position: relative;
      width: 100%;
      padding: 68px 40px;
      border-radius: 44px;
      background: var(--card-bg);
      border: 2.5px solid var(--card-border);
      display: flex;
      flex-direction: column;
      align-items: center;
      gap: 12px;
      overflow: hidden;
      box-shadow: 0 30px 80px rgba(0,0,0,0.48);
    }}
    .stat-glow {{
      position: absolute;
      width: 440px;
      height: 440px;
      top: 50%;
      left: 50%;
      transform: translate(-50%, -50%);
      border-radius: 999px;
      background: var(--orb1);
      filter: blur(85px);
      opacity: 0.7;
    }}
    .stat-number {{
      position: relative;
      font-family: 'Space Grotesk', sans-serif;
      font-size: 168px;
      font-weight: 700;
      line-height: 1.0;
      color: var(--secondary);
      letter-spacing: -0.04em;
    }}
    .stat-suffix {{
      position: relative;
      font-family: 'Space Grotesk', sans-serif;
      font-size: 46px;
      font-weight: 700;
      letter-spacing: 0.08em;
      color: #ffffff;
      text-transform: uppercase;
    }}
    .stat-label {{
      position: relative;
      font-size: 30px;
      color: rgba(248,250,252,0.72);
      margin-top: 6px;
    }}

    /* Timeline Year Template */
    .timeline-card {{
      width: 100%;
      padding: 58px 54px;
      border-radius: 42px;
      background: var(--card-bg);
      border: 2.5px solid var(--card-border);
      display: flex;
      align-items: center;
      gap: 44px;
      text-align: left;
      box-shadow: 0 30px 80px rgba(0,0,0,0.48);
    }}
    .timeline-rail {{
      width: 10px;
      height: 190px;
      border-radius: 999px;
      background: linear-gradient(180deg, var(--primary), var(--secondary));
      position: relative;
      flex-shrink: 0;
    }}
    .timeline-node {{
      position: absolute;
      top: 50%;
      left: 50%;
      transform: translate(-50%, -50%);
      width: 34px;
      height: 34px;
      border-radius: 999px;
      background: var(--secondary);
      border: 6px solid var(--bg1);
    }}
    .timeline-year {{
      font-family: 'Space Grotesk', sans-serif;
      font-size: 132px;
      font-weight: 700;
      line-height: 1.0;
      color: var(--primary);
      letter-spacing: -0.03em;
    }}
    .timeline-event {{
      font-size: 36px;
      font-weight: 600;
      color: #f8fafc;
      margin-top: 8px;
      text-transform: uppercase;
      letter-spacing: 0.06em;
    }}

    /* Split Compare Template */
    .compare-grid {{
      position: relative;
      width: 100%;
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 28px;
      margin-top: 10px;
    }}
    .compare-card {{
      padding: 58px 46px;
      border-radius: 36px;
      background: var(--card-bg);
      border: 2.5px solid var(--card-border);
      display: flex;
      flex-direction: column;
      align-items: center;
      justify-content: center;
      gap: 18px;
      min-height: 360px;
    }}
    .cmp-right {{
      border-color: var(--secondary);
    }}
    .cmp-title {{
      font-family: 'Space Grotesk', sans-serif;
      font-size: 30px;
      font-weight: 700;
      letter-spacing: 0.1em;
      color: rgba(248, 250, 252, 0.72);
      text-transform: uppercase;
    }}
    .cmp-val {{
      font-family: 'Space Grotesk', sans-serif;
      font-size: 62px;
      font-weight: 700;
      line-height: 1.1;
      color: #ffffff;
    }}
    .cmp-right .cmp-val {{
      color: var(--secondary);
    }}
    .vs-badge {{
      position: absolute;
      top: 50%;
      left: 50%;
      transform: translate(-50%, -50%);
      width: 92px;
      height: 92px;
      border-radius: 999px;
      background: var(--secondary);
      color: var(--pill-text);
      font-family: 'Space Grotesk', sans-serif;
      font-size: 32px;
      font-weight: 700;
      display: flex;
      align-items: center;
      justify-content: center;
      border: 6px solid var(--bg1);
      box-shadow: 0 10px 28px rgba(0,0,0,0.45);
      z-index: 4;
    }}

    /* CTA Outro */
    .cta-pill {{
      margin-top: 10px;
      padding: 26px 56px;
      border-radius: 999px;
      background: linear-gradient(90deg, var(--primary), var(--secondary));
      color: var(--pill-text);
      font-family: 'Space Grotesk', sans-serif;
      font-size: 36px;
      font-weight: 700;
      letter-spacing: 0.08em;
      box-shadow: 0 18px 46px rgba(0,0,0,0.42);
    }}

    /* Viral Karaoke Captions (Safe Zone: bottom 310px above Shorts UI) */
    .cap-chunk {{
      top: auto !important;
      bottom: 300px;
      left: 60px;
      right: 60px;
      height: 200px;
      z-index: 30;
      display: flex;
      align-items: center;
      justify-content: center;
      pointer-events: none;
    }}
    .cap-box {{
      display: inline-flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: center;
      gap: 10px 22px;
      padding: 20px 38px;
      border-radius: 28px;
      background: rgba(5, 8, 16, 0.78);
      border: 1.5px solid rgba(255,255,255,0.16);
      box-shadow: 0 18px 44px rgba(0,0,0,0.52);
      max-width: 920px;
      text-align: center;
    }}
    .cap-word {{
      display: inline-block;
      font-family: 'Poppins', 'Noto Sans Devanagari', sans-serif;
      font-size: 48px;
      font-weight: 800;
      line-height: 1.15;
      color: rgba(255, 255, 255, 0.88);
      transform-origin: center center;
    }}
    .cap-word.is-accent {{
      color: var(--secondary);
    }}

    /* Cut Flash Transition Overlay */
    #cut-flash {{
      position: absolute;
      inset: 0;
      z-index: 40;
      background: linear-gradient(135deg, var(--primary), #ffffff);
      opacity: 0;
      pointer-events: none;
    }}
  </style>
</head>
<body>
  <div id="root" data-composition-id="root" data-width="{width}" data-height="{height}" data-start="0" data-duration="{total_dur:.3f}">
    <!-- Master Audio Track -->
    <audio id="master-audio" src="./master_audio.mp3" data-start="0" data-duration="{total_dur:.3f}" data-volume="1"></audio>

    <!-- Atmospheric Background -->
    <div class="bg-layer">
      <div class="bg-grid" id="bg-grid"></div>
      <div class="orb" id="orb-1"></div>
      <div class="orb" id="orb-2"></div>
      {particles_html}
      <div class="bg-vignette"></div>
    </div>

    <!-- Top Persistent Progress & Meta Chrome -->
    <div class="top-chrome">
      <div class="progress-track"><div id="progress-fill"></div></div>
      <div class="meta-row">
        <div class="ep-badge"><span class="ep-dot"></span><span>{esc(ep_tag)}</span></div>
        {f'<div class="handle-tag">{esc(handle)}</div>' if handle else ''}
      </div>
    </div>

    <!-- Scene Layers -->
    {scenes_html}

    <!-- Karaoke Word-Highlighted Captions -->
    {captions_html}

    <!-- Subtle Flash Cut Overlay -->
    <div id="cut-flash"></div>
  </div>

  <script src="./gsap.min.js"></script>
  <script>
    {vc_animate_js()}
    (function () {{
      const SCENES = {scenes_js_data};
      const CAPS = {caps_js_data};
      const TOTAL = {total_dur:.3f};
      const SECONDARY = {json.dumps(theme['secondary'])};
      const PRIMARY = {json.dumps(theme['primary'])};

      const tl = gsap.timeline({{ paused: true }});

      // Top progress bar linear fill across entire Short
      tl.fromTo("#progress-fill", {{ scaleX: 0 }}, {{ scaleX: 1, duration: TOTAL, ease: "none" }}, 0);

      // Slow living drift on background grid & orbs for continuous motion
      tl.fromTo("#orb-1", {{ x: -30, y: -20, scale: 1 }}, {{ x: 110, y: 120, scale: 1.18, duration: TOTAL, ease: "sine.inOut" }}, 0);
      tl.fromTo("#orb-2", {{ x: 30, y: 20, scale: 1.05 }}, {{ x: -120, y: -90, scale: 0.92, duration: TOTAL, ease: "sine.inOut" }}, 0);
      tl.fromTo("#bg-grid", {{ y: 0 }}, {{ y: -56, duration: TOTAL, ease: "none" }}, 0);

      // Gentle upward float for ambient particles
      for (let i = 0; i < 18; i++) {{
        const driftY = -(80 + (i % 5) * 45);
        const driftX = (i % 2 === 0 ? 1 : -1) * (18 + (i % 3) * 14);
        tl.to(`#pt-${{i}}`, {{ y: driftY, x: driftX, duration: TOTAL, ease: "none" }}, 0);
      }}

      // Per-scene choreography & tight cuts
      SCENES.forEach((sc, idx) => {{
        const sel = `#scene-${{sc.id}}`;
        const t0 = sc.start;
        const tEnd = sc.end;
        const isHook = idx === 0;
        const isLast = idx === SCENES.length - 1;

        // Subtle scene cut flash strictly BETWEEN scenes (keep frame 0 sharp for Shorts thumbnail)
        if (!isHook) {{
          tl.fromTo("#cut-flash",
            {{ opacity: 0.24 }},
            {{ opacity: 0, duration: 0.20, ease: "power2.out" }},
            t0
          );
        }}

        // Outer scene entrance zoom/fade & clean exit (hook visible at frame 0)
        if (isHook) {{
          tl.fromTo(`${{sel}} .scene-inner`,
            {{ opacity: 1, scale: 1.02, y: 0 }},
            {{ opacity: 1, scale: 1, y: 0, duration: 0.34, ease: "power3.out" }},
            0
          );
        }} else {{
          tl.fromTo(`${{sel}} .scene-inner`,
            {{ opacity: 0, scale: 0.94, y: 28 }},
            {{ opacity: 1, scale: 1, y: 0, duration: 0.34, ease: "back.out(1.4)" }},
            t0
          );
        }}

        // Staggered inner elements
        tl.fromTo(`${{sel}} .anim-drop`,
          {{ opacity: isHook ? 1 : 0, y: isHook ? -10 : -32 }},
          {{ opacity: 1, y: 0, duration: 0.32, ease: "power3.out" }},
          isHook ? 0 : t0 + 0.04
        );
        tl.fromTo(`${{sel}} .anim-pop`,
          {{ opacity: isHook ? 1 : 0, scale: isHook ? 0.9 : 0.72 }},
          {{ opacity: 1, scale: 1, duration: 0.42, ease: "back.out(1.65)" }},
          isHook ? 0 : t0 + 0.08
        );
        tl.fromTo(`${{sel}} .anim-slam`,
          {{ opacity: isHook ? 1 : 0, y: isHook ? 12 : 38, scale: 1.06 }},
          {{ opacity: 1, y: 0, scale: 1, duration: 0.36, ease: "power3.out" }},
          isHook ? 0 : t0 + 0.14
        );
        tl.fromTo(`${{sel}} .anim-left`,
          {{ opacity: 0, x: -70 }},
          {{ opacity: 1, x: 0, duration: 0.38, ease: "power3.out" }},
          t0 + 0.18
        );
        tl.fromTo(`${{sel}} .anim-right`,
          {{ opacity: 0, x: 70 }},
          {{ opacity: 1, x: 0, duration: 0.38, ease: "power3.out" }},
          t0 + 0.24
        );
        tl.fromTo(`${{sel}} .anim-rise`,
          {{ opacity: 0, y: 26 }},
          {{ opacity: 1, y: 0, duration: 0.38, ease: "power2.out" }},
          t0 + 0.24
        );
        tl.fromTo(`${{sel}} .anim-bar`,
          {{ scaleX: 0 }},
          {{ scaleX: 1, duration: 0.48, ease: "power3.out" }},
          t0 + 0.26
        );
        const sceneEl = document.getElementById("scene-" + sc.id);
        const bullets = sceneEl ? sceneEl.querySelectorAll(".anim-bullet") : [];
        bullets.forEach((b, bi) => {{
          tl.fromTo(b,
            {{ opacity: 0, x: -36 }},
            {{ opacity: 1, x: 0, duration: 0.34, ease: "power2.out" }},
            t0 + 0.32 + bi * 0.24
          );
        }});

        // Gentle rotating icon ring while scene plays
        const ring = sceneEl ? sceneEl.querySelector(".ring-outer") : null;
        if (ring) {{
          tl.fromTo(ring, {{ rotation: 0 }}, {{ rotation: 90, duration: sc.duration, ease: "none" }}, t0);
        }}

        // Subtle continuous Ken Burns scale breath during scene hold
        tl.to(`${{sel}} .scene-inner`,
          {{ scale: 1.035, duration: Math.max(0.5, sc.duration - 0.55), ease: "none" }},
          t0 + 0.35
        );

        // Big stat kinetic counter animation (deterministic via seekable timeline tween)
        if (sc.template === "big_stat" && sc.stat_value !== null && sc.stat_value !== undefined) {{
          const statEl = document.getElementById("stat-val-" + sc.id);
          const rawStr = String(sc.stat_value);
          const cleaned = rawStr.replace(/[^0-9.\\-]/g, "");
          const numeric = parseFloat(cleaned);
          if (statEl && !isNaN(numeric)) {{
            const isFloat = cleaned.includes(".");
            const prefix = rawStr.startsWith("-") ? "-" : (rawStr.startsWith("+") ? "+" : "");
            const absTarget = Math.abs(numeric);
            const counter = {{ v: 0 }};
            tl.to(counter, {{
              v: absTarget,
              duration: Math.min(1.3, Math.max(0.55, sc.duration * 0.34)),
              ease: "power2.out",
              onUpdate: () => {{
                const formatted = isFloat
                  ? counter.v.toFixed(1)
                  : Math.round(counter.v).toLocaleString("en-US");
                statEl.textContent = prefix + formatted;
              }}
            }}, t0 + 0.14);
          }}
        }}

        // Beat-synced script-driven visual component progress (HyperFrames scrub-safe)
        if (document.getElementById("vc-" + sc.id) && typeof window.vcAnimate === "function") {{
          const vcProxy = {{ t: 0 }};
          tl.to(vcProxy, {{
            t: sc.duration,
            duration: sc.duration,
            ease: "none",
            onUpdate: () => window.vcAnimate(sc.id, vcProxy.t, sc.duration),
          }}, t0);
        }}

        // Crisp exit before next cut
        if (!isLast) {{
          tl.to(`${{sel}} .scene-inner`,
            {{ opacity: 0, scale: 0.96, y: -18, duration: 0.16, ease: "power2.in" }},
            Math.max(t0 + 0.5, tEnd - 0.16)
          );
        }} else {{
          const pillEl = sceneEl ? sceneEl.querySelector(".cta-pill") : null;
          if (pillEl) {{
            tl.to(pillEl,
              {{ scale: 1.07, duration: 0.45, repeat: 3, yoyo: true, ease: "sine.inOut" }},
              t0 + 0.55
            );
          }}
        }}
      }});

      // Word-by-word karaoke caption highlights
      CAPS.forEach((cap) => {{
        const csel = `#${{cap.id}} .cap-box`;
        tl.fromTo(csel,
          {{ opacity: 0, y: 18, scale: 0.94 }},
          {{ opacity: 1, y: 0, scale: 1, duration: 0.16, ease: "back.out(1.6)" }},
          cap.start
        );
        cap.words.forEach((w, wi) => {{
          const wsel = `#${{w.id}}`;
          const hiColor = w.accent ? SECONDARY : PRIMARY;
          const nextStart = wi + 1 < cap.words.length ? cap.words[wi + 1].start : cap.end;
          const resetAt = Math.max(w.start + 0.05, Math.min(w.end, nextStart - 0.02));
          tl.fromTo(wsel,
            {{ scale: 1, color: w.accent ? SECONDARY : "rgba(255,255,255,0.88)" }},
            {{ scale: 1.07, color: hiColor, duration: 0.05, ease: "power2.out" }},
            w.start
          );
          tl.to(wsel,
            {{ scale: 1, color: w.accent ? SECONDARY : "#ffffff", duration: 0.04, ease: "none" }},
            resetAt
          );
        }});
        tl.to(csel,
          {{ opacity: 0, y: -10, duration: 0.10, ease: "power2.in" }},
          Math.max(cap.start + 0.12, cap.end - 0.10)
        );
      }});

      window.__timelines = window.__timelines || {{}};
      window.__timelines["root"] = tl;
    }})();
  </script>
</body>
</html>
"""

    index_path = project_dir / "index.html"
    index_path.write_text(index_html, encoding="utf-8")
    print(f"HyperFrames composition written: {index_path} ({width}x{height}, {total_dur:.2f}s)")
    return index_path
