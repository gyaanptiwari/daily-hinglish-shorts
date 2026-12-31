"""Build a dynamic 1080x1920 vertical Short in any of 6 Lemo-Opuscar-inspired styles.

Supported styles (rendered offline via src/render_frames.mjs):
  - halftone-dossier   Cream archive paper, rotated Ben-Day halftone dots, rubber stamps, dot wipes
  - dark-documentary   Matte black radar sweep, contour rings, cold blue echoes, warm amber target
  - swiss-motion       Museum white, exposed 12-column hairline grid, bold black & vermilion blocks
  - vintage-collage    Aged parchment, dashed compass rings, muted crimson/olive/brass taped cards
  - blueprint          Prussian blue drafting sheet, dual coordinate grid, cyan schematic callouts
  - whiteboard         Marker-board white, dot grid, hand-drawn line-boil boxes, highlighter swipes

Works dynamically for ANY 6–8 scene timeline.json produced by generate_audio.py.
"""

from __future__ import annotations

import html as html_mod
import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ASSETS_DIR = ROOT / "assets"

from visual_components import (
    VC_TECH_STAMPS,
    has_visual_spec,
    render_visual_html,
    vc_animate_js,
    vc_css,
)

CANVAS_STYLES = [
    "halftone-dossier",
    "dark-documentary",
    "swiss-motion",
    "vintage-collage",
    "blueprint",
    "whiteboard",
]

ALL_STYLES = [
    "halftone-dossier",
    "dark-documentary",
    "swiss-motion",
    "vintage-collage",
    "blueprint",
    "whiteboard",
    "neon-glass",
    "tech-hybrid-reel",
]

STYLE_PALETTES = {
    "halftone-dossier": {
        "name": "Halftone Dossier",
        "bg": "#F4ECDA",
        "bg_alt": "#14213D",
        "ink": "#14213D",
        "ink_alt": "#F4ECDA",
        "primary": "#2563EB",
        "secondary": "#F5B700",
        "stamp": "#D62828",
        "extra": "#0D9488",
        "card_bg": "#F4ECDA",
        "cap_bg": "#14213D",
        "cap_text": "#F4ECDA",
        "cap_accent": "#F5B700",
        "cap_active": "#60A5FA",
        "cap_shadow": "#2563EB",
        "headline_font": "'Fraunces', serif",
        "display_font": "'Bricolage', sans-serif",
        "mono_font": "'JBMono', monospace",
        "body_font": "'Poppins', 'Noto Sans Devanagari', sans-serif",
        "hud_prefix": "CASE",
        "transition": "dot_wipe",
        "texture": "paper_halftone",
        "boil": True,
        "stamps": True,
        "stamp_words": {
            "hook_impact": "UNREAL!",
            "big_stat": "FACT CHECK",
            "timeline_year": "ARCHIVED",
            "split_compare": "COMPARED",
            "fact_card": "EXHIBIT",
            "reveal_twist": "VERIFIED",
            "cta_outro": "CASE CLOSED",
        },
        "shadow_offset": 8,
        "border_w": 7,
        "card_radius": 18,
    },
    "dark-documentary": {
        "name": "Radar Sweep Documentary",
        "bg": "#060B12",
        "bg_alt": "#0A1420",
        "ink": "#EEF2F6",
        "ink_alt": "#EEF2F6",
        "primary": "#7CC4FA",
        "secondary": "#F2C48D",
        "stamp": "#FF8C78",
        "extra": "#3B82F6",
        "card_bg": "rgba(10, 22, 36, 0.88)",
        "cap_bg": "rgba(8, 16, 26, 0.90)",
        "cap_text": "#EEF2F6",
        "cap_accent": "#F2C48D",
        "cap_active": "#7CC4FA",
        "cap_shadow": "#7CC4FA",
        "headline_font": "'Space Grotesk', 'Noto Sans Devanagari', sans-serif",
        "display_font": "'Space Grotesk', sans-serif",
        "mono_font": "'JBMono', monospace",
        "body_font": "'Poppins', 'Noto Sans Devanagari', sans-serif",
        "hud_prefix": "SCAN",
        "transition": "scan_wipe",
        "texture": "radar_sweep",
        "boil": False,
        "stamps": False,
        "stamp_words": {},
        "shadow_offset": 0,
        "border_w": 2,
        "card_radius": 10,
    },
    "swiss-motion": {
        "name": "Swiss Motion Graphics",
        "bg": "#F6F5F0",
        "bg_alt": "#0A0A0A",
        "ink": "#0A0A0A",
        "ink_alt": "#F6F5F0",
        "primary": "#E11D48",
        "secondary": "#FACC15",
        "stamp": "#E11D48",
        "extra": "#2563EB",
        "card_bg": "#FFFFFF",
        "cap_bg": "#0A0A0A",
        "cap_text": "#FFFFFF",
        "cap_accent": "#FACC15",
        "cap_active": "#FB7185",
        "cap_shadow": "#E11D48",
        "headline_font": "'Bricolage', 'Noto Sans Devanagari', sans-serif",
        "display_font": "'Bricolage', sans-serif",
        "mono_font": "'JBMono', monospace",
        "body_font": "'Poppins', 'Noto Sans Devanagari', sans-serif",
        "hud_prefix": "FIG",
        "transition": "bar_wipe",
        "texture": "swiss_grid",
        "boil": False,
        "stamps": True,
        "stamp_words": {
            "hook_impact": "ALERT",
            "big_stat": "KEY DATA",
            "timeline_year": "ARCHIVE",
            "split_compare": "RATIO",
            "fact_card": "DETAIL",
            "reveal_twist": "CORE FACT",
            "cta_outro": "FILED",
        },
        "shadow_offset": 0,
        "border_w": 5,
        "card_radius": 0,
    },
    "vintage-collage": {
        "name": "Vintage Engraving Collage",
        "bg": "#E8DCC2",
        "bg_alt": "#2B2118",
        "ink": "#231A12",
        "ink_alt": "#F2E8D5",
        "primary": "#8B2635",
        "secondary": "#B45309",
        "stamp": "#8B2635",
        "extra": "#4D5D3B",
        "card_bg": "#F2E8D5",
        "cap_bg": "#231A12",
        "cap_text": "#F2E8D5",
        "cap_accent": "#EAB308",
        "cap_active": "#FDE68A",
        "cap_shadow": "#8B2635",
        "headline_font": "'Fraunces', serif",
        "display_font": "'Fraunces', serif",
        "mono_font": "'JBMono', monospace",
        "body_font": "'Poppins', 'Noto Sans Devanagari', sans-serif",
        "hud_prefix": "PLATE",
        "transition": "dot_wipe",
        "texture": "parchment_compass",
        "boil": True,
        "stamps": True,
        "stamp_words": {
            "hook_impact": "STRANGE",
            "big_stat": "MEASURED",
            "timeline_year": "HISTORIC",
            "split_compare": "CONTRAST",
            "fact_card": "NOTE",
            "reveal_twist": "UNSEEN",
            "cta_outro": "FINIS",
        },
        "shadow_offset": 6,
        "border_w": 5,
        "card_radius": 6,
    },
    "blueprint": {
        "name": "Engineering Blueprint",
        "bg": "#0E3B6E",
        "bg_alt": "#082547",
        "ink": "#F0F9FF",
        "ink_alt": "#F0F9FF",
        "primary": "#67E8F9",
        "secondary": "#FDE047",
        "stamp": "#FDE047",
        "extra": "#38BDF8",
        "card_bg": "rgba(8, 37, 71, 0.80)",
        "cap_bg": "#071D38",
        "cap_text": "#F0F9FF",
        "cap_accent": "#FDE047",
        "cap_active": "#67E8F9",
        "cap_shadow": "#38BDF8",
        "headline_font": "'Space Grotesk', 'Noto Sans Devanagari', sans-serif",
        "display_font": "'JBMono', monospace",
        "mono_font": "'JBMono', monospace",
        "body_font": "'Poppins', 'Noto Sans Devanagari', sans-serif",
        "hud_prefix": "DWG",
        "transition": "scan_wipe",
        "texture": "blueprint_grid",
        "boil": False,
        "stamps": True,
        "stamp_words": {
            "hook_impact": "SPEC 01",
            "big_stat": "METRIC",
            "timeline_year": "REV DATE",
            "split_compare": "COMPARE",
            "fact_card": "NOTES",
            "reveal_twist": "KEY FIND",
            "cta_outro": "APPROVED",
        },
        "shadow_offset": 0,
        "border_w": 3,
        "card_radius": 4,
    },
    "whiteboard": {
        "name": "Whiteboard Explainer",
        "bg": "#FAFAF7",
        "bg_alt": "#FEF9C3",
        "ink": "#1E293B",
        "ink_alt": "#1E293B",
        "primary": "#2563EB",
        "secondary": "#FACC15",
        "stamp": "#DC2626",
        "extra": "#16A34A",
        "card_bg": "#FFFFFF",
        "cap_bg": "#1E293B",
        "cap_text": "#FFFFFF",
        "cap_accent": "#FACC15",
        "cap_active": "#60A5FA",
        "cap_shadow": "#2563EB",
        "headline_font": "'Bricolage', 'Noto Sans Devanagari', sans-serif",
        "display_font": "'Bricolage', sans-serif",
        "mono_font": "'JBMono', monospace",
        "body_font": "'Poppins', 'Noto Sans Devanagari', sans-serif",
        "hud_prefix": "NOTE",
        "transition": "bar_wipe",
        "texture": "whiteboard_dots",
        "boil": True,
        "stamps": False,
        "stamp_words": {},
        "shadow_offset": 5,
        "border_w": 6,
        "card_radius": 22,
    },
}

