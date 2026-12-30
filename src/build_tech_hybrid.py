"""Dynamic Tech Hybrid Reel (tech-hybrid-reel) renderer for daily-hinglish-shorts.

Alternates between:
  - World B: Warm sunset Three.js MeshToonMaterial + inverted-hull ink-outline 3D mascot cutaways
             (renders offline using assets/vendor/three.module.js + three.core.js via SwiftShader WebGL)
  - World A: #0C0B19 midnight drafting-grid cards with one glowing accent color per concept,
             template-matched interactive diagrams, and a color-coded Recap cheat-sheet table
  - Shared chrome: brand-free mono header, segmented progress rail, outlined section pill,
                   and bare progressive white->grey 4-word Hinglish subtitles (zero pill box)

Works dynamically for ANY 6-8 scene timeline.json produced by generate_audio.py.
"""

from __future__ import annotations

import html as html_mod
import json
import re
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ASSETS_DIR = ROOT / "assets"

TECH_HYBRID_STYLE = "tech-hybrid-reel"

# One glowing signature accent color per concept (never reused back-to-back)
ACCENT_CYCLE = [
    "#818CF8",  # Periwinkle Blue (gateway / routing / SQL)
    "#FACC15",  # Warm Amber Gold (cache / RAM / speed)
    "#FB7185",  # Coral Rose (search / risk / twist)
    "#4ADE80",  # Mint Green (ledger / verified / storage)
    "#C084FC",  # Orchid Violet (scale / sharding / nodes)
    "#2DD4BF",  # Teal Aqua (graphs / recap / network)
]

TECH_POSITIVE_KW = {
    "dna", "data", "storage", "computer", "cpu", "gpu", "ram", "disk", "cache",
    "redis", "database", "sql", "upi", "bank", "payment", "internet", "wifi",
    "satellite", "gps", "algorithm", "encryption", "password", "hacker", "ai",
    "neural", "chip", "battery", "quantum", "server", "cloud", "app", "phone",
    "smartphone", "network", "code", "coding", "binary", "bit", "byte", "terabyte",
    "petabyte", "robot", "laser", "rocket", "orbit", "signal", "sensor", "brain",
    "memory", "delay", "millisecond", "heartbeat", "system", "engine", "camera",
}


def is_tech_hybrid_suitable(script: dict) -> tuple[bool, str]:
    """Return (suitable, reason) for tech/system-design/process explainers."""
    blob_parts = [script.get("title", ""), script.get("slug", "").replace("-", " "), script.get("description", "")]
    for sc in script.get("scenes", []):
        blob_parts.extend([sc.get("eyebrow", ""), sc.get("headline", ""), sc.get("subtext", ""), sc.get("narration", "")])
    text = " ".join(str(p) for p in blob_parts).lower()
    cat = str(script.get("category", "")).lower().strip()
    hits = sorted(kw for kw in TECH_POSITIVE_KW if re.search(rf"\b{re.escape(kw)}\b", text))
    if len(hits) >= 2:
        return True, f"tech/system explainer (matched: {', '.join(hits[:4])})"
    if cat in ("science", "space") and len(hits) >= 1:
        return True, f"{cat} explainer (matched: {hits[0]})"
    return False, f"general topic ({cat})"


def _short_title(text: str, max_words: int = 3) -> str:
    clean = re.sub(r"#\S+", "", str(text or "")).strip()
    clean = re.sub(r"\s+", " ", clean)
    words = clean.split()
    if len(words) <= max_words:
        return clean
    return " ".join(words[:max_words])


def _clean_label(text: str, max_chars: int = 22) -> str:
    s = re.sub(r"\s+", " ", str(text or "")).strip()
    if len(s) <= max_chars:
        return s
    return s[: max_chars - 1].rstrip() + "…"


def _build_chunks(timeline: dict, words_per_chunk: int = 4) -> list[dict]:
    chunks: list[dict] = []
    for sc in timeline.get("scenes", []):
        words = sc.get("words") or []
        if not words:
            nar = str(sc.get("narration", "")).strip()
            if not nar:
                continue
            toks = nar.split()
            st = float(sc.get("start", sc.get("scene_start", 0.0)))
            en = float(sc.get("end", sc.get("scene_end", st + 2.0)))
            groups = [toks[i:i + words_per_chunk] for i in range(0, len(toks), words_per_chunk)]
            per = max(0.3, (en - st) / max(1, len(groups)))
            for gi, grp in enumerate(groups):
                ws = st + gi * per
                w_per = per / max(1, len(grp))
                chunks.append({
                    "start": round(ws, 3),
                    "end": round(ws + per - 0.03, 3),
                    "words": [{"word": t, "start": round(ws + wi * w_per, 3), "end": round(ws + (wi + 1) * w_per, 3)} for wi, t in enumerate(grp)],
                })
            continue
        for i in range(0, len(words), words_per_chunk):
            grp = words[i:i + words_per_chunk]
            chunks.append({
                "start": float(grp[0]["start"]),
                "end": float(grp[-1]["end"]) + (0.28 if i + words_per_chunk >= len(words) else 0.08),
                "words": [
                    {"word": str(w["word"]).strip(), "start": float(w["start"]), "end": float(w["end"])}
                    for w in grp
                ],
            })
    for i in range(len(chunks) - 1):
        if chunks[i]["end"] > chunks[i + 1]["start"] - 0.02:
            chunks[i]["end"] = max(chunks[i]["start"] + 0.08, chunks[i + 1]["start"] - 0.02)
    return chunks


