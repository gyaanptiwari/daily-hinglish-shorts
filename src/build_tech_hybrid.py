"""Dark-Grid Tech Explainer renderer (tech-hybrid-reel — upgraded pure-diagram edition, zero 3D toon).

Renders every scene cleanly on the #0C0B19 midnight drafting grid with:
  - One glowing signature accent color per concept (never reused back-to-back)
  - Shared top chrome: domain mono header, segmented progress rail, outlined section pill
  - Crisp template-matched animated diagrams (no toy 3D mascots!):
      * hook_impact    -> Hero Architecture Signal Card with pulsing node matrix & key question
      * fact_card      -> Curved Bezier request-flow packets + Step A / Core / Step B cards
      * big_stat       -> Glowing horizontal slider/bar race vs baseline
      * timeline_year  -> Year milestone badge + filling N1..N4 shard/stage buckets
      * split_compare  -> Atomic dual-column transfer/comparison cards
      * reveal_twist   -> Glowing node-edge anomaly/insight graph with live scanner orb
      * cta_outro      -> Color-coded Quick Recap cheat-sheet table + natural brand-free CTA pill
  - Bare progressive white->grey 4-word Hinglish subtitles (zero bulky pill box)

Works dynamically for ANY 6-9 scene timeline.json produced by generate_audio.py.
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

from visual_components import (
    has_visual_spec,
    render_visual_html,
    vc_animate_js,
    vc_css,
)

ACCENT_CYCLE = [
    "#818CF8",  # Periwinkle Blue (gateway / routing / SQL / architecture)
    "#FACC15",  # Warm Amber Gold (hook / cache / RAM / speed)
    "#FB7185",  # Coral Rose (search / risk / myth / twist)
    "#4ADE80",  # Mint Green (ledger / verified / storage / solution)
    "#C084FC",  # Orchid Violet (scale / sharding / AI / distributed)
    "#2DD4BF",  # Teal Aqua (graphs / recap / pipelines / fabric)
]

TECH_POSITIVE_KW = {
    "sql", "database", "postgres", "mysql", "mongodb", "redis", "cassandra", "neo4j",
    "elasticsearch", "fabric", "microsoft fabric", "onelake", "databricks", "delta lake",
    "lakehouse", "warehouse", "pipeline", "etl", "elt", "spark", "kafka", "airflow",
    "ai", "genai", "llm", "rag", "transformer", "embedding", "vector", "agent",
    "machine learning", "neural", "cloud", "aws", "azure", "gcp", "kubernetes", "docker",
    "microservice", "api", "gateway", "cache", "indexing", "sharding", "partition",
    "distributed", "latency", "throughput", "acid", "transaction", "upi", "encryption",
    "dna", "data", "storage", "cpu", "gpu", "ram", "disk", "algorithm", "software",
}


def is_tech_hybrid_suitable(script: dict) -> tuple[bool, str]:
    blob_parts = [script.get("title", ""), script.get("slug", "").replace("-", " "), script.get("description", "")]
    for sc in script.get("scenes", []):
        blob_parts.extend([sc.get("eyebrow", ""), sc.get("headline", ""), sc.get("subtext", ""), sc.get("narration", "")])
    text = " ".join(str(p) for p in blob_parts).lower()
    cat = str(script.get("category", "")).lower().strip()
    hits = sorted(kw for kw in TECH_POSITIVE_KW if re.search(rf"\b{re.escape(kw)}\b", text))
    if len(hits) >= 2:
        return True, f"tech explainer (matched: {', '.join(hits[:4])})"
    if cat in ("science", "space", "tech", "data", "ai", "cloud") and len(hits) >= 1:
        return True, f"{cat} explainer (matched: {hits[0]})"
    return False, f"general topic ({cat})"


def _short_title(text: str, max_words: int = 3) -> str:
    clean = re.sub(r"#\S+", "", str(text or "")).strip()
    clean = re.sub(r"\s+", " ", clean)
    words = clean.split()
    return clean if len(words) <= max_words else " ".join(words[:max_words])


def _clean_label(text: str, max_chars: int = 22) -> str:
    s = re.sub(r"\s+", " ", str(text or "")).strip()
    return s if len(s) <= max_chars else s[: max_chars - 1].rstrip() + "…"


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
                wp = per / max(1, len(grp))
                chunks.append({
                    "start": round(ws, 3),
                    "end": round(ws + per - 0.03, 3),
                    "words": [{"word": t, "start": round(ws + wi * wp, 3), "end": round(ws + (wi + 1) * wp, 3)} for wi, t in enumerate(grp)],
                })
            continue
        for i in range(0, len(words), words_per_chunk):
            grp = words[i:i + words_per_chunk]
            chunks.append({
                "start": float(grp[0]["start"]),
                "end": float(grp[-1]["end"]) + (0.28 if i + words_per_chunk >= len(words) else 0.08),
                "words": [{"word": str(w["word"]).strip(), "start": float(w["start"]), "end": float(w["end"])} for w in grp],
            })
    for i in range(len(chunks) - 1):
        if chunks[i]["end"] > chunks[i + 1]["start"] - 0.02:
            chunks[i]["end"] = max(chunks[i]["start"] + 0.08, chunks[i + 1]["start"] - 0.02)
    return chunks


def _build_diagram_html(sc: dict, idx: int, accent: str, recap_rows: list[dict], domain_label: str) -> str:
    esc = html_mod.escape
    sid = sc.get("id", idx + 1)
    tpl = sc.get("template", "fact_card")
    title = esc(_short_title(sc.get("headline", ""), 4))
    sub = esc(str(sc.get("eyebrow", "KEY MECHANISM")).upper()[:34])
    subtext = esc(_clean_label(sc.get("subtext", ""), 80))

    title_block = (
        f'<div class="card-title" style="color:{accent};text-shadow:0 0 38px {accent}55;">{title}</div>'
        f'<div class="card-sub">{sub}</div>'
    )

    if has_visual_spec(sc):
        vtype = sc["visual"]["type"]
        vis_html = render_visual_html(sc, dark_surface=True)
        sub_row = (
            f'<div style="position:absolute;left:70px;right:70px;top:1244px;text-align:center;'
            f'font-family:JBMono,monospace;font-size:23px;color:rgba(226,232,240,0.82);">{subtext}</div>'
            if (subtext and vtype != "recap_table") else ""
        )
        return f"""
        <div class="card-screen" id="diag-{sid}">
          {title_block}
          <div style="position:absolute;left:62px;right:62px;top:548px;--vc-accent:{accent};--vc-border:{accent};--vc-surface:rgba(19,19,38,0.95);--vc-node-bg:rgba(24,24,48,0.96);--vc-ink:#FFFFFF;--vc-muted:#CBD5E1;--vc-border-soft:rgba(148,163,184,0.28);--vc-code-bg:#0A0F1F;--vc-accent-ink:#0C0B19;--vc-th-bg:rgba(99,102,241,0.18);--vc-radius:20px;--vc-border-w:3px;--vc-font-mono:JBMono,monospace;--vc-font-sans:Poppins,sans-serif;">
            {vis_html}
          </div>
          {sub_row}
        </div>"""

    if tpl == "hook_impact":
        # Sleek Hero Architecture Card (replaces old toy 3D mascot — crisp senior-engineer look!)
        hl_full = esc(_clean_label(sc.get("headline", ""), 46))
        return f"""
        <div class="card-screen" id="diag-{sid}">
          <div style="position:absolute;left:70px;right:70px;top:372px;text-align:center;font-weight:800;font-size:74px;line-height:1.10;color:#FFFFFF;letter-spacing:-0.025em;text-shadow:0 0 42px {accent}44;">{hl_full}</div>
          <div class="card-sub" style="top:548px;color:{accent};">{sub}</div>
          <div class="dbox" style="left:82px;top:636px;width:916px;height:418px;border-color:{accent};border-width:4px;box-shadow:0 0 54px {accent}33;overflow:hidden;">
            <svg width="916" height="418" style="position:absolute;inset:0;">
              <line x1="170" y1="209" x2="458" y2="120" stroke="{accent}" stroke-width="3.5" opacity="0.55" stroke-dasharray="10 8"/>
              <line x1="170" y1="209" x2="458" y2="298" stroke="{accent}" stroke-width="3.5" opacity="0.55" stroke-dasharray="10 8"/>
              <line x1="458" y1="120" x2="746" y2="209" stroke="#4ADE80" stroke-width="3.5" opacity="0.65" stroke-dasharray="10 8"/>
              <line x1="458" y1="298" x2="746" y2="209" stroke="#4ADE80" stroke-width="3.5" opacity="0.65" stroke-dasharray="10 8"/>
              <circle class="hook-orb1" data-sid="{sid}" cx="170" cy="209" r="11" fill="#FFFFFF" style="filter:drop-shadow(0 0 10px {accent})"/>
              <circle class="hook-orb2" data-sid="{sid}" cx="458" cy="298" r="10" fill="#4ADE80" style="filter:drop-shadow(0 0 10px #4ADE80)"/>
              <circle cx="170" cy="209" r="46" fill="#131326" stroke="{accent}" stroke-width="4"/>
              <circle cx="458" cy="120" r="44" fill="#131326" stroke="{accent}" stroke-width="3.5"/>
              <circle cx="458" cy="298" r="44" fill="#131326" stroke="#818CF8" stroke-width="3.5"/>
              <circle cx="746" cy="209" r="50" fill="#10291D" stroke="#4ADE80" stroke-width="4.5"/>
              <text x="170" y="216" text-anchor="middle" fill="#FFFFFF" font-family="JBMono,monospace" font-size="20" font-weight="800">INPUT</text>
              <text x="458" y="127" text-anchor="middle" fill="{accent}" font-family="JBMono,monospace" font-size="18" font-weight="800">LOGIC</text>
              <text x="458" y="305" text-anchor="middle" fill="#818CF8" font-family="JBMono,monospace" font-size="18" font-weight="800">DATA</text>
              <text x="746" y="216" text-anchor="middle" fill="#4ADE80" font-family="JBMono,monospace" font-size="20" font-weight="800">SCALE</text>
            </svg>
          </div>
          <div class="dbox" style="left:110px;top:1106px;width:860px;height:96px;border-color:{accent}88;display:flex;align-items:center;justify-content:center;gap:14px;padding:0 28px;text-align:center;">
            <span style="width:12px;height:12px;border-radius:50%;background:{accent};box-shadow:0 0 12px {accent};"></span>
            <span style="font-family:JBMono,monospace;font-size:23px;color:#E2E8F0;">{subtext or esc(domain_label)}</span>
          </div>
        </div>"""

    if tpl == "big_stat":
        raw_val = str(sc.get("stat_value") or "100")
        sfx = esc(str(sc.get("stat_suffix") or "").strip())
        lbl = esc(_clean_label(sc.get("stat_label") or sc.get("eyebrow") or "MEASURED", 18).upper())
        return f"""
        <div class="card-screen" id="diag-{sid}">
          {title_block}
          <div style="position:absolute;left:92px;top:698px;font-family:JBMono,monospace;font-size:30px;color:{accent};">{lbl}</div>
          <div style="position:absolute;right:92px;top:694px;font-family:SpaceGrotesk,sans-serif;font-weight:700;font-size:36px;color:{accent};">{esc(raw_val)} {sfx}</div>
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
        lv = esc(_clean_label(sc.get("left_value") or "—", 22))
        rt = esc(_clean_label(sc.get("right_title") or "OPTION B", 18).upper())
        rv = esc(_clean_label(sc.get("right_value") or "—", 22))
        return f"""
        <div class="card-screen" id="diag-{sid}">
          {title_block}
          <div class="dbox" style="left:88px;top:692px;width:396px;height:292px;border-color:#FB7185;border-width:4px;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:18px;padding:0 24px;text-align:center;">
            <div style="font-family:JBMono,monospace;font-size:22px;color:#94A3B8;letter-spacing:0.12em;">{lt}</div>
            <div style="font-family:SpaceGrotesk,sans-serif;font-weight:700;font-size:40px;color:#FB7185;line-height:1.12;">{lv}</div>
          </div>
          <div style="position:absolute;left:498px;top:810px;width:84px;text-align:center;font-size:54px;color:{accent};font-weight:800;">⇄</div>
          <div class="dbox" style="left:596px;top:692px;width:396px;height:292px;border-color:{accent};border-width:4px;box-shadow:0 0 42px {accent}44;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:18px;padding:0 24px;text-align:center;">
            <div style="font-family:JBMono,monospace;font-size:22px;color:#94A3B8;letter-spacing:0.12em;">{rt}</div>
            <div style="font-family:SpaceGrotesk,sans-serif;font-weight:700;font-size:40px;color:{accent};line-height:1.12;">{rv}</div>
          </div>
          <div class="dbox" style="left:140px;top:1066px;width:800px;height:106px;border-color:{accent};border-width:3px;background:rgba(19,19,38,0.96);display:flex;align-items:center;justify-content:center;padding:0 30px;text-align:center;">
            <span style="font-family:JBMono,monospace;font-size:24px;color:#FFFFFF;letter-spacing:0.06em;">{subtext or 'SIDE-BY-SIDE COMPARISON'}</span>
          </div>
        </div>"""

    if tpl == "timeline_year":
        yr = esc(str(sc.get("year") or "ARCHITECTURE"))
        ev = esc(_clean_label(sc.get("event_label") or sc.get("eyebrow") or "MILESTONE", 26).upper())
        return f"""
        <div class="card-screen" id="diag-{sid}">
          {title_block}
          <div class="dbox" style="left:220px;top:648px;width:640px;height:142px;border-color:{accent};border-width:4px;box-shadow:0 0 40px {accent}44;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:6px;">
            <div style="font-family:SpaceGrotesk,sans-serif;font-weight:700;font-size:70px;color:{accent};line-height:1;">{yr}</div>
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
          <div class="dbox" style="left:162px;top:678px;width:176px;height:176px;border-radius:50%;border-color:{accent};border-width:5px;background:#1A1328;display:flex;align-items:center;justify-content:center;font-weight:800;font-size:23px;color:#fff;text-align:center;padding:12px;">{n1}</div>
          <div class="dbox" style="left:450px;top:606px;width:180px;height:180px;border-radius:50%;border-color:{accent};border-width:5px;background:#1A1328;display:flex;align-items:center;justify-content:center;font-weight:800;font-size:26px;color:#fff;">Pattern</div>
          <div class="dbox" style="left:740px;top:704px;width:182px;height:182px;border-radius:50%;border-color:{accent};border-width:5px;background:#1A1328;display:flex;align-items:center;justify-content:center;font-weight:800;font-size:26px;color:#fff;">Signal</div>
          <div class="dbox" style="left:308px;top:910px;width:182px;height:182px;border-radius:50%;border-color:{accent};border-width:5px;background:#1A1328;display:flex;align-items:center;justify-content:center;font-weight:800;font-size:26px;color:#fff;">Check</div>
          <div class="dbox" style="left:678px;top:950px;width:184px;height:184px;border-radius:50%;border-color:#4ADE80;border-width:5px;background:#10291D;box-shadow:0 0 38px rgba(74,222,128,0.45);display:flex;flex-direction:column;align-items:center;justify-content:center;text-align:center;padding:12px;">
            <div style="font-weight:800;font-size:23px;color:#fff;line-height:1.15;">{n5}</div>
            <div style="font-family:JBMono,monospace;font-size:17px;color:#4ADE80;margin-top:6px;">KEY INSIGHT</div>
          </div>
          <div style="position:absolute;left:70px;right:70px;top:1182px;text-align:center;font-family:JBMono,monospace;font-size:22px;color:{accent};">{subtext}</div>
        </div>"""

    if tpl == "cta_outro":
        rows_html = []
        for ri, r in enumerate(recap_rows):
            rc = r["color"]
            rows_html.append(
                f'<div class="recap-row" data-ri="{ri}" style="display:flex;align-items:center;gap:18px;opacity:0;">'
                f'<div style="flex:1.15;height:102px;border-radius:18px;background:rgba(19,19,38,0.94);border:3px solid rgba(148,163,184,0.3);display:flex;align-items:center;padding:0 24px;gap:18px;">'
                f'<span style="font-family:JBMono,monospace;font-size:28px;color:{rc};">{ri + 1}</span>'
                f'<span style="font-weight:800;font-size:29px;color:#FFFFFF;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">{esc(r["left"])}</span>'
                f'</div>'
                f'<span style="font-size:34px;color:{rc};font-weight:800;">→</span>'
                f'<div style="flex:1;height:102px;border-radius:18px;background:{rc};display:flex;align-items:center;justify-content:center;padding:0 16px;box-shadow:0 0 28px {rc}55;">'
                f'<span style="font-weight:800;font-size:28px;color:#0C0B19;text-align:center;line-height:1.15;">{esc(r["right"])}</span>'
                f'</div></div>'
            )
        cta_txt = esc(_clean_label(sc.get("cta_text") or "Follow for more tech explainers", 42))
        return f"""
        <div class="card-screen" id="diag-{sid}">
          <div class="card-title" style="color:#FACC15;font-size:80px;">Quick Recap</div>
          <div class="card-sub">KEY POINTS  ·  AT A GLANCE</div>
          <div style="position:absolute;left:78px;right:78px;top:594px;display:flex;flex-direction:column;gap:22px;">
            {''.join(rows_html)}
          </div>
          <div class="dbox" style="left:170px;top:1148px;width:740px;height:82px;border-color:#2DD4BF;background:rgba(13,40,42,0.88);display:flex;align-items:center;justify-content:center;padding:0 28px;">
            <span style="font-family:JBMono,monospace;font-size:22px;color:#2DD4BF;letter-spacing:0.06em;">{cta_txt}</span>
          </div>
        </div>"""

    # Default fact_card: Curved Bezier Request Flow + bullets
    bullets = sc.get("bullets") or []
    b1 = esc(_clean_label(bullets[0], 34)) if len(bullets) > 0 else "Input"
    b2 = esc(_clean_label(bullets[1], 34)) if len(bullets) > 1 else "Output"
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
      <div class="dbox" style="left:72px;top:752px;width:276px;height:200px;display:flex;flex-direction:column;align-items:center;justify-content:center;padding:0 16px;text-align:center;">
        <div style="font-family:JBMono,monospace;font-size:18px;color:#94A3B8;margin-bottom:8px;">STEP A</div>
        <div style="font-weight:800;font-size:23px;color:#fff;line-height:1.22;">{b1}</div>
      </div>
      <div class="dbox" style="left:392px;top:726px;width:296px;height:240px;border-color:{accent};border-width:4px;box-shadow:0 0 46px {accent}55;display:flex;flex-direction:column;align-items:center;justify-content:center;padding:0 18px;text-align:center;">
        <div style="font-family:JBMono,monospace;font-size:19px;color:{accent};letter-spacing:0.12em;margin-bottom:10px;">CORE</div>
        <div style="font-weight:800;font-size:32px;color:#fff;line-height:1.15;">{hub}</div>
      </div>
      <div class="dbox" style="left:732px;top:752px;width:276px;height:200px;display:flex;flex-direction:column;align-items:center;justify-content:center;padding:0 16px;text-align:center;">
        <div style="font-family:JBMono,monospace;font-size:18px;color:#94A3B8;margin-bottom:8px;">STEP B</div>
        <div style="font-weight:800;font-size:23px;color:#fff;line-height:1.22;">{b2}</div>
      </div>
      <div class="dbox" style="left:120px;top:1098px;width:840px;height:96px;border-color:{accent};display:flex;align-items:center;justify-content:center;padding:0 30px;text-align:center;">
        <span style="font-family:JBMono,monospace;font-size:23px;color:#fff;">{subtext or hub}</span>
      </div>
    </div>"""


DOMAIN_SHORT = {
    "artificial intelligence & generative ai": "AI & GENAI",
    "database management & sql": "DATABASES & SQL",
    "software engineering": "SOFTWARE ENG",
    "data engineering": "DATA ENGINEERING",
    "data science & machine learning": "DATA SCIENCE & ML",
    "microsoft fabric": "MICROSOFT FABRIC",
    "databricks": "DATABRICKS",
    "cloud computing & distributed systems": "CLOUD & SYSTEMS",
    "data architecture & analytics": "DATA ARCHITECTURE",
    "emerging technology concepts": "EMERGING TECH",
}


def build_tech_hybrid_project(timeline: dict, project_dir: Path, cfg: dict | None = None) -> Path:
    """Build pure dark-grid 1080x1920 30fps explainer composition (zero 3D toon mascot)."""
    project_dir.mkdir(parents=True, exist_ok=True)
    fonts_dst = project_dir / "fonts"
    fonts_dst.mkdir(parents=True, exist_ok=True)
    for fn in ("poppins-400.woff2", "poppins-600.woff2", "poppins-800.woff2", "space-grotesk-700.woff2", "jbmono-800.woff2"):
        src = ASSETS_DIR / "fonts" / fn
        if src.is_file():
            shutil.copy2(src, fonts_dst / fn)

    scenes = timeline.get("scenes", [])
    raw_dom = str(timeline.get("domain") or timeline.get("category") or "TECHNOLOGY").strip()
    domain_label = DOMAIN_SHORT.get(raw_dom.lower(), raw_dom.upper()[:22])

    middle = [s for i, s in enumerate(scenes) if i > 0 and s.get("template") != "cta_outro"][:4]
    recap_rows = [
        {
            "left": _clean_label(ms.get("eyebrow") or f"Point {ri + 1}", 18).title(),
            "right": _clean_label(ms.get("headline") or ms.get("eyebrow") or "Detail", 22),
            "color": ACCENT_CYCLE[ri % len(ACCENT_CYCLE)],
        }
        for ri, ms in enumerate(middle)
    ]

    render_scenes = []
    diag_html_parts = []
    prev_accent = ""
    color_idx = 0
    for idx, sc in enumerate(scenes):
        tpl = sc.get("template", "fact_card")
        accent = ACCENT_CYCLE[color_idx % len(ACCENT_CYCLE)]
        if accent == prev_accent:
            color_idx += 1
            accent = ACCENT_CYCLE[color_idx % len(ACCENT_CYCLE)]
        prev_accent = accent
        color_idx += 1
        if idx == 0:
            accent = "#FACC15"
        elif tpl == "cta_outro":
            accent = "#2DD4BF"

        pill_txt = "RECAP" if tpl == "cta_outro" else str(sc.get("eyebrow") or f"STEP {idx + 1}").upper()[:24]
        render_scenes.append({
            "id": sc.get("id", idx + 1),
            "tpl": tpl,
            "pill": pill_txt,
            "accent": accent,
            "start": float(sc.get("start", sc.get("scene_start", 0.0))),
            "end": float(sc.get("end", sc.get("scene_end", 0.0))),
        })
        diag_html_parts.append(_build_diagram_html(sc, idx, accent, recap_rows, domain_label))

    chunks = _build_chunks(timeline, words_per_chunk=4)
    data = {
        "total_dur": float(timeline["total_duration"]),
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
<title>{esc(str(timeline.get("title", "Tech Explainer")))}</title>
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
      radial-gradient(ellipse 85% 55% at 50% 42%, rgba(99,102,241,0.10) 0%, rgba(12,11,25,0) 70%),
      linear-gradient(rgba(148,163,184,0.075) 1.5px, transparent 1.5px),
      linear-gradient(90deg, rgba(148,163,184,0.075) 1.5px, transparent 1.5px),
      #0C0B19;
    background-size: 100% 100%, 54px 54px, 54px 54px, 100% 100%;
  }}
  #top-chrome {{ position: absolute; left: 78px; right: 78px; top: 205px; z-index: 20; }}
  #hdr-row {{ display: flex; justify-content: space-between; font-family: "JBMono", monospace; font-weight: 800; font-size: 20px; letter-spacing: 0.22em; color: rgba(245,238,224,0.86); margin-bottom: 14px; }}
  #seg-rail {{ display: flex; gap: 10px; width: 100%; height: 6px; margin-bottom: 22px; }}
  .seg {{ flex: 1; height: 100%; border-radius: 4px; background: rgba(255,255,255,0.18); overflow: hidden; }}
  .seg-fill {{ width: 0%; height: 100%; border-radius: 4px; background: #F4EFE6; }}
  #section-pill {{ display: inline-flex; align-items: center; gap: 12px; padding: 9px 24px; border-radius: 999px; border: 2px solid #818CF8; background: rgba(12,11,25,0.82); font-family: "JBMono", monospace; font-weight: 800; font-size: 20px; letter-spacing: 0.14em; color: #818CF8; }}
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
{vc_css()}
</style>
</head>
<body>
<div id="stage">
  <div id="world-grid"></div>
  <div id="top-chrome">
    <div id="hdr-row"><span>{esc(domain_label)}</span><span>TECH EXPLAINER</span></div>
    <div id="seg-rail"></div>
    <div id="section-pill"><span id="pill-dot"></span><span id="pill-txt"></span></div>
  </div>
  <div id="diagram-stage">{''.join(diag_html_parts)}</div>
  <div id="sub-wrap"><div id="sub-line"></div></div>
  <div id="end-fade"></div>
</div>
<script>
const D = {data_json};
window.DUR = D.total_dur;
window.READY = false;

const segRail = document.getElementById("seg-rail");
const segFills = D.scenes.map(() => {{
  const s = document.createElement("div"); s.className = "seg";
  const f = document.createElement("div"); f.className = "seg-fill";
  s.appendChild(f); segRail.appendChild(s); return f;
}});

const c01 = (v) => (v < 0 ? 0 : v > 1 ? 1 : v);
const eo = (v) => 1 - Math.pow(1 - c01(v), 3);
const pillEl = document.getElementById("section-pill");
const pillDot = document.getElementById("pill-dot");
const pillTxt = document.getElementById("pill-txt");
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

  for (const el of document.querySelectorAll(".card-screen")) el.style.opacity = "0";
  const active = document.getElementById("diag-" + sc.id);
  if (active) {{
    active.style.opacity = "1";
    const ip = eo(lt / 0.30);
    active.style.transform = `translate3d(0, ${{(1 - ip) * 24}}px, 0)`;
  }}
  document.querySelectorAll(`.hook-orb1[data-sid="${{sc.id}}"]`).forEach(el => {{
    const p = (lt * 0.65) % 1;
    el.setAttribute("cx", (170 + 288 * p).toFixed(1));
    el.setAttribute("cy", (209 - 89 * p).toFixed(1));
  }});
  document.querySelectorAll(`.hook-orb2[data-sid="${{sc.id}}"]`).forEach(el => {{
    const p = (lt * 0.65 + 0.5) % 1;
    el.setAttribute("cx", (458 + 288 * p).toFixed(1));
    el.setAttribute("cy", (298 - 89 * p).toFixed(1));
  }});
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

  if (typeof window.vcAnimate === "function") window.vcAnimate(sc.id, lt, sd);

  const ch = D.chunks.find(c => t >= c.start && t <= c.end);
  subLine.innerHTML = ch ? ch.words.map(w => `<span class="${{t >= w.start ? 'sw-on' : 'sw-off'}}">${{w.word}}</span>`).join(" ") : "";
  const tf = D.total_dur - 0.65;
  endFade.style.opacity = t > tf ? c01((t - tf) / 0.6).toFixed(3) : "0";
}};
{vc_animate_js()}
window.renderAt = window.render;
document.fonts.ready.then(() => {{ window.render(0); window.READY = true; }});
</script>
</body>
</html>
"""
    out = project_dir / "index.html"
    out.write_text(html, encoding="utf-8")
    print(f"Pure dark-grid tech explainer written: {out} ({float(timeline['total_duration']):.2f}s, {len(scenes)} scenes)")
    return out