SVG_ICONS = {
    "flame": '<path d="M12 2c1.5 3.5 5 5.6 5 10a5 5 0 0 1-10 0c0-2 1-3.8 2-5-.2 1.8.8 3 2 3 0-3 0-5.5 1-8z" stroke="currentColor" stroke-width="2" stroke-linejoin="round" fill="none"/><path d="M12 13c1 1.2 2 2.2 2 3.6a2 2 0 1 1-4 0c0-1.4 1-2.4 2-3.6z" fill="currentColor" opacity="0.45"/>',
    "globe": '<circle cx="12" cy="12" r="9" stroke="currentColor" stroke-width="2" fill="none"/><ellipse cx="12" cy="12" rx="4" ry="9" stroke="currentColor" stroke-width="1.7" fill="none"/><path d="M3 9h18M3 15h18" stroke="currentColor" stroke-width="1.7"/>',
    "flask": '<path d="M9 3h6M10 3v5l-5.2 9.2A2.5 2.5 0 0 0 7 21h10a2.5 2.5 0 0 0 2.2-3.8L14 8V3" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" fill="none"/><path d="M7.5 15h9" stroke="currentColor" stroke-width="2" opacity="0.65"/>',
    "clock": '<circle cx="12" cy="12" r="9" stroke="currentColor" stroke-width="2" fill="none"/><path d="M12 7v5l3.5 2" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/>',
    "bolt": '<path d="M13 2L4 14h7l-1 8 9-12h-7l1-8z" stroke="currentColor" stroke-width="2" stroke-linejoin="round" fill="currentColor" fill-opacity="0.22"/>',
    "atom": '<circle cx="12" cy="12" r="2.2" fill="currentColor"/><ellipse cx="12" cy="12" rx="9.5" ry="3.8" stroke="currentColor" stroke-width="1.7" fill="none"/><ellipse cx="12" cy="12" rx="9.5" ry="3.8" stroke="currentColor" stroke-width="1.7" fill="none" transform="rotate(60 12 12)"/><ellipse cx="12" cy="12" rx="9.5" ry="3.8" stroke="currentColor" stroke-width="1.7" fill="none" transform="rotate(120 12 12)"/>',
    "compass": '<circle cx="12" cy="12" r="9" stroke="currentColor" stroke-width="2" fill="none"/><polygon points="15.5,8.5 13.5,13.5 8.5,15.5 10.5,10.5" stroke="currentColor" stroke-width="1.7" fill="currentColor" fill-opacity="0.3"/>',
    "eye": '<path d="M2.5 12s3.5-6.5 9.5-6.5S21.5 12 21.5 12s-3.5 6.5-9.5 6.5S2.5 12 2.5 12z" stroke="currentColor" stroke-width="2" fill="none"/><circle cx="12" cy="12" r="3.2" stroke="currentColor" stroke-width="2" fill="currentColor" fill-opacity="0.35"/>',
    "mountain": '<path d="M3 19l6.5-11 4.5 7 3-4.5L21 19H3z" stroke="currentColor" stroke-width="2" stroke-linejoin="round" fill="currentColor" fill-opacity="0.18"/>',
    "rocket": '<path d="M12 2.5c3.5 2.5 5 6.5 5 11.5H7c0-5 1.5-9 5-11.5z" stroke="currentColor" stroke-width="2" fill="currentColor" fill-opacity="0.18"/><circle cx="12" cy="9.5" r="1.8" fill="currentColor"/><path d="M7 14l-2.5 3.5L7 17m10-3l2.5 3.5L17 17M10 18l2 3.5 2-3.5" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" fill="none"/>',
    "crown": '<path d="M3 18l1.8-9 4.7 4L12 6l2.5 7 4.7-4L21 18H3z" stroke="currentColor" stroke-width="2" stroke-linejoin="round" fill="currentColor" fill-opacity="0.22"/><path d="M4 21h16" stroke="currentColor" stroke-width="2" stroke-linecap="round"/>',
    "wave": '<path d="M3 10c2.2 0 2.2-3 4.5-3s2.3 3 4.5 3 2.3-3 4.5-3 2.3 3 4.5 3M3 16c2.2 0 2.2-3 4.5-3s2.3 3 4.5 3 2.3-3 4.5-3 2.3 3 4.5 3" stroke="currentColor" stroke-width="2" stroke-linecap="round" fill="none"/>',
    "sparkles": '<path d="M12 3l1.8 5.2L19 10l-5.2 1.8L12 17l-1.8-5.2L5 10l5.2-1.8L12 3z" stroke="currentColor" stroke-width="1.9" stroke-linejoin="round" fill="currentColor" fill-opacity="0.22"/><path d="M18.5 16l.8 2.2 2.2.8-2.2.8-.8 2.2-.8-2.2-2.2-.8 2.2-.8.8-2.2z" fill="currentColor"/>',
    "skull": '<circle cx="12" cy="10" r="6.5" stroke="currentColor" stroke-width="2" fill="none"/><path d="M9 16v3.5h6V16" stroke="currentColor" stroke-width="2" stroke-linejoin="round" fill="none"/><circle cx="9.8" cy="10.2" r="1.4" fill="currentColor"/><circle cx="14.2" cy="10.2" r="1.4" fill="currentColor"/>',
    "book": '<path d="M4 5.5A2.5 2.5 0 0 1 6.5 3H12v17H6.5A2.5 2.5 0 0 0 4 22.5v-17zM20 5.5A2.5 2.5 0 0 0 17.5 3H12v17h5.5a2.5 2.5 0 0 1 2.5 2.5v-17z" stroke="currentColor" stroke-width="2" stroke-linejoin="round" fill="currentColor" fill-opacity="0.12"/>',
    "heart": '<path d="M12 20.5s-7.5-4.7-7.5-10.3a4.3 4.3 0 0 1 7.5-2.8 4.3 4.3 0 0 1 7.5 2.8c0 5.6-7.5 10.3-7.5 10.3z" stroke="currentColor" stroke-width="2" stroke-linejoin="round" fill="currentColor" fill-opacity="0.22"/>',
}


def esc(val: object) -> str:
    return html_mod.escape(str(val or ""))


def icon_svg(name: str, cls: str = "prop-svg") -> str:
    body = SVG_ICONS.get(name, SVG_ICONS["sparkles"])
    return f'<svg class="{cls}" viewBox="0 0 24 24" aria-hidden="true">{body}</svg>'


def norm_word(w: str) -> str:
    return "".join(c for c in w.lower() if c.isalnum())


def pick_next_style(history_path: Path | None = None, tracker_path: Path | None = None) -> str:
    """Pick the next style in ALL_STYLES rotation, avoiding repeating the previous run."""
    recent_style = None
    if tracker_path and tracker_path.exists():
        try:
            entries = json.loads(tracker_path.read_text(encoding="utf-8"))
            if entries:
                recent_style = entries[0].get("style")
        except Exception:
            pass
    if recent_style in ALL_STYLES:
        idx = (ALL_STYLES.index(recent_style) + 1) % len(ALL_STYLES)
        return ALL_STYLES[idx]
    # Otherwise rotate deterministically by episode count
    count = 0
    if history_path and history_path.exists():
        try:
            count = len(json.loads(history_path.read_text(encoding="utf-8")))
        except Exception:
            pass
    return ALL_STYLES[count % len(ALL_STYLES)]