def _build_diagram_html(sc: dict, idx: int, accent: str, recap_rows: list[dict]) -> str:
    esc = html_mod.escape
    sid = sc.get("id", idx + 1)
    tpl = sc.get("template", "fact_card")
    title = esc(_short_title(sc.get("headline", ""), 4))
    sub = esc(str(sc.get("eyebrow", "KEY MECHANISM")).upper()[:34])
    subtext = esc(_clean_label(sc.get("subtext", ""), 58))

    title_block = (
        f'<div class="card-title" style="color:{accent};text-shadow:0 0 38px {accent}55;">{title}</div>'
        f'<div class="card-sub">{sub}</div>'
    )

    if tpl == "big_stat":
        raw_val = str(sc.get("stat_value") or "100")
        sfx = esc(str(sc.get("stat_suffix") or "").strip())
        lbl = esc(_clean_label(sc.get("stat_label") or sc.get("eyebrow") or "MEASURED", 18).upper())
        return f"""
        <div class="card-screen" id="diag-{sid}">
          {title_block}
          <div style="position:absolute;left:92px;top:698px;font-family:JBMono,monospace;font-size:30px;color:{accent};">{lbl}</div>
          <div style="position:absolute;right:92px;top:694px;font-family:SpaceGrotesk,sans-serif;font-weight:700;font-size:36px;color:{accent};" id="stat-lbl-{sid}">{esc(raw_val)} {sfx}</div>
          <div style="position:absolute;left:92px;top:766px;width:896px;height:42px;border-radius:999px;background:rgba(255,255,255,0.08);border:2px solid {accent}55;">
            <div class="anim-bar-a" data-sid="{sid}" style="width:0%;height:100%;border-radius:999px;background:linear-gradient(90deg,{accent}44,{accent});"></div>
            <div class="anim-orb-a" data-sid="{sid}" style="position:absolute;top:-15px;left:0px;width:68px;height:68px;border-radius:50%;background:{accent};box-shadow:0 0 36px {accent}EE;"></div>
          </div>
          <div style="position:absolute;left:92px;top:906px;font-family:JBMono,monospace;font-size:28px;color:#94A3B8;">BASELINE</div>
          <div style="position:absolute;left:92px;top:970px;width:896px;height:38px;border-radius:999px;background:rgba(255,255,255,0.06);border:2px solid rgba(148,163,184,0.28);">
            <div class="anim-bar-b" data-sid="{sid}" style="width:0%;height:100%;border-radius:999px;background:rgba(148,163,184,0.45);"></div>
            <div class="anim-orb-b" data-sid="{sid}" style="position:absolute;top:-13px;left:0px;width:62px;height:62px;border-radius:50%;background:#94A3B8;box-shadow:0 0 20px rgba(148,163,184,0.5);"></div>
          </div>
          <div class="dbox" style="left:110px;top:1102px;width:860px;height:106px;border-color:{accent};display:flex;align-items:center;justify-content:center;padding:0 36px;text-align:center;">
            <span style="font-weight:800;font-size:28px;color:#FFFFFF;">{subtext or f'{esc(raw_val)} {sfx}'}</span>
          </div>
        </div>"""

    if tpl == "split_compare":
        lt = esc(_clean_label(sc.get("left_title") or "OPTION A", 18).upper())
        lv = esc(_clean_label(sc.get("left_value") or "—", 16))
        rt = esc(_clean_label(sc.get("right_title") or "OPTION B", 18).upper())
        rv = esc(_clean_label(sc.get("right_value") or "—", 16))
        return f"""
        <div class="card-screen" id="diag-{sid}">
          {title_block}
          <div class="dbox" style="left:88px;top:692px;width:396px;height:292px;border-color:#FB7185;border-width:4px;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:18px;padding:0 24px;text-align:center;">
            <div style="font-family:JBMono,monospace;font-size:22px;color:#94A3B8;letter-spacing:0.12em;">{lt}</div>
            <div style="font-family:SpaceGrotesk,sans-serif;font-weight:700;font-size:56px;color:#FB7185;line-height:1.08;">{lv}</div>
          </div>
          <div style="position:absolute;left:498px;top:810px;width:84px;text-align:center;font-size:54px;color:{accent};font-weight:800;">⇄</div>
          <div class="dbox" style="left:596px;top:692px;width:396px;height:292px;border-color:{accent};border-width:4px;box-shadow:0 0 42px {accent}44;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:18px;padding:0 24px;text-align:center;">
            <div style="font-family:JBMono,monospace;font-size:22px;color:#94A3B8;letter-spacing:0.12em;">{rt}</div>
            <div style="font-family:SpaceGrotesk,sans-serif;font-weight:700;font-size:56px;color:{accent};line-height:1.08;">{rv}</div>
          </div>
          <div class="dbox anim-pop" data-sid="{sid}" style="left:140px;top:1066px;width:800px;height:106px;border-color:{accent};border-width:3px;background:rgba(19,19,38,0.96);display:flex;align-items:center;justify-content:center;padding:0 30px;text-align:center;">
            <span style="font-family:JBMono,monospace;font-size:24px;color:#FFFFFF;letter-spacing:0.06em;">{subtext or 'SIDE-BY-SIDE CHECK'}</span>
          </div>
        </div>"""

    if tpl == "timeline_year":
        yr = esc(str(sc.get("year") or "NOW"))
        ev = esc(_clean_label(sc.get("event_label") or sc.get("eyebrow") or "MILESTONE", 26).upper())
        return f"""
        <div class="card-screen" id="diag-{sid}">
          {title_block}
          <div class="dbox" style="left:220px;top:648px;width:640px;height:142px;border-color:{accent};border-width:4px;box-shadow:0 0 40px {accent}44;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:6px;">
            <div style="font-family:SpaceGrotesk,sans-serif;font-weight:700;font-size:74px;color:{accent};line-height:1;">{yr}</div>
            <div style="font-family:JBMono,monospace;font-size:21px;color:#CBD5E1;letter-spacing:0.14em;">{ev}</div>
          </div>
          <div style="position:absolute;left:90px;right:90px;top:856px;display:flex;gap:22px;">
            {''.join(
                f'<div class="dbox shard-box" data-sid="{sid}" data-bi="{bi}" style="flex:1;position:relative;height:260px;border-color:{accent};border-width:3px;display:flex;flex-direction:column;align-items:center;padding:24px 12px;gap:18px;">'
                f'<div style="font-family:JBMono,monospace;font-size:24px;color:{accent};">N{bi + 1}</div>'
                f'<div class="shard-bar" style="width:76%;height:28px;border-radius:8px;background:{accent}33;"></div>'
                f'<div class="shard-bar" style="width:76%;height:28px;border-radius:8px;background:{accent}55;"></div>'
                f'<div class="shard-bar" style="width:76%;height:28px;border-radius:8px;background:{accent}88;"></div>'
                f'</div>'
                for bi in range(4)
            )}
          </div>
          <div style="position:absolute;left:70px;right:70px;top:1166px;text-align:center;font-family:JBMono,monospace;font-size:23px;color:#CBD5E1;">{subtext}</div>
        </div>"""

    if tpl == "reveal_twist":
        n1 = esc(_clean_label(sc.get("eyebrow") or "SIGNAL", 12))
        n5 = esc(_short_title(sc.get("headline") or "TRUTH", 2))
        return f"""
        <div class="card-screen" id="diag-{sid}">
          {title_block}
          <svg width="1080" height="1920" style="position:absolute;inset:0;">
            <line x1="250" y1="765" x2="540" y2="695" stroke="{accent}" stroke-width="5" opacity="0.82"/>
            <line x1="540" y1="695" x2="830" y2="795" stroke="{accent}" stroke-width="5" opacity="0.82"/>
            <line x1="250" y1="765" x2="400" y2="1000" stroke="{accent}" stroke-width="5" opacity="0.72"/>
            <line x1="540" y1="695" x2="400" y2="1000" stroke="{accent}" stroke-width="4" opacity="0.62"/>
            <line x1="400" y1="1000" x2="770" y2="1040" stroke="#4ADE80" stroke-width="5" opacity="0.85"/>
            <line x1="830" y1="795" x2="770" y2="1040" stroke="#4ADE80" stroke-width="5" opacity="0.85"/>
            <circle class="graph-scan" data-sid="{sid}" cx="250" cy="765" r="14" fill="#FFFFFF" style="filter:drop-shadow(0 0 12px {accent})"/>
          </svg>
          <div class="dbox" style="left:162px;top:678px;width:176px;height:176px;border-radius:50%;border-color:{accent};border-width:5px;background:#1A1328;display:flex;align-items:center;justify-content:center;font-weight:800;font-size:24px;color:#fff;text-align:center;padding:10px;">{n1}</div>
          <div class="dbox" style="left:450px;top:606px;width:180px;height:180px;border-radius:50%;border-color:{accent};border-width:5px;background:#1A1328;display:flex;align-items:center;justify-content:center;font-weight:800;font-size:26px;color:#fff;">Pattern</div>
          <div class="dbox" style="left:740px;top:704px;width:182px;height:182px;border-radius:50%;border-color:{accent};border-width:5px;background:#1A1328;display:flex;align-items:center;justify-content:center;font-weight:800;font-size:26px;color:#fff;">Signal</div>
          <div class="dbox" style="left:308px;top:910px;width:182px;height:182px;border-radius:50%;border-color:{accent};border-width:5px;background:#1A1328;display:flex;align-items:center;justify-content:center;font-weight:800;font-size:26px;color:#fff;">Check</div>
          <div class="dbox" style="left:678px;top:950px;width:184px;height:184px;border-radius:50%;border-color:#4ADE80;border-width:5px;background:#10291D;box-shadow:0 0 38px rgba(74,222,128,0.45);display:flex;flex-direction:column;align-items:center;justify-content:center;text-align:center;padding:12px;">
            <div style="font-weight:800;font-size:24px;color:#fff;line-height:1.15;">{n5}</div>
            <div style="font-family:JBMono,monospace;font-size:17px;color:#4ADE80;margin-top:6px;">KEY TWIST</div>
          </div>
          <div style="position:absolute;left:70px;right:70px;top:1182px;text-align:center;font-family:JBMono,monospace;font-size:22px;color:{accent};">{subtext}</div>
        </div>"""

    if tpl == "cta_outro":
        rows_html = []
        for ri, r in enumerate(recap_rows):
            rc = r["color"]
            rows_html.append(
                f'<div class="recap-row" data-ri="{ri}" style="display:flex;align-items:center;gap:18px;opacity:0;">'
                f'<div style="flex:1.15;height:108px;border-radius:18px;background:rgba(19,19,38,0.94);border:3px solid rgba(148,163,184,0.3);display:flex;align-items:center;padding:0 26px;gap:18px;">'
                f'<span style="font-family:JBMono,monospace;font-size:30px;color:{rc};">{ri + 1}</span>'
                f'<span style="font-weight:800;font-size:30px;color:#FFFFFF;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">{esc(r["left"])}</span>'
                f'</div>'
                f'<span style="font-size:36px;color:{rc};font-weight:800;">→</span>'
                f'<div style="flex:1;height:108px;border-radius:18px;background:{rc};display:flex;align-items:center;justify-content:center;padding:0 16px;box-shadow:0 0 28px {rc}55;">'
                f'<span style="font-weight:800;font-size:29px;color:#0C0B19;text-align:center;line-height:1.15;">{esc(r["right"])}</span>'
                f'</div></div>'
            )
        return f"""
        <div class="card-screen" id="diag-{sid}">
          <div class="card-title" style="color:#FACC15;font-size:80px;">Quick Recap</div>
          <div class="card-sub">KEY POINTS  ·  AT A GLANCE</div>
          <div style="position:absolute;left:78px;right:78px;top:616px;display:flex;flex-direction:column;gap:24px;">
            {''.join(rows_html)}
          </div>
        </div>"""

    # Default fact_card: Curved Bezier Request Flow + bullets
    bullets = sc.get("bullets") or []
    b1 = esc(_clean_label(bullets[0], 28)) if len(bullets) > 0 else "Input"
    b2 = esc(_clean_label(bullets[1], 28)) if len(bullets) > 1 else "Result"
    hub = esc(_short_title(sc.get("eyebrow") or "CORE", 2).upper())
    return f"""
    <div class="card-screen" id="diag-{sid}">
      {title_block}
      <svg width="1080" height="1920" style="position:absolute;inset:0;">
        <path d="M 208 760 Q 540 595 872 760" fill="none" stroke="{accent}" stroke-width="5" stroke-dasharray="14 10" opacity="0.72"/>
        <path d="M 872 945 Q 540 1085 208 945" fill="none" stroke="#4ADE80" stroke-width="4" stroke-dasharray="10 10" opacity="0.62"/>
        <circle class="flow-p1" data-sid="{sid}" cx="208" cy="760" r="12" fill="#FFFFFF" style="filter:drop-shadow(0 0 10px {accent})"/>
        <circle class="flow-p2" data-sid="{sid}" cx="872" cy="945" r="10" fill="#4ADE80" style="filter:drop-shadow(0 0 10px #4ADE80)"/>
      </svg>
      <div class="dbox" style="left:82px;top:760px;width:252px;height:185px;display:flex;flex-direction:column;align-items:center;justify-content:center;padding:0 16px;text-align:center;">
        <div style="font-family:JBMono,monospace;font-size:18px;color:#94A3B8;margin-bottom:8px;">STEP A</div>
        <div style="font-weight:800;font-size:26px;color:#fff;line-height:1.18;">{b1}</div>
      </div>
      <div class="dbox" style="left:392px;top:726px;width:296px;height:240px;border-color:{accent};border-width:4px;box-shadow:0 0 46px {accent}55;display:flex;flex-direction:column;align-items:center;justify-content:center;padding:0 18px;text-align:center;">
        <div style="font-family:JBMono,monospace;font-size:19px;color:{accent};letter-spacing:0.12em;margin-bottom:10px;">CORE</div>
        <div style="font-weight:800;font-size:32px;color:#fff;line-height:1.15;">{hub}</div>
      </div>
      <div class="dbox" style="left:746px;top:760px;width:252px;height:185px;display:flex;flex-direction:column;align-items:center;justify-content:center;padding:0 16px;text-align:center;">
        <div style="font-family:JBMono,monospace;font-size:18px;color:#94A3B8;margin-bottom:8px;">STEP B</div>
        <div style="font-weight:800;font-size:26px;color:#fff;line-height:1.18;">{b2}</div>
      </div>
      <div class="dbox" style="left:120px;top:1098px;width:840px;height:96px;border-color:{accent};display:flex;align-items:center;justify-content:center;padding:0 30px;text-align:center;">
        <span style="font-family:JBMono,monospace;font-size:23px;color:#fff;">{subtext or hub}</span>
      </div>
    </div>"""