def build_scene_markup(scene: dict, idx: int, total: int, pal: dict, handle: str) -> str:
    sid = scene["id"]
    tpl = scene.get("template", "fact_card")
    eyebrow = esc(scene.get("eyebrow", "DAILY FACT"))
    headline = esc(scene.get("headline", ""))
    subtext = esc(scene.get("subtext", ""))
    icon = icon_svg(scene.get("icon", "sparkles"))
    boil_cls = "boil" if pal["boil"] else ""
    shadow_on = pal["shadow_offset"] > 0
    hl_cls = "hl-wrap has-shadow" if shadow_on else "hl-wrap"
    is_dark_twist = tpl == "reveal_twist" and pal["name"] in ("Halftone Dossier", "Vintage Engraving Collage", "Swiss Motion Graphics")
    sc_cls = "scene-node dark-invert" if is_dark_twist else "scene-node"
    is_light_style = pal["name"] in ("Halftone Dossier", "Swiss Motion Graphics", "Vintage Engraving Collage", "Marker Whiteboard")

    stamp_html = ""
    if pal["stamps"]:
        if has_visual_spec(scene):
            st_label = esc(VC_TECH_STAMPS.get(scene["visual"]["type"], "TECH"))
        else:
            st_label = esc(pal["stamp_words"].get(tpl, "FACT"))
        stamp_html = f'<div class="stamp" id="st-{sid}">{st_label}</div>'

    if has_visual_spec(scene):
        vis_html = render_visual_html(scene, dark_surface=(is_dark_twist or not is_light_style))
        vtype = scene["visual"]["type"]
        hl_sz = "hl-hero" if vtype in ("recap_table",) else "hl-mid vc-hl-tight"
        sub_html = f'<div class="sub-note vc-sub-tight">{subtext}</div>' if (subtext and vtype != "recap_table") else ""
        body = f"""
          <div class="eyebrow-tag{' twist-tag' if tpl == 'reveal_twist' else ''}">{eyebrow}</div>
          <div class="{hl_cls} {hl_sz}">
            {f'<div class="hl-shadow">{headline}</div>' if shadow_on else ''}
            <div class="hl-main">{headline}</div>
          </div>
          {vis_html}
          {sub_html}
          {stamp_html}
        """
        return f'<div class="{sc_cls} has-vc" id="sc-{sid}" data-tpl="{esc(tpl)}" style="opacity:0;">{body}</div>'

    if tpl == "hook_impact":
        body = f"""
          <div class="eyebrow-tag">{eyebrow}</div>
          <div class="{hl_cls} hl-hero">
            {f'<div class="hl-shadow">{headline}</div>' if shadow_on else ''}
            <div class="hl-main">{headline}</div>
          </div>
          <div class="hero-plate {boil_cls}" id="prop-{sid}">
            <div class="plate-tape"></div>
            <div class="plate-icon">{icon}</div>
            <div class="plate-label">{esc(scene.get("eyebrow", "CASE FILE"))}</div>
          </div>
          {f'<div class="sub-note">{subtext}</div>' if subtext else ''}
          {stamp_html}
        """
    elif tpl == "big_stat":
        stat_val = esc(scene.get("stat_value", "100"))
        stat_suf = esc(scene.get("stat_suffix", ""))
        stat_lbl = esc(scene.get("stat_label", eyebrow))
        body = f"""
          <div class="eyebrow-tag">EXHIBIT {idx:02d} · {eyebrow}</div>
          <div class="stat-hero-wrap">
            <div class="giant-num" id="stat-{sid}" data-target="{stat_val}">{stat_val}</div>
            {f'<div class="stat-suffix">{stat_suf}</div>' if stat_suf else ''}
          </div>
          <div class="style-card {boil_cls}" id="prop-{sid}">
            <div class="card-kicker">{stat_lbl}</div>
            <div class="card-title">{headline}</div>
            {f'<div class="card-sub">{subtext}</div>' if subtext else ''}
          </div>
          {stamp_html}
        """
    elif tpl == "timeline_year":
        year = esc(scene.get("year", "1983"))
        ev_lbl = esc(scene.get("event_label", eyebrow))
        body = f"""
          <div class="eyebrow-tag">EXHIBIT {idx:02d} · {eyebrow}</div>
          <div class="giant-num year-num">{year}</div>
          <div class="style-card {boil_cls}" id="prop-{sid}">
            <div class="plate-tape"></div>
            <div class="card-kicker">{ev_lbl}</div>
            <div class="card-title">{headline}</div>
            {f'<div class="card-sub">{subtext}</div>' if subtext else ''}
            <div class="tl-icon-row">
              <div class="mini-badge">{icon}</div>
              <div class="tl-bar"><div class="tl-bar-fill"></div></div>
            </div>
          </div>
          {stamp_html}
        """
    elif tpl == "split_compare":
        lt = esc(scene.get("left_title", "BEFORE"))
        lv = esc(scene.get("left_value", "—"))
        rt = esc(scene.get("right_title", "AFTER"))
        rv = esc(scene.get("right_value", "—"))
        body = f"""
          <div class="eyebrow-tag">EXHIBIT {idx:02d} · {eyebrow}</div>
          <div class="{hl_cls} hl-mid">
            {f'<div class="hl-shadow">{headline}</div>' if shadow_on else ''}
            <div class="hl-main">{headline}</div>
          </div>
          <div class="compare-row" id="prop-{sid}">
            <div class="cmp-card cmp-a {boil_cls}">
              <div class="plate-tape small-tape"></div>
              <div class="cmp-kicker">{lt}</div>
              <div class="cmp-pill cmp-pill-a">{lv}</div>
            </div>
            <div class="vs-circle">VS</div>
            <div class="cmp-card cmp-b {boil_cls}">
              <div class="plate-tape small-tape"></div>
              <div class="cmp-kicker">{rt}</div>
              <div class="cmp-pill cmp-pill-b">{rv}</div>
            </div>
          </div>
          {f'<div class="sub-note">{subtext}</div>' if subtext else ''}
          {stamp_html}
        """
    elif tpl == "reveal_twist":
        body = f"""
          <div class="eyebrow-tag twist-tag">{eyebrow}</div>
          <div class="{hl_cls} hl-hero">
            {f'<div class="hl-shadow">{headline}</div>' if shadow_on else ''}
            <div class="hl-main">{headline}</div>
          </div>
          <div class="twist-burst {boil_cls}" id="prop-{sid}">
            <div class="burst-icon">{icon}</div>
          </div>
          {f'<div class="sub-note">{subtext}</div>' if subtext else ''}
          {stamp_html}
        """
    elif tpl == "cta_outro":
        btn_html = f'<div class="cta-btn" id="cta-btn-{sid}">{esc(handle)}</div>' if handle else ""
        body = f"""
          <div class="eyebrow-tag">{eyebrow}</div>
          <div class="{hl_cls} hl-hero">
            {f'<div class="hl-shadow">{headline}</div>' if shadow_on else ''}
            <div class="hl-main">{headline}</div>
          </div>
          <div class="style-card cta-card {boil_cls}" id="prop-{sid}">
            <div class="cta-icon">{icon}</div>
            {f'<div class="card-sub cta-sub">{subtext}</div>' if subtext else ''}
            {btn_html}
          </div>
          {stamp_html}
        """
    else:  # fact_card
        bullets = scene.get("bullets") or []
        b_html = "".join(
            f'<div class="bullet-card"><span class="b-idx">{bi+1:02d} /</span><span>{esc(b)}</span></div>'
            for bi, b in enumerate(bullets[:3])
        )
        body = f"""
          <div class="eyebrow-tag">EXHIBIT {idx:02d} · {esc(scene.get("badge", eyebrow))}</div>
          <div class="{hl_cls} hl-mid">
            {f'<div class="hl-shadow">{headline}</div>' if shadow_on else ''}
            <div class="hl-main">{headline}</div>
          </div>
          <div class="fact-icon-bar {boil_cls}" id="prop-{sid}">
            <div class="mini-badge">{icon}</div>
            <div class="fact-line"></div>
            <div class="fact-step">STEP {idx:02d}/{total:02d}</div>
          </div>
          {f'<div class="sub-note fact-sub">{subtext}</div>' if subtext else ''}
          <div class="bullet-stack">{b_html}</div>
          {stamp_html}
        """

    return f'<div class="{sc_cls}" id="sc-{sid}" data-tpl="{esc(tpl)}" style="opacity:0;">{body}</div>'


def build_styled_project(timeline: dict, project_dir: Path, cfg: dict, style_slug: str) -> Path:
    if style_slug not in STYLE_PALETTES:
        raise ValueError(f"Unknown canvas style: {style_slug}")
    pal = STYLE_PALETTES[style_slug]

    if project_dir.exists():
        shutil.rmtree(project_dir)
    (project_dir / "fonts").mkdir(parents=True, exist_ok=True)

    # Copy all bundled local fonts so rendering is 100% offline & deterministic
    for f in (ASSETS_DIR / "fonts").glob("*.woff2"):
        shutil.copy2(f, project_dir / "fonts" / f.name)
    shutil.copy2(Path(timeline["master_audio"]), project_dir / "master_audio.mp3")

    scenes = timeline["scenes"]
    total_dur = float(timeline["total_duration"])
    handle = cfg.get("channel_handle", "").strip()
    ep_tag = timeline.get("episode_tag", "DAILY FACT")

    # Build caption word timing & accent map (splits multi-word phrases cleanly)
    accent_map: dict[int, set[str]] = {}
    for s in scenes:
        toks: set[str] = set()
        for ph in s.get("accent_words", []):
            for tok in str(ph).split():
                nt = norm_word(tok)
                if nt:
                    toks.add(nt)
        accent_map[s["id"]] = toks

    caps_js = []
    for ch in timeline["captions"]:
        ws = []
        for w in ch["words"]:
            sid = w.get("scene_id", 1)
            ws.append({
                "word": w["word"],
                "start": w["start"],
                "end": w["end"],
                "accent": norm_word(w["word"]) in accent_map.get(sid, set()),
            })
        if ws:
            caps_js.append({"start": ch["start"], "end": ch["end"] + 0.08, "words": ws})

    scenes_js = [
        {
            "id": s["id"],
            "tpl": s.get("template", "fact_card"),
            "start": s["start"],
            "end": s["end"],
            "stat_value": s.get("stat_value"),
        }
        for s in scenes
    ]

    scenes_markup = "\n".join(build_scene_markup(s, i, len(scenes), pal, handle) for i, s in enumerate(scenes, start=1))

    is_light_base = style_slug in ("halftone-dossier", "swiss-motion", "vintage-collage", "whiteboard")
    shadow_css = f"{pal['shadow_offset'] + 4}px {pal['shadow_offset'] + 4}px 0 {pal['ink']}" if pal["shadow_offset"] > 0 else "none"
    hud_shadow = f"6px 6px 0 {pal['primary']}" if pal["shadow_offset"] > 0 else "none"
    cap_shadow = f"10px 10px 0 {pal['cap_shadow']}" if pal["shadow_offset"] > 0 else f"0 14px 36px rgba(0,0,0,0.45)"
    tape_display = "block" if style_slug in ("halftone-dossier", "vintage-collage") else "none"
    num_stroke = f"-webkit-text-stroke: 7px {pal['ink']};" if is_light_base and style_slug != "swiss-motion" else ""

    index_html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<title>{esc(timeline['title'])}</title>