def build_tech_hybrid_project(timeline: dict, project_dir: Path, cfg: dict | None = None) -> Path:
    """Build self-contained 1080x1920 30fps tech-hybrid-reel composition into project_dir."""
    project_dir.mkdir(parents=True, exist_ok=True)
    vendor_dst = project_dir / "vendor"
    fonts_dst = project_dir / "fonts"
    vendor_dst.mkdir(parents=True, exist_ok=True)
    fonts_dst.mkdir(parents=True, exist_ok=True)

    for fn in ("three.module.js", "three.core.js"):
        src = ASSETS_DIR / "vendor" / fn
        if src.is_file():
            shutil.copy2(src, vendor_dst / fn)
    for fn in ("poppins-400.woff2", "poppins-600.woff2", "poppins-800.woff2", "space-grotesk-700.woff2", "jbmono-800.woff2"):
        src = ASSETS_DIR / "fonts" / fn
        if src.is_file():
            shutil.copy2(src, fonts_dst / fn)

    scenes = timeline.get("scenes", [])
    n = len(scenes)
    mid_3d_idx = (n // 2) if n >= 5 else -1

    # Build recap rows dynamically from up to 4 non-hook/non-outro scenes
    middle = [s for i, s in enumerate(scenes) if i > 0 and s.get("template") != "cta_outro"][:4]
    recap_rows = []
    for ri, ms in enumerate(middle):
        recap_rows.append({
            "left": _clean_label(ms.get("eyebrow") or f"Point {ri + 1}", 18).title(),
            "right": _short_title(ms.get("headline") or ms.get("eyebrow") or "Detail", 2),
            "color": ACCENT_CYCLE[ri % len(ACCENT_CYCLE)],
        })

    render_scenes = []
    diag_html_parts = []
    prev_accent = ""
    color_idx = 0
    for idx, sc in enumerate(scenes):
        is_3d = (idx == 0) or (idx == mid_3d_idx and sc.get("template") != "cta_outro")
        accent = ACCENT_CYCLE[color_idx % len(ACCENT_CYCLE)]
        if accent == prev_accent:
            color_idx += 1
            accent = ACCENT_CYCLE[color_idx % len(ACCENT_CYCLE)]
        prev_accent = accent
        color_idx += 1
        if idx == 0:
            accent = "#FACC15"
        elif sc.get("template") == "cta_outro":
            accent = "#2DD4BF"

        tpl = sc.get("template", "fact_card")
        pill_txt = "RECAP" if tpl == "cta_outro" else str(sc.get("eyebrow") or f"STEP {idx + 1}").upper()[:24]
        render_scenes.append({
            "id": sc.get("id", idx + 1),
            "world": "3d" if is_3d else "grid",
            "mode_3d": "hook" if idx == 0 else "mid",
            "tpl": tpl,
            "pill": pill_txt,
            "accent": accent,
            "phone_title": _short_title(sc.get("eyebrow") or "EXPLAINER", 2).upper(),
            "phone_main": _short_title(sc.get("headline") or "", 3),
            "start": float(sc.get("start", sc.get("scene_start", 0.0))),
            "end": float(sc.get("end", sc.get("scene_end", 0.0))),
        })
        if not is_3d:
            diag_html_parts.append(_build_diagram_html(sc, idx, accent, recap_rows))

    chunks = _build_chunks(timeline, words_per_chunk=4)
    cat_label = str(timeline.get("category") or "SCIENCE").upper()
    data = {
        "total_dur": float(timeline["total_duration"]),
        "header_left": cat_label,
        "header_right": "DAILY EXPLAINER",
        "scenes": render_scenes,
        "chunks": chunks,
    }
    esc = html_mod.escape
    data_json = json.dumps(data)

    html = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=1080,height=1920,initial-scale=1.0" />
<title>{esc(str(timeline.get("title", "Tech Hybrid Reel")))}</title>
<style>
  @font-face {{ font-family: "Poppins"; src: url("fonts/poppins-400.woff2") format("woff2"); font-weight: 400; font-display: block; }}
  @font-face {{ font-family: "Poppins"; src: url("fonts/poppins-600.woff2") format("woff2"); font-weight: 600; font-display: block; }}
  @font-face {{ font-family: "Poppins"; src: url("fonts/poppins-800.woff2") format("woff2"); font-weight: 800; font-display: block; }}
  @font-face {{ font-family: "SpaceGrotesk"; src: url("fonts/space-grotesk-700.woff2") format("woff2"); font-weight: 700; font-display: block; }}
  @font-face {{ font-family: "JBMono"; src: url("fonts/jbmono-800.woff2") format("woff2"); font-weight: 800; font-display: block; }}
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  html, body {{ width: 1080px; height: 1920px; overflow: hidden; background: #0C0B19; color: #FFFFFF; font-family: "Poppins", sans-serif; }}
  #stage {{ position: relative; width: 1080px; height: 1920px; overflow: hidden; background: #0C0B19; }}
  #world-grid {{
    position: absolute; inset: 0; z-index: 1;
    background:
      radial-gradient(ellipse 85% 55% at 50% 42%, rgba(99,102,241,0.08) 0%, rgba(12,11,25,0) 70%),
      linear-gradient(rgba(148,163,184,0.075) 1.5px, transparent 1.5px),
      linear-gradient(90deg, rgba(148,163,184,0.075) 1.5px, transparent 1.5px),
      #0C0B19;
    background-size: 100% 100%, 54px 54px, 54px 54px, 100% 100%;
  }}
  #world-3d {{ position: absolute; inset: 0; width: 1080px; height: 1920px; opacity: 0; z-index: 2; }}
  #warm-top {{ position: absolute; left: 0; right: 0; top: 0; height: 390px; background: linear-gradient(180deg, rgba(28,16,18,0.58), rgba(28,16,18,0)); opacity: 0; z-index: 5; }}
  #warm-bot {{ position: absolute; left: 0; right: 0; bottom: 0; height: 680px; background: linear-gradient(0deg, rgba(20,12,14,0.84), rgba(20,12,14,0.38) 55%, rgba(20,12,14,0)); opacity: 0; z-index: 5; }}
  #top-chrome {{ position: absolute; left: 78px; right: 78px; top: 205px; z-index: 20; }}
  #hdr-row {{ display: flex; justify-content: space-between; font-family: "JBMono", monospace; font-weight: 800; font-size: 20px; letter-spacing: 0.22em; color: rgba(245,238,224,0.86); text-shadow: 0 2px 10px rgba(0,0,0,0.45); margin-bottom: 14px; }}
  #seg-rail {{ display: flex; gap: 10px; width: 100%; height: 6px; margin-bottom: 22px; }}
  .seg {{ flex: 1; height: 100%; border-radius: 4px; background: rgba(255,255,255,0.18); overflow: hidden; }}
  .seg-fill {{ width: 0%; height: 100%; border-radius: 4px; background: #F4EFE6; }}
  #section-pill {{ display: inline-flex; align-items: center; gap: 12px; padding: 9px 24px; border-radius: 999px; border: 2px solid #818CF8; background: rgba(12,11,25,0.72); font-family: "JBMono", monospace; font-weight: 800; font-size: 20px; letter-spacing: 0.14em; color: #818CF8; }}
  #pill-dot {{ width: 10px; height: 10px; border-radius: 50%; background: #818CF8; }}
  #diagram-stage {{ position: absolute; inset: 0; z-index: 10; pointer-events: none; }}
  .card-screen {{ position: absolute; inset: 0; opacity: 0; }}
  .card-title {{ position: absolute; left: 56px; right: 56px; top: 382px; text-align: center; font-weight: 800; font-size: 76px; line-height: 1.08; letter-spacing: -0.02em; }}
  .card-sub {{ position: absolute; left: 60px; right: 60px; top: 486px; text-align: center; font-family: "JBMono", monospace; font-weight: 800; font-size: 23px; letter-spacing: 0.22em; color: rgba(226,232,240,0.82); }}
  .dbox {{ position: absolute; border-radius: 22px; background: rgba(19,19,38,0.92); border: 3px solid rgba(148,163,184,0.34); box-shadow: 0 18px 42px rgba(0,0,0,0.45); }}
  #sub-wrap {{ position: absolute; left: 68px; right: 68px; top: 1352px; height: 110px; display: flex; align-items: center; justify-content: center; text-align: center; z-index: 30; }}
  #sub-line {{ font-weight: 800; font-size: 50px; line-height: 1.18; text-shadow: 0 4px 18px rgba(0,0,0,0.68); }}
  .sw-on {{ color: #FFFFFF; }} .sw-off {{ color: rgba(148,158,180,0.52); }}
  #end-fade {{ position: absolute; inset: 0; background: #0C0B19; opacity: 0; z-index: 50; }}
</style>
</head>
<body>
<div id="stage">
  <div id="world-grid"></div>
  <canvas id="world-3d" width="1080" height="1920"></canvas>
  <div id="warm-top"></div>
  <div id="warm-bot"></div>
  <div id="top-chrome">
    <div id="hdr-row"><span>{esc(cat_label)}</span><span>DAILY EXPLAINER</span></div>
    <div id="seg-rail"></div>
    <div id="section-pill"><span id="pill-dot"></span><span id="pill-txt"></span></div>
  </div>
  <div id="diagram-stage">{''.join(diag_html_parts)}</div>
  <div id="sub-wrap"><div id="sub-line"></div></div>
  <div id="end-fade"></div>
</div>
<script type="importmap">{{ "imports": {{ "three": "./vendor/three.module.js" }} }}</script>
<script type="module">
import * as THREE from "three";
const D = {data_json};
window.DUR = D.total_dur;
window.READY = false;

const segRail = document.getElementById("seg-rail");
const segFills = D.scenes.map(() => {{
  const s = document.createElement("div"); s.className = "seg";
  const f = document.createElement("div"); f.className = "seg-fill";
  s.appendChild(f); segRail.appendChild(s); return f;
}});

// Three.js toon-shaded World B
const c3d = document.getElementById("world-3d");
const renderer = new THREE.WebGLRenderer({{ canvas: c3d, antialias: true }});
renderer.setSize(1080, 1920, false); renderer.setPixelRatio(1);
renderer.outputColorSpace = THREE.SRGBColorSpace;
const scene = new THREE.Scene();
const bgCv = document.createElement("canvas"); bgCv.width = 512; bgCv.height = 1024;
const bgCtx = bgCv.getContext("2d");
const grd = bgCtx.createLinearGradient(0, 0, 0, 1024);
grd.addColorStop(0.0, "#4B2B45"); grd.addColorStop(0.32, "#A8563C");
grd.addColorStop(0.58, "#E89B5B"); grd.addColorStop(1.0, "#351C22");
bgCtx.fillStyle = grd; bgCtx.fillRect(0, 0, 512, 1024);
scene.background = new THREE.CanvasTexture(bgCv);
const camera = new THREE.PerspectiveCamera(42, 1080 / 1920, 0.1, 100);
const gradData = new Uint8Array([92,92,92,255, 178,178,178,255, 255,255,255,255]);
const toonGrad = new THREE.DataTexture(gradData, 3, 1, THREE.RGBAFormat);
toonGrad.minFilter = THREE.NearestFilter; toonGrad.magFilter = THREE.NearestFilter; toonGrad.needsUpdate = true;
const toon = (color) => new THREE.MeshToonMaterial({{ color, gradientMap: toonGrad }});
const addO = (p, g, c, os = 1.05) => {{
  const gr = new THREE.Group();
  const ol = new THREE.Mesh(g, new THREE.MeshBasicMaterial({{ color: 0x1A1014, side: THREE.BackSide }}));
  ol.scale.setScalar(os);
  gr.add(ol, new THREE.Mesh(g, toon(c))); p.add(gr); return gr;
}};
scene.add(new THREE.AmbientLight(0xFFD9B8, 0.72));
const kL = new THREE.DirectionalLight(0xFFF3DD, 1.35); kL.position.set(3.5, 5.5, 4.5); scene.add(kL);
const rL = new THREE.DirectionalLight(0xFF8C69, 0.65); rL.position.set(-4, 2.5, -3); scene.add(rL);
const wall = new THREE.Mesh(new THREE.BoxGeometry(12, 10, 0.4), toon(0x9E503B)); wall.position.set(0, 1.4, -2.5); scene.add(wall);
const awning = new THREE.Group(); awning.position.set(0, 3.05, -1.6);
for (let i = -3; i <= 3; i++) {{
  const s = addO(awning, new THREE.BoxGeometry(0.92, 0.16, 1.45), i % 2 === 0 ? 0xD9483B : 0xF5EBD8, 1.04);
  s.position.set(i * 0.94, 0, 0); s.rotation.x = 0.25;
}}
scene.add(awning);
for (let i = -3; i <= 3; i++) {{
  const b = new THREE.Mesh(new THREE.SphereGeometry(0.11, 12, 12), new THREE.MeshBasicMaterial({{ color: 0xFFE9A8 }}));
  b.position.set(i * 0.85, 2.38 - Math.abs(i) * 0.08, -1.4); scene.add(b);
}}
const railBar = addO(scene, new THREE.BoxGeometry(8, 0.22, 0.22), 0x8F4D32, 1.03); railBar.position.set(0, -1.05, 0.95);
for (let i = -3; i <= 3; i++) {{ const p = addO(scene, new THREE.CylinderGeometry(0.08, 0.08, 2, 10), 0x6E3A26, 1.06); p.position.set(i * 0.92, -2.05, 0.95); }}
const floor = new THREE.Mesh(new THREE.BoxGeometry(12, 0.5, 8), toon(0x452222)); floor.position.set(0, -2.95, 0); scene.add(floor);

const mascot = new THREE.Group(); mascot.position.set(-0.82, -0.22, -0.1); scene.add(mascot);
const torso = addO(mascot, new THREE.CapsuleGeometry(0.56, 0.95, 10, 18), 0xE04F5F, 1.045); torso.position.set(0, -0.45, 0);
const belt = addO(mascot, new THREE.CylinderGeometry(0.59, 0.59, 0.14, 18), 0x262635, 1.04); belt.position.set(0, -0.82, 0);
const head = new THREE.Group(); head.position.set(0, 0.92, 0.05); mascot.add(head);
addO(head, new THREE.SphereGeometry(0.76, 24, 24), 0xE3B18A, 1.045);
const hair = addO(head, new THREE.SphereGeometry(0.79, 22, 16, 0, Math.PI * 2, 0, Math.PI * 0.48), 0x2E1D1B, 1.035);
hair.position.set(0, 0.06, -0.04); hair.rotation.x = -0.15;
const eyeL = new THREE.Mesh(new THREE.SphereGeometry(0.18, 16, 16), new THREE.MeshBasicMaterial({{ color: 0xFFFFFF }}));
eyeL.position.set(-0.26, 0.08, 0.65); eyeL.scale.set(1, 1.05, 0.55); head.add(eyeL);
const pupL = new THREE.Mesh(new THREE.SphereGeometry(0.10, 14, 14), new THREE.MeshBasicMaterial({{ color: 0x1F1518 }})); pupL.position.set(-0.24, 0.07, 0.74); head.add(pupL);
const eyeR = eyeL.clone(); eyeR.position.x = 0.26; head.add(eyeR);
const pupR = pupL.clone(); pupR.position.x = 0.24; head.add(pupR);
const chkL = new THREE.Mesh(new THREE.CircleGeometry(0.12, 16), new THREE.MeshBasicMaterial({{ color: 0xEB8D8D, transparent: true, opacity: 0.72 }}));
chkL.position.set(-0.44, -0.12, 0.64); chkL.rotation.y = -0.45; head.add(chkL);
const chkR = chkL.clone(); chkR.position.x = 0.44; chkR.rotation.y = 0.45; head.add(chkR);
const smile = new THREE.Mesh(new THREE.TorusGeometry(0.18, 0.036, 10, 20, Math.PI), new THREE.MeshBasicMaterial({{ color: 0x3D1E22 }}));
smile.position.set(0, -0.18, 0.70); smile.rotation.z = Math.PI; head.add(smile);
const armL = new THREE.Group(); armL.position.set(-0.68, 0.02, 0); mascot.add(armL);
const armLm = addO(armL, new THREE.CapsuleGeometry(0.16, 0.56, 8, 12), 0xE04F5F, 1.06); armLm.position.set(-0.26, -0.18, 0.12); armLm.rotation.z = -0.7;
const handL = addO(armL, new THREE.SphereGeometry(0.19, 14, 14), 0xE3B18A, 1.06); handL.position.set(-0.56, -0.35, 0.22);
const armR = new THREE.Group(); armR.position.set(0.68, 0.02, -0.08); mascot.add(armR);
const armRm = addO(armR, new THREE.CapsuleGeometry(0.16, 0.56, 8, 12), 0xE04F5F, 1.06); armRm.position.set(0.28, -0.12, 0.06); armRm.rotation.z = 0.85;
const handR = addO(armR, new THREE.SphereGeometry(0.18, 14, 14), 0xE3B18A, 1.06); handR.position.set(0.56, -0.22, 0.12);

const phCv = document.createElement("canvas"); phCv.width = 256; phCv.height = 480;
const phCtx = phCv.getContext("2d");
const phTex = new THREE.CanvasTexture(phCv); phTex.colorSpace = THREE.SRGBColorSpace;
const phoneGrp = new THREE.Group(); phoneGrp.position.set(0.76, 0.16, 0.45); phoneGrp.rotation.y = -0.20;
addO(phoneGrp, new THREE.BoxGeometry(1.06, 1.94, 0.12), 0x1E1B29, 1.045);
const scr = new THREE.Mesh(new THREE.PlaneGeometry(0.92, 1.74), new THREE.MeshBasicMaterial({{ map: phTex }}));
scr.position.set(0, 0, 0.068); phoneGrp.add(scr); scene.add(phoneGrp);

function drawPhone(sc, lt) {{
  const c = phCtx; c.fillStyle = "#FFFFFF"; c.fillRect(0, 0, 256, 480);
  c.fillStyle = sc.mode_3d === "hook" ? "#F59E0B" : "#10B981"; c.fillRect(0, 0, 256, 94);
  c.fillStyle = "#FFFFFF"; c.font = "800 22px sans-serif"; c.textAlign = "center";
  c.fillText((sc.phone_title || "EXPLAINER").slice(0, 14), 128, 56);
  if (sc.mode_3d === "hook") {{
    c.strokeStyle = "#F59E0B"; c.lineWidth = 8;
    const ly = 150 + ((Math.sin(lt * 3.8) + 1) * 0.5) * 145;
    c.fillStyle = "#0F172A"; c.beginPath(); c.roundRect(42, 146, 172, 172, 18); c.fill();
    c.fillStyle = "#FACC15"; c.fillRect(54, ly, 148, 8);
    c.fillStyle = "#0F172A"; c.font = "800 24px sans-serif";
    c.fillText((sc.phone_main || "").slice(0, 15), 128, 376);
  }} else {{
    const done = lt > 1.0;
    c.strokeStyle = done ? "#10B981" : "#F59E0B"; c.lineWidth = 14; c.beginPath();
    if (done) {{
      c.fillStyle = "#DCFCE7"; c.arc(128, 226, 64, 0, 6.283); c.fill(); c.stroke();
      c.beginPath(); c.moveTo(96, 226); c.lineTo(120, 250); c.lineTo(162, 202); c.stroke();
    }} else {{
      c.arc(128, 226, 54, lt * 6, lt * 6 + 4.2); c.stroke();
    }}
    c.fillStyle = "#0F172A"; c.font = "800 22px sans-serif";
    c.fillText((sc.phone_main || "ACTIVE").slice(0, 15), 128, 355);
  }}
  phTex.needsUpdate = true;
}}

const c01 = (v) => (v < 0 ? 0 : v > 1 ? 1 : v);
const eo = (v) => 1 - Math.pow(1 - c01(v), 3);
const pillEl = document.getElementById("section-pill");
const pillDot = document.getElementById("pill-dot");
const pillTxt = document.getElementById("pill-txt");
const warmTop = document.getElementById("warm-top");
const warmBot = document.getElementById("warm-bot");
const subLine = document.getElementById("sub-line");
const endFade = document.getElementById("end-fade");

window.render = function(t) {{
  let si = 0;
  for (let i = 0; i < D.scenes.length; i++) if (t >= D.scenes[i].start) si = i;
  const sc = D.scenes[si];
  const lt = Math.max(0, t - sc.start);
  const sd = Math.max(0.1, sc.end - sc.start);
  const u = c01(lt / sd);

  for (let i = 0; i < segFills.length; i++) {{
    segFills[i].style.width = i < si ? "100%" : (i === si ? `${{(u * 100).toFixed(1)}}%` : "0%");
    segFills[i].style.background = i === si ? sc.accent : "#F4EFE6";
  }}
  pillTxt.textContent = sc.pill; pillEl.style.borderColor = sc.accent;
  pillEl.style.color = sc.accent; pillDot.style.background = sc.accent;

  const is3D = sc.world === "3d";
  c3d.style.opacity = is3D ? "1" : "0";
  warmTop.style.opacity = is3D ? "1" : "0";
  warmBot.style.opacity = is3D ? "1" : "0";
  if (is3D) {{
    const isHook = sc.mode_3d === "hook";
    camera.position.set(isHook ? 0.0 : -0.08, isHook ? 0.65 : 0.72, isHook ? 9.5 - 0.55 * u : 8.9 - 0.45 * u);
    camera.lookAt(0, 0.45, 0);
    mascot.position.y = -0.22 + Math.sin(t * 2.6) * 0.04;
    head.rotation.z = Math.sin(t * 1.4) * 0.04;
    armL.rotation.z = isHook ? Math.sin(t * 3.0) * 0.14 : -0.10;
    const blink = (t % 3.2) > 3.05 ? 0.12 : 1.0;
    eyeL.scale.y = blink * 1.05; eyeR.scale.y = blink * 1.05;
    phoneGrp.position.y = 0.16 + Math.sin(t * 2.2 + 0.6) * 0.05;
    drawPhone(sc, lt);
    renderer.render(scene, camera);
  }}

  for (const el of document.querySelectorAll(".card-screen")) el.style.opacity = "0";
  if (!is3D) {{
    const active = document.getElementById("diag-" + sc.id);
    if (active) {{
      active.style.opacity = "1";
      const ip = eo(lt / 0.30);
      active.style.transform = `translate3d(0, ${{(1 - ip) * 26}}px, 0)`;
    }}
    document.querySelectorAll(`.anim-bar-a[data-sid="${{sc.id}}"]`).forEach(el => {{ el.style.width = `${{(eo((lt-0.1)/0.55)*94).toFixed(1)}}%`; }});
    document.querySelectorAll(`.anim-orb-a[data-sid="${{sc.id}}"]`).forEach(el => {{ el.style.left = `${{(eo((lt-0.1)/0.55)*828).toFixed(1)}}px`; }});
    document.querySelectorAll(`.anim-bar-b[data-sid="${{sc.id}}"]`).forEach(el => {{ el.style.width = `${{(eo((lt-0.1)/3.8)*34).toFixed(1)}}%`; }});
    document.querySelectorAll(`.anim-orb-b[data-sid="${{sc.id}}"]`).forEach(el => {{ el.style.left = `${{(eo((lt-0.1)/3.8)*280).toFixed(1)}}px`; }});
    document.querySelectorAll(`.shard-box[data-sid="${{sc.id}}"]`).forEach((box) => {{
      const bi = Number(box.dataset.bi || 0);
      box.querySelectorAll(".shard-bar").forEach((bar, k) => {{
        bar.style.opacity = eo((lt - 0.15 - bi * 0.18 - k * 0.16) / 0.3).toFixed(2);
      }});
    }});
    document.querySelectorAll(`.flow-p1[data-sid="${{sc.id}}"]`).forEach(el => {{
      const u1 = (lt * 0.6) % 1, o1 = 1 - u1;
      el.setAttribute("cx", (o1*o1*208 + 2*o1*u1*540 + u1*u1*872).toFixed(1));
      el.setAttribute("cy", (o1*o1*760 + 2*o1*u1*595 + u1*u1*760).toFixed(1));
    }});
    document.querySelectorAll(`.flow-p2[data-sid="${{sc.id}}"]`).forEach(el => {{
      const u2 = ((lt * 0.55) + 0.5) % 1, o2 = 1 - u2;
      el.setAttribute("cx", (o2*o2*872 + 2*o2*u2*540 + u2*u2*208).toFixed(1));
      el.setAttribute("cy", (o2*o2*945 + 2*o2*u2*1085 + u2*u2*945).toFixed(1));
    }});
    document.querySelectorAll(`.graph-scan[data-sid="${{sc.id}}"]`).forEach(el => {{
      const pts = [[250,765],[540,695],[830,795],[770,1040],[400,1000]];
      const seg = (lt * 1.15) % pts.length, i0 = Math.floor(seg), i1 = (i0 + 1) % pts.length, f = seg - i0;
      el.setAttribute("cx", (pts[i0][0] + (pts[i1][0] - pts[i0][0]) * f).toFixed(1));
      el.setAttribute("cy", (pts[i0][1] + (pts[i1][1] - pts[i0][1]) * f).toFixed(1));
    }});
    if (sc.tpl === "cta_outro") {{
      document.querySelectorAll(".recap-row").forEach((row) => {{
        const ri = Number(row.dataset.ri || 0);
        const rp = eo((lt - 0.15 - ri * 0.32) / 0.32);
        row.style.opacity = rp.toFixed(3);
        row.style.transform = `translate3d(${{(1 - rp) * -34}}px,0,0)`;
      }});
    }}
  }}

  const ch = D.chunks.find(c => t >= c.start && t <= c.end);
  subLine.innerHTML = ch ? ch.words.map(w => `<span class="${{t >= w.start ? 'sw-on' : 'sw-off'}}">${{w.word}}</span>`).join(" ") : "";
  const tf = D.total_dur - 0.65;
  endFade.style.opacity = t > tf ? c01((t - tf) / 0.6).toFixed(3) : "0";
}};
window.renderAt = window.render;
document.fonts.ready.then(() => {{ window.render(0); window.READY = true; }});
</script>
</body>
</html>
"""
    out = project_dir / "index.html"
    out.write_text(html, encoding="utf-8")
    print(f"Tech hybrid composition written: {out} ({float(timeline['total_duration']):.2f}s, {len(scenes)} scenes)")
    return out