<style>
  @font-face {{ font-family:'Fraunces'; src:url('./fonts/fraunces-900.woff2') format('woff2'); font-weight:900; font-display:block; }}
  @font-face {{ font-family:'Bricolage'; src:url('./fonts/display-800.woff2') format('woff2'); font-weight:800; font-display:block; }}
  @font-face {{ font-family:'JBMono'; src:url('./fonts/jbmono-800.woff2') format('woff2'); font-weight:800; font-display:block; }}
  @font-face {{ font-family:'Space Grotesk'; src:url('./fonts/space-grotesk-700.woff2') format('woff2'); font-weight:700; font-display:block; }}
  @font-face {{ font-family:'Poppins'; src:url('./fonts/poppins-600.woff2') format('woff2'); font-weight:600; font-display:block; }}
  @font-face {{ font-family:'Poppins'; src:url('./fonts/poppins-800.woff2') format('woff2'); font-weight:800; font-display:block; }}
  @font-face {{ font-family:'Noto Sans Devanagari'; src:url('./fonts/noto-deva-700.woff2') format('woff2'); font-weight:700; font-display:block; }}

  :root {{
    --bg: {pal['bg']};
    --bg-alt: {pal['bg_alt']};
    --ink: {pal['ink']};
    --ink-alt: {pal['ink_alt']};
    --primary: {pal['primary']};
    --secondary: {pal['secondary']};
    --stamp: {pal['stamp']};
    --extra: {pal['extra']};
    --card-bg: {pal['card_bg']};
    --cap-bg: {pal['cap_bg']};
    --cap-text: {pal['cap_text']};
    --cap-accent: {pal['cap_accent']};
    --cap-active: {pal['cap_active']};
    --vc-surface: {'#FFF9EC' if style_slug == 'halftone-dossier' else pal['card_bg']};
    --vc-node-bg: {'#FFFDF7' if style_slug in ('halftone-dossier', 'whiteboard') else ('#FFFFFF' if style_slug == 'swiss-motion' else ('#F5EDD8' if style_slug == 'vintage-collage' else 'rgba(15, 29, 48, 0.90)'))};
    --vc-ink: {pal['ink']};
    --vc-muted: {'#475569' if is_light_base else '#94A3B8'};
    --vc-border: {pal['ink'] if is_light_base else pal['primary']};
    --vc-border-soft: {'rgba(20, 33, 61, 0.22)' if is_light_base else 'rgba(148, 163, 184, 0.28)'};
    --vc-border-w: {max(2, pal['border_w'] - 2)}px;
    --vc-accent: {pal['primary']};
    --vc-accent-ink: {'#FFFFFF' if is_light_base else '#061220'};
    --vc-th-bg: {'rgba(20, 33, 61, 0.08)' if is_light_base else 'rgba(56, 189, 248, 0.14)'};
    --vc-code-bg: {'#14213D' if style_slug == 'halftone-dossier' else ('#1E293B' if is_light_base else '#09111E')};
    --vc-code-ink: #F1F5F9;
    --vc-font-mono: {pal['mono_font']};
    --vc-font-sans: {pal['body_font']};
    --vc-radius: {pal['card_radius']}px;
    --vc-shadow: {shadow_css if pal['shadow_offset'] > 0 else '0 14px 36px rgba(0,0,0,0.32)'};
  }}
  .scene-node.dark-invert {{
    --vc-surface: rgba(15, 25, 44, 0.94);
    --vc-node-bg: rgba(23, 36, 62, 0.96);
    --vc-ink: {pal['ink_alt']};
    --vc-muted: #CBD5E1;
    --vc-border: {pal['secondary']};
    --vc-border-soft: rgba(244, 236, 218, 0.24);
    --vc-accent: {pal['secondary']};
    --vc-accent-ink: #0F172A;
    --vc-th-bg: rgba(245, 183, 0, 0.15);
    --vc-code-bg: #0B1222;
  }}
  .scene-node.has-vc {{
    padding: 195px 56px 395px 56px;
    gap: 28px;
    justify-content: center;
  }}
  .vc-hl-tight {{ font-size: 62px !important; line-height: 1.06 !important; }}
  .vc-sub-tight {{ font-size: 27px !important; line-height: 1.25 !important; opacity: 0.92; }}
{vc_css()}
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  html, body {{
    width: 1080px; height: 1920px; overflow: hidden;
    background: var(--bg); color: var(--ink);
    font-family: {pal['body_font']};
  }}
  #stage {{ position:relative; width:1080px; height:1920px; overflow:hidden; background:var(--bg); }}
  #camera {{ position:absolute; inset:0; transform-origin:540px 960px; }}
  #bg-canvas, #wipe-canvas, #grain-canvas, #paper-canvas {{
    position:absolute; inset:0; width:1080px; height:1920px; pointer-events:none;
  }}
  #bg-canvas {{ z-index: 1; }}
  #scene-layer {{ position:absolute; inset:0; z-index:5; }}
  #hud {{ position:absolute; inset:0; z-index:12; pointer-events:none; }}
  #cap-layer {{ position:absolute; inset:0; z-index:16; pointer-events:none; }}
  #wipe-canvas {{ z-index:20; }}
  #flash {{ position:absolute; inset:0; z-index:25; background:#fff; opacity:0; pointer-events:none; }}
  #paper-canvas {{ z-index:30; mix-blend-mode:multiply; opacity:{'0.88' if style_slug in ('halftone-dossier','vintage-collage') else '0.0'}; }}
  #grain-canvas {{ z-index:31; }}

  /* HUD */
  .hud-chip {{
    position:absolute; top:66px; display:inline-flex; align-items:center; gap:12px;
    padding:12px 22px; font-family:{pal['mono_font']}; font-size:23px; font-weight:800;
    letter-spacing:0.08em; border:{max(2, pal['border_w']-2)}px solid var(--ink);
    background:{pal['bg'] if is_light_base else 'rgba(10,20,36,0.75)'};
    color:var(--ink); box-shadow:{hud_shadow}; border-radius:{min(6, pal['card_radius'])}px;
  }}
  #hud-left {{ left:56px; }}
  #hud-right {{ right:56px; }}
  .rec-dot {{ width:12px; height:12px; border-radius:50%; background:var(--stamp); }}
  #hud-progress {{
    position:absolute; top:144px; left:56px; right:56px; height:10px;
    border:{max(1, pal['border_w']-3)}px solid var(--ink);
    background:{'rgba(255,255,255,0.12)' if not is_light_base else 'rgba(0,0,0,0.08)'};
  }}
  #hud-prog-fill {{ height:100%; width:100%; background:var(--primary); transform-origin:left center; transform:scaleX(0); }}

  /* Scenes */
  .scene-node {{
    position:absolute; inset:0; padding:215px 68px 525px 68px;
    display:flex; flex-direction:column; align-items:flex-start; justify-content:center; gap:30px;
  }}
  .eyebrow-tag {{
    display:inline-block; padding:10px 22px;
    background:{pal['ink'] if is_light_base else pal['primary']};
    color:{pal['secondary'] if is_light_base else '#061220'};
    font-family:{pal['mono_font']}; font-size:23px; font-weight:800;
    letter-spacing:0.12em; text-transform:uppercase;
    box-shadow:{f"5px 5px 0 {pal['secondary']}" if is_light_base and pal['shadow_offset']>0 else "none"};
  }}
  .twist-tag {{ background:var(--secondary); color:#111; }}
  .hl-wrap {{
    position:relative; width:100%;
    font-family:{pal['headline_font']}; font-weight:900;
    line-height:1.05; letter-spacing:-0.02em; color:var(--ink);
  }}
  .hl-hero {{ font-size:86px; }}
  .hl-mid {{ font-size:70px; }}
  .hl-shadow {{
    position:absolute; left:{pal['shadow_offset']}px; top:{pal['shadow_offset']}px;
    color:var(--primary); opacity:0.78;
    {'mix-blend-mode:multiply;' if is_light_base else ''}
    z-index:0;
  }}
  .hl-main {{ position:relative; z-index:1; }}
  .sub-note {{
    font-size:33px; font-weight:600; line-height:1.34; color:var(--ink); opacity:0.88; max-width:920px;
  }}

  /* Cards & Plates */
  .hero-plate, .style-card {{
    position:relative; width:100%; padding:44px 40px;
    background:var(--card-bg); border:{pal['border_w']}px solid var(--ink);
    border-radius:{pal['card_radius']}px; box-shadow:{shadow_css};
  }}
  .hero-plate {{
    display:flex; flex-direction:column; align-items:center; justify-content:center; gap:22px;
    min-height:360px; background:{pal['card_bg']};
  }}
  .plate-tape {{
    display:{tape_display}; position:absolute; top:-20px; left:50%; transform:translateX(-50%) rotate(-2deg);
    width:150px; height:34px; background:#E6D2A2; border:3px solid var(--ink); opacity:0.92;
  }}
  .small-tape {{ width:108px; height:26px; top:-15px; }}
  .plate-icon {{
    width:180px; height:180px; border-radius:999px;
    display:flex; align-items:center; justify-content:center;
    background:{pal['secondary'] if is_light_base else 'rgba(124,196,250,0.14)'};
    border:{max(2, pal['border_w']-1)}px solid {pal['ink'] if is_light_base else pal['primary']};
    color:{pal['ink'] if is_light_base else pal['secondary']};
  }}
  .prop-svg {{ width:104px; height:104px; }}
  .plate-label {{
    padding:10px 26px; background:{pal['ink'] if is_light_base else pal['primary']};
    color:{pal['secondary'] if is_light_base else '#061220'};
    font-family:{pal['mono_font']}; font-size:24px; font-weight:800; letter-spacing:0.1em;
  }}

  .card-kicker {{
    font-family:{pal['mono_font']}; font-size:24px; font-weight:800;
    color:var(--primary); letter-spacing:0.1em; text-transform:uppercase; margin-bottom:12px;
  }}
  .card-title {{
    font-family:{pal['headline_font']}; font-size:52px; font-weight:900; line-height:1.1; color:var(--ink);
  }}
  .card-sub {{ font-size:30px; font-weight:600; color:var(--ink); opacity:0.86; margin-top:14px; line-height:1.34; }}

  /* Giant Stat & Year */
  .stat-hero-wrap {{ display:flex; align-items:baseline; gap:24px; flex-wrap:wrap; }}
  .giant-num {{
    font-family:{pal['display_font']}; font-size:240px; font-weight:800;
    line-height:0.9; letter-spacing:-0.04em; color:var(--secondary);
    {num_stroke}
  }}
  .year-num {{ font-size:210px; color:var(--primary); {num_stroke} }}
  .stat-suffix {{
    font-family:{pal['mono_font']}; font-size:56px; font-weight:800; color:var(--stamp);
    text-transform:uppercase;
  }}
  .tl-icon-row {{ display:flex; align-items:center; gap:22px; margin-top:26px; }}
  .mini-badge {{
    width:88px; height:88px; flex-shrink:0; border-radius:{min(20, max(6, pal['card_radius']))}px;
    background:{pal['secondary'] if is_light_base else 'rgba(124,196,250,0.16)'};
    border:{max(2, pal['border_w']-2)}px solid {pal['ink'] if is_light_base else pal['primary']};
    display:flex; align-items:center; justify-content:center;
    color:{pal['ink'] if is_light_base else pal['secondary']};
  }}
  .mini-badge .prop-svg {{ width:50px; height:50px; }}
  .tl-bar {{ flex:1; height:12px; background:rgba(128,128,128,0.22); overflow:hidden; }}
  .tl-bar-fill {{ width:68%; height:100%; background:var(--primary); }}

  /* Compare */
  .compare-row {{
    position:relative; width:100%; display:grid; grid-template-columns:1fr 1fr; gap:26px; align-items:stretch;
  }}
  .cmp-card {{
    position:relative; padding:42px 26px; min-height:360px;
    border:{pal['border_w']}px solid var(--ink); border-radius:{pal['card_radius']}px;
    background:var(--card-bg); box-shadow:{shadow_css};
    display:flex; flex-direction:column; align-items:center; justify-content:center; text-align:center; gap:22px;
  }}
  .cmp-b {{ background:{pal['secondary'] if is_light_base else 'rgba(242,196,141,0.14)'}; }}
  .cmp-kicker {{
    font-family:{pal['mono_font']}; font-size:25px; font-weight:800; letter-spacing:0.08em;
    color:{pal['ink'] if is_light_base else pal['secondary']};
  }}
  .cmp-pill {{
    padding:14px 20px; border:{max(2, pal['border_w']-2)}px solid var(--ink);
    font-family:{pal['mono_font']}; font-size:34px; font-weight:800; border-radius:8px;
  }}
  .cmp-pill-a {{ background:var(--extra); color:#fff; }}
  .cmp-pill-b {{ background:var(--ink); color:{pal['secondary'] if is_light_base else pal['bg']}; }}
  .vs-circle {{
    position:absolute; top:50%; left:50%; transform:translate(-50%,-50%);
    width:92px; height:92px; border-radius:50%;
    background:var(--stamp); color:{'#111' if not is_light_base else '#fff'};
    border:{max(3, pal['border_w']-1)}px solid var(--ink);
    font-family:{pal['mono_font']}; font-size:32px; font-weight:800;
    display:flex; align-items:center; justify-content:center; z-index:4;
  }}

  /* Fact Card */
  .fact-icon-bar {{ display:flex; align-items:center; width:100%; gap:20px; }}
  .fact-line {{ flex:1; height:{max(3, pal['border_w']-2)}px; background:var(--primary); }}
  .fact-step {{ font-family:{pal['mono_font']}; font-size:24px; font-weight:800; color:var(--primary); }}
  .bullet-stack {{ width:100%; display:flex; flex-direction:column; gap:20px; }}
  .bullet-card {{
    display:flex; gap:18px; align-items:center; width:100%; padding:26px 32px;
    background:var(--card-bg); border:{pal['border_w']}px solid var(--ink);
    border-radius:{pal['card_radius']}px; box-shadow:{shadow_css};
    font-size:33px; font-weight:700; color:var(--ink);
  }}
  .b-idx {{ font-family:{pal['mono_font']}; color:var(--stamp); font-weight:800; flex-shrink:0; }}

  /* Twist Reveal */
  .twist-burst {{
    width:320px; height:320px; margin:0 auto; border-radius:50%;
    background:var(--secondary); border:{pal['border_w']}px solid {'var(--ink-alt)' if is_light_base else 'var(--primary)'};
    display:flex; align-items:center; justify-content:center;
    box-shadow:{shadow_css};
  }}
  .burst-icon {{ color:{'#111' if pal['secondary'] in ('#F5B700','#F2C48D','#FDE047','#FACC15') else '#fff'}; }}
  .burst-icon .prop-svg {{ width:150px; height:150px; }}

  /* CTA */
  .cta-card {{ text-align:center; display:flex; flex-direction:column; align-items:center; gap:24px; padding:54px 42px; }}
  .cta-icon {{ color:var(--secondary); }}
  .cta-icon .prop-svg {{ width:124px; height:124px; }}
  .cta-sub {{ margin-top:0; max-width:780px; }}
  .cta-btn {{
    padding:22px 50px; border-radius:999px;
    background:var(--stamp); color:{'#111' if pal['stamp'] in ('#FDE047','#F5B700') else '#fff'};
    border:{max(2, pal['border_w']-1)}px solid var(--ink);
    font-family:{pal['mono_font']}; font-size:34px; font-weight:800; letter-spacing:0.06em;
    box-shadow:{shadow_css};
  }}

  /* Rubber Stamp */
  .stamp {{
    position:absolute; top:205px; right:58px; padding:12px 26px;
    border:7px solid var(--stamp); border-radius:10px;
    color:var(--stamp); font-family:{pal['mono_font']}; font-size:34px; font-weight:800;
    letter-spacing:0.1em; opacity:0; z-index:9;
    {'filter:url(#stamp-rough);' if style_slug in ('halftone-dossier','vintage-collage') else ''}
    box-shadow:inset 0 0 0 3px var(--stamp);
    background:{'rgba(244,236,218,0.22)' if is_light_base else 'rgba(0,0,0,0.25)'};
  }}

  /* Dark inverted reveal scene on light-ground styles */
  .dark-invert .hl-wrap, .dark-invert .sub-note {{ color: var(--ink-alt); }}
  .dark-invert .hl-shadow {{ color: var(--secondary); mix-blend-mode: normal; opacity: 0.92; }}
  .dark-invert .stamp {{ color: var(--secondary); border-color: var(--secondary); box-shadow: inset 0 0 0 3px var(--secondary); }}

  /* Caption Bar (mobile safe zone) */
  #cap-bar {{ position:absolute; bottom:295px; left:54px; right:54px; display:flex; justify-content:center; opacity:0; }}
  #cap-pill {{
    display:inline-flex; flex-wrap:wrap; align-items:center; justify-content:center;
    gap:8px 20px; padding:18px 36px; border-radius:{24 if style_slug != 'swiss-motion' else 0}px;
    background:var(--cap-bg); border:{max(2, pal['border_w']-2)}px solid var(--cap-bg);
    box-shadow:{cap_shadow}; max-width:940px;
  }}
  .cap-w {{
    display:inline-block; font-family:{pal['body_font']}; font-size:44px; font-weight:800;
    line-height:1.15; color:var(--cap-text); transform-origin:center center;
  }}
  .cap-w.accent {{ color:var(--cap-accent); }}
  .cap-w.active {{ color:var(--cap-accent); transform:scale(1.07); }}
  .cap-w.active-reg {{ color:var(--cap-active); transform:scale(1.06); }}

  .boil {{ filter: url(#line-boil); }}
</style>
</head>
<body>
<div id="stage">
  <svg width="0" height="0" style="position:absolute">
    <defs>
      <filter id="line-boil" x="-10%" y="-10%" width="120%" height="120%">
        <feTurbulence id="boil-turb" type="fractalNoise" baseFrequency="0.025" numOctaves="2" seed="1" result="noise"/>
        <feDisplacementMap in="SourceGraphic" in2="noise" scale="3.8" xChannelSelector="R" yChannelSelector="G"/>
      </filter>
      <filter id="stamp-rough" x="-15%" y="-15%" width="130%" height="130%">
        <feTurbulence type="fractalNoise" baseFrequency="0.08" numOctaves="3" seed="7" result="n"/>
        <feDisplacementMap in="SourceGraphic" in2="n" scale="4.5" xChannelSelector="R" yChannelSelector="G"/>
      </filter>
    </defs>
  </svg>

  <div id="camera">
    <canvas id="bg-canvas" width="1080" height="1920"></canvas>
    <div id="scene-layer">{scenes_markup}</div>
  </div>

  <div id="hud">
    <div class="hud-chip" id="hud-left">{pal['hud_prefix']} {esc(ep_tag)} · <span id="hud-ex">01</span></div>
    <div class="hud-chip" id="hud-right"><span class="rec-dot" id="rec-dot"></span><span>REC</span></div>
    <div id="hud-progress"><div id="hud-prog-fill"></div></div>
  </div>

  <div id="cap-layer"><div id="cap-bar"><div id="cap-pill"></div></div></div>
  <canvas id="wipe-canvas" width="1080" height="1920"></canvas>
  <div id="flash"></div>
  <canvas id="paper-canvas" width="1080" height="1920"></canvas>
  <canvas id="grain-canvas" width="1080" height="1920"></canvas>
</div>

<script>
const W = 1080, H = 1920;
const STYLE_SLUG = {json.dumps(style_slug)};
const PAL = {json.dumps(pal)};
const SCENES = {json.dumps(scenes_js)};
const CAPS = {json.dumps(caps_js)};
const DUR = {total_dur:.3f};
window.DUR = DUR;

const clamp = (x, a=0, b=1) => Math.max(a, Math.min(b, x));
const seg = (t, t0, d) => clamp((t - t0) / d, 0, 1);
const easeOut = x => 1 - Math.pow(1 - x, 3);
const easeIn = x => x * x * x;
const backOut = (x, s=1.7) => 1 + (s + 1) * Math.pow(x - 1, 3) + s * Math.pow(x - 1, 2);
function mulberry(seed) {{
  let a = seed >>> 0;
  return () => {{
    a |= 0; a = (a + 0x6D2B79F5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  }};
}}

// Build static paper texture once for paper-based styles
if (PAL.texture === 'paper_halftone' || PAL.texture === 'parchment_compass') {{
  const pc = document.getElementById('paper-canvas');
  const pctx = pc.getContext('2d');
  const m = document.createElement('canvas'); m.width = 54; m.height = 96;
  const mc = m.getContext('2d'); const rng = mulberry(1337);
  const img = mc.createImageData(54, 96);
  for (let i = 0; i < img.data.length; i += 4) {{
    const v = 234 + Math.floor(rng() * 20);
    img.data[i] = Math.min(255, v + 5); img.data[i+1] = v; img.data[i+2] = Math.max(0, v - 12); img.data[i+3] = 255;
  }}
  mc.putImageData(img, 0, 0);
  pctx.drawImage(m, 0, 0, W, H);
  pctx.fillStyle = 'rgba(20,33,61,0.08)'; pctx.fillRect(0, H/2 - 2, W, 3);
  pctx.strokeStyle = 'rgba(20,33,61,0.16)'; pctx.lineWidth = 42; pctx.strokeRect(0, 0, W, H);
}}

function drawHalftone(ctx, color, step, deg, alpha, densityFn) {{
  ctx.save(); ctx.globalAlpha = alpha; ctx.fillStyle = color;
  const rad = deg * Math.PI / 180, ca = Math.cos(rad), sa = Math.sin(rad);
  const diag = Math.hypot(W, H) * 0.72;
  ctx.beginPath();
  for (let u = -diag; u <= diag; u += step) {{
    for (let v = -diag; v <= diag; v += step) {{
      const x = W/2 + u*ca - v*sa, y = H/2 + u*sa + v*ca;
      if (x < -step || x > W+step || y < -step || y > H+step) continue;
      const d = clamp(densityFn(x, y), 0, 1);
      if (d < 0.08) continue;
      const r = d * step * 0.56;
      ctx.moveTo(x+r, y); ctx.arc(x, y, r, 0, Math.PI*2);
    }}
  }}
  ctx.fill(); ctx.restore();
}}

function drawBackground(ctx, t, si, isDark) {{
  ctx.clearRect(0, 0, W, H);
  ctx.fillStyle = isDark ? PAL.bg_alt : PAL.bg;
  ctx.fillRect(0, 0, W, H);

  if (PAL.texture === 'paper_halftone') {{
    if (isDark) {{
      drawHalftone(ctx, PAL.primary, 26, 16, 0.35, (x,y) => 1 - Math.hypot(x-540,y-920)/900);
      drawHalftone(ctx, PAL.secondary, 30, -22, 0.25, (x,y) => 1 - Math.hypot(x-540,y-920)/600);
    }} else {{
      ctx.globalCompositeOperation = 'multiply';
      drawHalftone(ctx, si % 2 === 0 ? PAL.primary : PAL.extra, 26, 18, 0.20, (x,y) => 1 - Math.min(Math.min(x,W-x)/360, Math.min(y,H-y)/460));
      drawHalftone(ctx, PAL.secondary, 30, -14, 0.18, (x,y) => 1 - Math.hypot(x-(si%2?260:820), y-760+Math.sin(t)*30)/540);
      ctx.globalCompositeOperation = 'source-over';
    }}
  }} else if (PAL.texture === 'radar_sweep') {{
    // Subtle concentric range rings + survey grid + sweeping radar beam
    ctx.strokeStyle = 'rgba(124,196,250,0.14)'; ctx.lineWidth = 2;
    for (let x = 0; x <= W; x += 90) {{ ctx.beginPath(); ctx.moveTo(x,0); ctx.lineTo(x,H); ctx.stroke(); }}
    for (let y = 0; y <= H; y += 90) {{ ctx.beginPath(); ctx.moveTo(0,y); ctx.lineTo(W,y); ctx.stroke(); }}
    for (let r = 180; r <= 960; r += 180) {{
      ctx.beginPath(); ctx.arc(540, 860, r, 0, Math.PI*2); ctx.strokeStyle = 'rgba(124,196,250,0.22)'; ctx.stroke();
    }}
    const ang = (t * 0.9) % (Math.PI * 2);
    ctx.save(); ctx.translate(540, 860); ctx.rotate(ang);
    ctx.fillStyle = 'rgba(124,196,250,0.10)';
    ctx.beginPath(); ctx.moveTo(0,0); ctx.arc(0,0,1080,-0.45,0); ctx.closePath(); ctx.fill();
    ctx.strokeStyle = 'rgba(238,242,246,0.65)'; ctx.lineWidth = 3;
    ctx.beginPath(); ctx.moveTo(0,0); ctx.lineTo(1080,0); ctx.stroke();
    ctx.restore();
    // Moving horizontal scan bar
    const scanY = (t * 210) % H;
    ctx.fillStyle = 'rgba(242,196,141,0.12)'; ctx.fillRect(0, scanY-40, W, 40);
    ctx.fillStyle = 'rgba(242,196,141,0.65)'; ctx.fillRect(0, scanY, W, 3);
  }} else if (PAL.texture === 'swiss_grid') {{
    ctx.strokeStyle = isDark ? 'rgba(255,255,255,0.12)' : 'rgba(10,10,10,0.10)'; ctx.lineWidth = 2;
    for (let i = 1; i < 6; i++) {{ const x = (W/6)*i; ctx.beginPath(); ctx.moveTo(x,0); ctx.lineTo(x,H); ctx.stroke(); }}
    for (let y = 180; y < H; y += 180) {{ ctx.beginPath(); ctx.moveTo(0,y); ctx.lineTo(W,y); ctx.stroke(); }}
    // Bold geometric accent bar on left edge
    ctx.fillStyle = PAL.primary;
    ctx.fillRect(0, 180 + (si % 3) * 140, 26, 460);
    ctx.fillStyle = isDark ? PAL.ink_alt : PAL.ink;
    ctx.fillRect(W - 96, H - 180, 96, 26);
  }} else if (PAL.texture === 'parchment_compass') {{
    ctx.strokeStyle = isDark ? 'rgba(234,179,8,0.22)' : 'rgba(139,38,53,0.18)'; ctx.lineWidth = 3;
    ctx.setLineDash([14, 10]);
    for (let r = 240; r <= 780; r += 180) {{ ctx.beginPath(); ctx.arc(540, 880, r, 0, Math.PI*2); ctx.stroke(); }}
    ctx.setLineDash([]);
    ctx.save(); ctx.translate(540,880); ctx.rotate(t * 0.08);
    ctx.strokeStyle = isDark ? 'rgba(242,232,213,0.16)' : 'rgba(35,26,18,0.12)';
    for (let i = 0; i < 12; i++) {{
      ctx.rotate(Math.PI/6); ctx.beginPath(); ctx.moveTo(180,0); ctx.lineTo(840,0); ctx.stroke();
    }}
    ctx.restore();
  }} else if (PAL.texture === 'blueprint_grid') {{
    ctx.strokeStyle = 'rgba(240,249,255,0.11)'; ctx.lineWidth = 1.5;
    for (let x = 0; x <= W; x += 40) {{ ctx.beginPath(); ctx.moveTo(x,0); ctx.lineTo(x,H); ctx.stroke(); }}
    for (let y = 0; y <= H; y += 40) {{ ctx.beginPath(); ctx.moveTo(0,y); ctx.lineTo(W,y); ctx.stroke(); }}
    ctx.strokeStyle = 'rgba(103,232,249,0.28)'; ctx.lineWidth = 2.5;
    for (let x = 0; x <= W; x += 200) {{ ctx.beginPath(); ctx.moveTo(x,0); ctx.lineTo(x,H); ctx.stroke(); }}
    for (let y = 0; y <= H; y += 200) {{ ctx.beginPath(); ctx.moveTo(0,y); ctx.lineTo(W,y); ctx.stroke(); }}
    ctx.strokeStyle = 'rgba(240,249,255,0.55)'; ctx.lineWidth = 4;
    ctx.strokeRect(32, 32, W-64, H-64);
  }} else if (PAL.texture === 'whiteboard_dots') {{
    ctx.fillStyle = 'rgba(30,41,59,0.15)';
    for (let x = 48; x < W; x += 56) {{
      for (let y = 48; y < H; y += 56) {{
        ctx.fillRect(x, y, 4, 4);
      }}
    }}
    // Soft highlighter swipe behind upper section
    ctx.fillStyle = 'rgba(250,204,21,0.34)';
    ctx.fillRect(46, 200 + (si%2)*40, 420, 46);
  }}
}}

function drawWipe(t) {{
  const wc = document.getElementById('wipe-canvas');
  const ctx = wc.getContext('2d');
  ctx.clearRect(0, 0, W, H);
  const colsArr = [PAL.primary, PAL.secondary, PAL.stamp, PAL.extra];
  for (let i = 1; i < SCENES.length; i++) {{
    const cut = SCENES[i].start;
    const dt = t - cut;
    if (dt < -0.22 || dt > 0.22) continue;
    const phase = (dt + 0.22) / 0.44;
    const col = colsArr[(i - 1) % colsArr.length];
    ctx.fillStyle = col;
    if (PAL.transition === 'dot_wipe') {{
      const cell = 110, maxR = cell * 0.78;
      const cols = Math.ceil(W/cell)+1, rows = Math.ceil(H/cell)+1;
      ctx.beginPath();
      for (let r = 0; r < rows; r++) for (let c = 0; c < cols; c++) {{
        const df = (c+r)/(cols+rows);
        let p = phase < 0.5 ? clamp((phase*2 - df*0.45)/0.55) : clamp(1 - ((phase-0.5)*2 - df*0.45)/0.55);
        if (p <= 0.01) continue;
        const rad = easeOut(p)*maxR, x = c*cell+cell*0.5, y = r*cell+cell*0.5;
        ctx.moveTo(x+rad, y); ctx.arc(x, y, rad, 0, Math.PI*2);
      }}
      ctx.fill();
    }} else if (PAL.transition === 'scan_wipe') {{
      const x = phase < 0.5 ? 0 : (phase - 0.5) * 2 * W;
      const w = phase < 0.5 ? phase * 2 * W : W - x;
      ctx.globalAlpha = 0.85; ctx.fillRect(x, 0, w, H);
      ctx.globalAlpha = 1; ctx.fillStyle = '#fff'; ctx.fillRect(phase < 0.5 ? w-6 : x, 0, 6, H);
    }} else {{
      const h = phase < 0.5 ? easeOut(phase*2)*H : easeOut(1-(phase-0.5)*2)*H;
      const y = phase < 0.5 ? 0 : H - h;
      ctx.fillRect(0, y, W, h);
    }}
  }}
}}

function drawGrain(t) {{
  if (PAL.texture !== 'paper_halftone' && PAL.texture !== 'parchment_compass') return;
  const gc = document.getElementById('grain-canvas');
  const ctx = gc.getContext('2d');
  ctx.clearRect(0, 0, W, H);
  // Subtle archival speckle updated at 1 Hz (keeps warm print feel without bloating H.264 bitrate)
  const rng = mulberry(9001 + Math.floor(t * 1) * 73);
  ctx.fillStyle = 'rgba(244,236,218,0.28)';
  for (let i = 0; i < 42; i++) ctx.fillRect(rng()*W, rng()*H, 2, 2);
  ctx.fillStyle = 'rgba(20,33,61,0.12)';
  for (let i = 0; i < 24; i++) ctx.fillRect(rng()*W, rng()*H, 2, 2);
}}

function renderCaption(t) {{
  const bar = document.getElementById('cap-bar');
  const pill = document.getElementById('cap-pill');
  const active = CAPS.find(c => t >= c.start && t <= c.end);
  if (!active) {{ bar.style.opacity = '0'; return; }}
  const p = backOut(seg(t, active.start, 0.16), 1.4);
  bar.style.opacity = '1';
  bar.style.transform = `translateY(${{((1-p)*22).toFixed(1)}}px) scale(${{(0.93+0.07*p).toFixed(3)}})`;
  pill.innerHTML = active.words.map(w => {{
    const now = t >= w.start && t <= w.end;
    const cls = now ? (w.accent ? 'cap-w active' : 'cap-w active-reg') : (w.accent ? 'cap-w accent' : 'cap-w');
    return `<span class="${{cls}}">${{w.word}}</span>`;
  }}).join('');
}}

window.render = function(t) {{
  if (PAL.boil) document.getElementById('boil-turb').setAttribute('seed', String(1 + (Math.floor(t * 10) % 24)));

  let si = SCENES.findIndex(s => t >= s.start && t < s.end);
  if (si < 0) si = SCENES.length - 1;
  const sc = SCENES[si];
  const st = t - sc.start;
  const isDark = sc.tpl === 'reveal_twist' && (STYLE_SLUG === 'halftone-dossier' || STYLE_SLUG === 'vintage-collage' || STYLE_SLUG === 'swiss-motion');

  document.getElementById('hud-ex').textContent = String(si + 1).padStart(2, '0');
  document.getElementById('hud-prog-fill').style.transform = `scaleX(${{clamp(t / DUR).toFixed(4)}})`;
  document.getElementById('rec-dot').style.opacity = Math.floor(t * 2) % 2 === 0 ? '1' : '0.2';

  ['hud-left','hud-right'].forEach(id => {{
    const el = document.getElementById(id);
    if (isDark) {{
      el.style.background = PAL.bg_alt; el.style.color = PAL.ink_alt; el.style.borderColor = PAL.ink_alt;
    }} else {{
      el.style.background = ''; el.style.color = ''; el.style.borderColor = '';
    }}
  }});

  drawBackground(document.getElementById('bg-canvas').getContext('2d'), t, si, isDark);

  SCENES.forEach((s, idx) => {{
    document.getElementById('sc-' + s.id).style.opacity = idx === si ? '1' : '0';
  }});

  // Keep hook frame 0 crisp & immediately visible for Shorts thumbnails!
  const isHook = si === 0;
  const prop = document.getElementById('prop-' + sc.id);
  if (prop) {{
    const p = isHook ? backOut(seg(st, 0, 0.30), 1.3) : backOut(seg(st, 0.08, 0.42), 1.6);
    prop.style.transform = isHook
      ? `scale(${{(0.97 + 0.03*p).toFixed(3)}})`
      : `translateY(${{((1-p)*50).toFixed(1)}}px) scale(${{(0.84 + 0.16*p).toFixed(3)}})`;
  }}

  // Animated stat counter
  if (sc.tpl === 'big_stat' && sc.stat_value !== null && sc.stat_value !== undefined) {{
    const stEl = document.getElementById('stat-' + sc.id);
    if (stEl) {{
      const raw = String(sc.stat_value), clean = raw.replace(/[^0-9.\\-]/g, ''), num = parseFloat(clean);
      if (!isNaN(num)) {{
        const cur = Math.abs(num) * easeOut(seg(st, 0.06, 0.9));
        const pre = raw.startsWith('-') ? '-' : (raw.startsWith('+') ? '+' : '');
        stEl.textContent = pre + (clean.includes('.') ? cur.toFixed(1) : Math.round(cur).toLocaleString('en-US'));
      }}
    }}
  }}

  // Calm closing visual settle (no frantic bouncing)
  const ctaBtn = document.getElementById('cta-btn-' + sc.id);
  if (ctaBtn) {{
    ctaBtn.style.transform = `scale(${{(1 + 0.02 * easeOut(seg(st, 0.1, 0.5))).toFixed(3)}})`;
  }}

  // Rubber stamp slam + FX scarcity (camera shake & flash strictly on hook + first reveal_twist, <=2 per film)
  let shake = 0, flash = 0;
  const firstTwistIdx = SCENES.findIndex(s => s.tpl === 'reveal_twist');
  const isPeakBeat = (si === 0) || (si === firstTwistIdx);
  const stEl = document.getElementById('st-' + sc.id);
  if (stEl && PAL.stamps) {{
    const hitT = sc.start + Math.min(1.6, Math.max(0.7, (sc.end - sc.start) * 0.38));
    if (t < hitT) {{
      stEl.style.opacity = '0';
    }} else {{
      const dt = t - hitT;
      let scVal = 1;
      if (dt < 0.09) scVal = 2.5 - 1.5 * easeIn(dt / 0.09);
      else if (dt < 0.34) scVal = 1 + 0.11 * Math.exp(-9 * (dt - 0.09)) * Math.sin(34 * (dt - 0.09));
      stEl.style.opacity = '0.94';
      stEl.style.transform = `scale(${{scVal.toFixed(3)}}) rotate(${{si % 2 === 0 ? -8 : 8}}deg)`;
      const idt = dt - 0.08;
      if (isPeakBeat) {{
        if (idt >= 0 && idt < 0.24) shake = 12 * Math.pow(1 - idt / 0.24, 2);
        if (idt >= 0 && idt < 0.12) flash = 0.28 * (1 - idt / 0.12);
      }}
    }}
  }}

  // Smooth push with ~1.0s settle hold before each cut (anything2explainer settle rule)
  const scLen = Math.max(0.5, sc.end - sc.start);
  const activeSpan = Math.max(0.5, scLen - 1.0);
  const camPush = 1 + 0.032 * easeOut(clamp(st / activeSpan));
  const srng = mulberry(Math.floor(t * 60) + 19);
  const sx = shake > 0 ? (srng()*2-1)*shake : 0;
  const sy = shake > 0 ? (srng()*2-1)*shake : 0;
  document.getElementById('camera').style.transform = `translate(${{sx.toFixed(1)}}px, ${{sy.toFixed(1)}}px) scale(${{camPush.toFixed(4)}})`;
  document.getElementById('flash').style.opacity = flash.toFixed(3);

  // Beat-synced script-driven visual components (code_block, pipeline_flow, decision_matrix, etc.)
  if (typeof window.vcAnimate === 'function') window.vcAnimate(sc.id, st, scLen);

  renderCaption(t);
  drawWipe(t);
  drawGrain(t);
}};

{vc_animate_js()}

window.READY = false;
document.fonts.ready.then(() => {{
  window.render(0);
  window.READY = true;
}});
</script>
</body>
</html>
"""

    index_path = project_dir / "index.html"
    index_path.write_text(index_html, encoding="utf-8")
    print(f"Styled composition [{style_slug}] written: {index_path} ({total_dur:.2f}s)")
    return index_path
