"""Shared script-driven visual explainer components for ALL 8 video styles.

Supports structured `scene["visual"]` specs so visuals ACTUALLY match the narration:
  - code_block       Syntax-highlighted SQL / Python / YAML / JSON / Bash snippet with
                     line-by-line beat-synced highlight + status badge
  - pipeline_flow    2-5 labeled architecture nodes + animated traveling data packet
  - decision_matrix  2-3 column comparison table with check/warn/good cells lighting up by row
  - layer_stack      Stacked architecture layers (e.g., Bronze/Silver/Gold or App -> Lake)
  - metric_bars      Comparative horizontal bar chart with animated fills
  - split_compare    Genuine A vs B cards with bullet spec chips
  - recap_table      Color-coded key-takeaway summary rows + natural brand-free CTA pill

Themed purely via CSS variables (`--vc-*`) so every style (halftone-dossier, blueprint,
swiss-motion, vintage-collage, whiteboard, dark-documentary, tech-hybrid-reel, neon-glass)
keeps its distinctive aesthetic while displaying crystal-clear technical visuals.
"""

from __future__ import annotations

import html as html_mod
import re

ALLOWED_VISUAL_TYPES = {
    "code_block",
    "pipeline_flow",
    "decision_matrix",
    "layer_stack",
    "metric_bars",
    "split_compare",
    "recap_table",
}

SQL_KEYWORDS = {
    "SELECT", "FROM", "WHERE", "WITH", "AS", "JOIN", "INNER", "LEFT", "RIGHT", "ON", "GROUP",
    "BY", "ORDER", "HAVING", "CREATE", "TABLE", "INDEX", "INSERT", "INTO", "VALUES", "UPDATE",
    "SET", "DELETE", "DROP", "ALTER", "UNION", "ALL", "DISTINCT", "LIMIT", "TOP", "CASE",
    "WHEN", "THEN", "ELSE", "END", "AND", "OR", "NOT", "IN", "EXISTS", "OVER", "PARTITION",
    "RECURSIVE", "TEMP", "TEMPORARY", "VIEW", "EXPLAIN", "ANALYZE", "COUNT", "SUM", "AVG",
    "MAX", "MIN",
}
PY_KEYWORDS = {
    "def", "return", "import", "from", "class", "for", "in", "if", "else", "elif", "with",
    "as", "try", "except", "async", "await", "True", "False", "None", "and", "or", "not",
}

VC_TECH_STAMPS = {
    "code_block": "CODE",
    "pipeline_flow": "FLOW",
    "decision_matrix": "MATRIX",
    "layer_stack": "STACK",
    "metric_bars": "METRIC",
    "split_compare": "COMPARE",
    "recap_table": "RECAP",
}


def _esc(val: object) -> str:
    return html_mod.escape(str(val if val is not None else ""))


def _highlight_code_line(text: str, language: str = "sql") -> str:
    """Lightweight offline syntax highlighter (no external JS/CDN required)."""
    raw = str(text or "")
    stripped = raw.lstrip()
    if stripped.startswith("--") or stripped.startswith("#"):
        return f'<span class="vc-tok-com">{_esc(raw)}</span>'

    lang = (language or "sql").lower()
    # Split preserving strings, #temp identifiers, words, and punctuation
    tokens = re.findall(r"'[^']*'|\"[^\"]*\"|#[A-Za-z_][A-Za-z0-9_]*|[A-Za-z_][A-Za-z0-9_]*|\d+|\s+|.", raw)
    out: list[str] = []
    for tok in tokens:
        if not tok:
            continue
        if (tok.startswith("'") and tok.endswith("'")) or (tok.startswith('"') and tok.endswith('"')):
            out.append(f'<span class="vc-tok-str">{_esc(tok)}</span>')
        elif tok.startswith("#") and len(tok) > 1:
            out.append(f'<span class="vc-tok-id">{_esc(tok)}</span>')
        elif tok.isdigit():
            out.append(f'<span class="vc-tok-num">{_esc(tok)}</span>')
        elif lang in ("sql", "tsql", "postgres", "spark") and tok.upper() in SQL_KEYWORDS:
            out.append(f'<span class="vc-tok-kw">{_esc(tok)}</span>')
        elif lang in ("python", "py") and tok in PY_KEYWORDS:
            out.append(f'<span class="vc-tok-kw">{_esc(tok)}</span>')
        else:
            out.append(_esc(tok))
    return "".join(out)


def _tone_cls(tone: str | None) -> str:
    t = str(tone or "info").lower()
    if t in ("warn", "warning", "bad", "error", "red"):
        return "vc-tone-warn"
    if t in ("good", "ok", "pass", "success", "green"):
        return "vc-tone-good"
    if t in ("accent", "primary", "highlight"):
        return "vc-tone-accent"
    if t in ("muted", "neutral", "gray"):
        return "vc-tone-muted"
    return "vc-tone-info"


def vc_css() -> str:
    """Shared CSS for all script-driven visual components (styled via --vc-* vars)."""
    return """
/* --- Shared Script-Driven Visual Components (vc-*) --- */
.vc-wrap {
  position: relative;
  width: 100%;
  box-sizing: border-box;
  font-family: var(--vc-font-sans, 'Poppins', sans-serif);
  color: var(--vc-ink, #EEF2F6);
}
.vc-panel {
  background: var(--vc-surface, rgba(19, 19, 38, 0.94));
  border: var(--vc-border-w, 3px) solid var(--vc-border, #38BDF8);
  border-radius: var(--vc-radius, 18px);
  box-shadow: var(--vc-shadow, 0 14px 40px rgba(0, 0, 0, 0.35));
  overflow: hidden;
  width: 100%;
  box-sizing: border-box;
}
.vc-code-win {
  background: var(--vc-code-bg, #0B1020);
  border: var(--vc-border-w, 3px) solid var(--vc-border, #38BDF8);
  border-radius: var(--vc-radius, 18px);
  box-shadow: var(--vc-shadow, 0 16px 46px rgba(0, 0, 0, 0.42));
  overflow: hidden;
  width: 100%;
  box-sizing: border-box;
}
.vc-code-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 16px 22px;
  background: rgba(255, 255, 255, 0.05);
  border-bottom: 2px solid rgba(255, 255, 255, 0.10);
}
.vc-dots { display: flex; gap: 9px; align-items: center; }
.vc-dot { width: 13px; height: 13px; border-radius: 50%; opacity: 0.9; }
.vc-code-lang {
  font-family: var(--vc-font-mono, 'JBMono', monospace);
  font-size: 20px;
  letter-spacing: 0.10em;
  color: #94A3B8;
  text-transform: uppercase;
}
.vc-code-body {
  padding: 22px 18px 24px;
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.vc-code-line {
  display: flex;
  align-items: flex-start;
  gap: 14px;
  padding: 10px 14px;
  border-radius: 10px;
  border-left: 5px solid transparent;
  font-family: var(--vc-font-mono, 'JBMono', monospace);
  font-size: 25px;
  line-height: 1.32;
  color: var(--vc-code-ink, #E2E8F0);
  white-space: pre-wrap;
  word-break: break-word;
  transition: none;
  opacity: 0.45;
}
.vc-code-line.is-lit { opacity: 1; }
.vc-code-line.role-highlight.is-lit {
  background: rgba(56, 189, 248, 0.15);
  border-left-color: #38BDF8;
}
.vc-code-line.role-warn.is-lit {
  background: rgba(244, 63, 94, 0.19);
  border-left-color: #FB7185;
}
.vc-code-line.role-good.is-lit {
  background: rgba(52, 211, 153, 0.16);
  border-left-color: #34D399;
}
.vc-ln {
  min-width: 28px;
  color: rgba(148, 163, 184, 0.55);
  font-size: 20px;
  text-align: right;
  user-select: none;
  padding-top: 2px;
}
.vc-code-text { flex: 1; }
.vc-line-note {
  font-family: var(--vc-font-mono, 'JBMono', monospace);
  font-size: 17px;
  padding: 4px 10px;
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.10);
  color: #FDE68A;
  white-space: nowrap;
  align-self: center;
}
.vc-tok-kw { color: #60A5FA; font-weight: 800; }
.vc-tok-str { color: #86EFAC; }
.vc-tok-num { color: #FBBF24; }
.vc-tok-com { color: #94A3B8; font-style: italic; }
.vc-tok-id { color: #F472B6; font-weight: 800; }

.vc-badge {
  margin-top: 18px;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 12px;
  width: 100%;
  box-sizing: border-box;
  padding: 16px 24px;
  border-radius: var(--vc-radius, 14px);
  border: 3px solid currentColor;
  font-family: var(--vc-font-mono, 'JBMono', monospace);
  font-size: 23px;
  font-weight: 800;
  letter-spacing: 0.06em;
  text-transform: uppercase;
  text-align: center;
  opacity: 0;
}
.vc-tone-warn { color: #BE123C; background: #FFE4E9; border-color: #E11D48; }
.vc-tone-good { color: #047857; background: #E1F8EE; border-color: #059669; }
.vc-tone-info { color: #1D4ED8; background: #E3EEFF; border-color: #2563EB; }
.vc-tone-accent { color: var(--vc-accent, #1D4ED8); background: #EDF2FF; border-color: var(--vc-accent, #2563EB); }
.vc-tone-muted { color: #334155; background: #E2E8F0; border-color: #64748B; }

/* Dark background overrides for legible pill tones */
.vc-dark .vc-tone-warn { color: #FDA4AF; background: #2D141F; border-color: #FB7185; }
.vc-dark .vc-tone-good { color: #6EE7B7; background: #0D2D22; border-color: #34D399; }
.vc-dark .vc-tone-info { color: #93C5FD; background: #122444; border-color: #60A5FA; }
.vc-dark .vc-tone-accent { color: var(--vc-accent, #38BDF8); background: #14223B; border-color: var(--vc-accent, #38BDF8); }
.vc-dark .vc-tone-muted { color: #CBD5E1; background: #1E293B; border-color: #64748B; }

/* Pipeline flow */
.vc-flow-box {
  position: relative;
  display: flex;
  flex-direction: column;
  gap: 18px;
  padding: 26px 24px;
}
.vc-flow-node {
  position: relative;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  padding: 20px 24px;
  border-radius: calc(var(--vc-radius, 16px) * 0.85);
  border: 3px solid var(--vc-border-soft, rgba(148,163,184,0.4));
  background: var(--vc-node-bg, var(--vc-surface, #fff));
  box-sizing: border-box;
  opacity: 0.36;
}
.vc-flow-node.is-lit { opacity: 1; }
.vc-flow-node.is-active {
  border-color: var(--vc-accent, #2563EB);
  box-shadow: 0 0 0 4px rgba(56, 189, 248, 0.22);
}
.vc-flow-idx {
  width: 44px; height: 44px; min-width: 44px;
  border-radius: 50%;
  display: flex; align-items: center; justify-content: center;
  font-family: var(--vc-font-mono, 'JBMono', monospace);
  font-size: 22px; font-weight: 800;
  background: var(--vc-accent, #2563EB);
  color: var(--vc-accent-ink, #FFFFFF);
}
.vc-flow-node.vc-tone-warn .vc-flow-idx { background: #E11D48; color: #fff; }
.vc-flow-node.vc-tone-good .vc-flow-idx { background: #059669; color: #fff; }
.vc-flow-txt { flex: 1; min-width: 0; }
.vc-flow-lbl {
  font-size: 29px; font-weight: 800; color: var(--vc-ink, #14213D); line-height: 1.15;
}
.vc-flow-sub {
  margin-top: 4px; font-size: 21px; color: var(--vc-muted, #475569);
  font-family: var(--vc-font-mono, 'JBMono', monospace); line-height: 1.25;
}
.vc-flow-tag {
  padding: 6px 12px; border-radius: 999px;
  font-family: var(--vc-font-mono, 'JBMono', monospace); font-size: 17px; font-weight: 800;
  text-transform: uppercase; letter-spacing: 0.06em;
  border: 2px solid currentColor; white-space: nowrap;
}
.vc-flow-arrow {
  text-align: center;
  font-size: 28px; font-weight: 800; line-height: 0.7;
  color: var(--vc-accent, #2563EB);
  margin: -10px 0;
}

/* Decision Matrix / Table */
.vc-matrix {
  width: 100%;
  border-collapse: collapse;
  table-layout: fixed;
}
.vc-matrix th {
  padding: 18px 10px;
  font-family: var(--vc-font-mono, 'JBMono', monospace);
  font-size: 21px; font-weight: 800;
  text-transform: uppercase;
  letter-spacing: 0.05em;
  border-bottom: 3px solid var(--vc-border, #14213D);
  background: var(--vc-th-bg, rgba(37, 99, 235, 0.12));
  color: var(--vc-ink, #14213D);
  text-align: center;
}
.vc-matrix th:first-child { text-align: left; padding-left: 20px; width: 28%; }
.vc-matrix tr.vc-mrow {
  border-bottom: 2px solid var(--vc-border-soft, rgba(148,163,184,0.28));
  opacity: 0.25;
}
.vc-matrix tr.vc-mrow:last-child { border-bottom: none; }
.vc-matrix tr.vc-mrow.is-lit { opacity: 1; }
.vc-matrix tr.vc-mrow.is-active { background: rgba(56, 189, 248, 0.12); }
.vc-matrix td {
  padding: 18px 8px;
  font-size: 22px; font-weight: 700;
  text-align: center;
  color: var(--vc-ink, #14213D);
  line-height: 1.2;
}
.vc-matrix td:first-child {
  text-align: left; padding-left: 20px;
  font-family: var(--vc-font-mono, 'JBMono', monospace);
  font-size: 20px; font-weight: 800;
  color: var(--vc-muted, #475569);
}
.vc-cell-pill {
  display: inline-block;
  padding: 7px 10px;
  border-radius: 10px;
  border: 2px solid currentColor;
  font-size: 19px; font-weight: 800;
  line-height: 1.15;
}

/* Layer Stack */
.vc-stack-box {
  padding: 26px 24px;
  display: flex;
  flex-direction: column;
  gap: 14px;
}
.vc-layer {
  padding: 22px 26px;
  border-radius: calc(var(--vc-radius, 16px) * 0.85);
  border: 3px solid var(--vc-border-soft, rgba(148,163,184,0.35));
  background: var(--vc-node-bg, var(--vc-surface, #fff));
  display: flex; align-items: center; justify-content: space-between; gap: 16px;
  opacity: 0.28;
}
.vc-layer.is-lit { opacity: 1; }
.vc-layer.is-active { border-color: var(--vc-accent, #2563EB); }
.vc-layer-lvl {
  font-family: var(--vc-font-mono, 'JBMono', monospace);
  font-size: 19px; font-weight: 800; padding: 6px 12px; border-radius: 8px;
  border: 2px solid currentColor;
}
.vc-layer-lbl { font-size: 29px; font-weight: 800; color: var(--vc-ink, #14213D); }
.vc-layer-sub { font-size: 20px; color: var(--vc-muted, #475569); font-family: var(--vc-font-mono, 'JBMono', monospace); margin-top: 3px; }

/* Metric Bars */
.vc-bars-box { padding: 26px 26px; display: flex; flex-direction: column; gap: 24px; }
.vc-bar-item { display: flex; flex-direction: column; gap: 9px; }
.vc-bar-top { display: flex; justify-content: space-between; align-items: baseline; gap: 14px; }
.vc-bar-lbl { font-size: 25px; font-weight: 800; color: var(--vc-ink, #14213D); }
.vc-bar-val { font-family: var(--vc-font-mono, 'JBMono', monospace); font-size: 22px; font-weight: 800; }
.vc-bar-track {
  width: 100%; height: 28px; border-radius: 999px;
  background: rgba(148, 163, 184, 0.22);
  overflow: hidden;
  border: 2px solid var(--vc-border-soft, rgba(148,163,184,0.35));
}
.vc-bar-fill { height: 100%; width: 0%; border-radius: 999px; }
.vc-bar-fill.vc-tone-warn { background: #E11D48; border: none; }
.vc-bar-fill.vc-tone-good { background: #10B981; border: none; }
.vc-bar-fill.vc-tone-info { background: #2563EB; border: none; }
.vc-bar-fill.vc-tone-accent { background: var(--vc-accent, #2563EB); border: none; }

/* Split Compare (Genuine A vs B with spec items) */
.vc-split {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 20px;
  width: 100%;
  box-sizing: border-box;
}
.vc-split-card {
  background: var(--vc-surface, rgba(19, 19, 38, 0.95));
  border: var(--vc-border-w, 3px) solid var(--vc-border, #38BDF8);
  border-radius: var(--vc-radius, 18px);
  box-shadow: var(--vc-shadow, 0 10px 28px rgba(0, 0, 0, 0.22));
  padding: 24px 20px;
  display: flex; flex-direction: column; gap: 14px;
  box-sizing: border-box;
}
.vc-split-card.side-a { border-color: #E11D48; }
.vc-split-card.side-b { border-color: var(--vc-accent, #059669); }
.vc-split-tag {
  font-family: var(--vc-font-mono, 'JBMono', monospace);
  font-size: 18px; font-weight: 800; letter-spacing: 0.10em;
  text-transform: uppercase;
  padding: 5px 11px; border-radius: 999px; align-self: flex-start;
  border: 2px solid currentColor;
}
.vc-split-title {
  font-size: 32px; font-weight: 800; line-height: 1.15;
  color: var(--vc-ink, #14213D);
}
.vc-split-item {
  font-size: 22px; font-weight: 600; line-height: 1.25;
  padding: 10px 12px; border-radius: 10px;
  background: rgba(148, 163, 184, 0.12);
  color: var(--vc-ink, #14213D);
  opacity: 0.3;
}
.vc-split-item.is-lit { opacity: 1; }

/* Recap Table */
.vc-recap { display: flex; flex-direction: column; gap: 14px; width: 100%; }
.vc-recap-row {
  display: flex; align-items: center; gap: 14px;
  opacity: 0.25;
}
.vc-recap-row.is-lit { opacity: 1; }
.vc-recap-left {
  flex: 0.95; padding: 18px 20px; border-radius: 14px;
  background: var(--vc-surface, #fff);
  border: 3px solid var(--vc-border, #14213D);
  font-family: var(--vc-font-mono, 'JBMono', monospace);
  font-size: 23px; font-weight: 800;
  color: var(--vc-ink, #14213D);
  display: flex; align-items: center; gap: 12px;
}
.vc-recap-arrow { font-size: 30px; font-weight: 800; color: var(--vc-accent, #2563EB); }
.vc-recap-right {
  flex: 1.25; padding: 18px 20px; border-radius: 14px;
  border: 3px solid currentColor;
  font-size: 24px; font-weight: 800; text-align: center;
  line-height: 1.2;
}
.vc-cta-pill {
  margin-top: 20px;
  width: 100%; box-sizing: border-box;
  padding: 18px 24px;
  border-radius: 999px;
  border: 3px solid var(--vc-accent, #2563EB);
  background: var(--vc-accent, #2563EB);
  color: var(--vc-accent-ink, #FFFFFF);
  font-family: var(--vc-font-mono, 'JBMono', monospace);
  font-size: 22px; font-weight: 800; letter-spacing: 0.04em;
  text-align: center;
}
"""


def vc_animate_js() -> str:
    """Deterministic beat-synced animator `window.vcAnimate(sid, st, scDur)`."""
    return """
window.vcAnimate = function(sid, st, scDur) {
  const root = document.getElementById('vc-' + sid);
  if (!root) return;
  const dur = Math.max(1.5, scDur || 5.0);
  const prog = Math.max(0, Math.min(1, st / dur));
  const vtype = root.getAttribute('data-vtype') || '';

  const badge = root.querySelector('.vc-badge');
  if (badge) {
    const bp = Math.max(0, Math.min(1, (prog - 0.34) / 0.14));
    badge.style.opacity = bp.toFixed(3);
    badge.style.transform = `translateY(${((1 - bp) * 14).toFixed(1)}px) scale(${(0.95 + 0.05 * bp).toFixed(3)})`;
  }

  if (vtype === 'code_block') {
    const lines = root.querySelectorAll('.vc-code-line');
    const n = Math.max(1, lines.length);
    const activeIdx = Math.min(n - 1, Math.floor(Math.max(0, prog) / 0.78 * n));
    lines.forEach((el, i) => {
      const lit = i <= activeIdx || prog >= 0.75;
      el.classList.toggle('is-lit', lit);
      const bump = (i === activeIdx && prog < 0.85) ? 6 : 0;
      el.style.transform = `translateX(${bump}px)`;
    });
  } else if (vtype === 'pipeline_flow') {
    const nodes = root.querySelectorAll('.vc-flow-node');
    const n = Math.max(1, nodes.length);
    const activeIdx = Math.min(n - 1, Math.floor(prog / 0.76 * n));
    nodes.forEach((el, i) => {
      el.classList.toggle('is-lit', i <= activeIdx || prog >= 0.74);
      el.classList.toggle('is-active', i === activeIdx);
      const lift = i === activeIdx ? -3 : 0;
      el.style.transform = `translateY(${lift}px) scale(${i === activeIdx ? '1.015' : '1'})`;
    });
  } else if (vtype === 'decision_matrix') {
    const rows = root.querySelectorAll('.vc-mrow');
    const n = Math.max(1, rows.length);
    const activeIdx = Math.min(n - 1, Math.floor(prog / 0.74 * n));
    rows.forEach((el, i) => {
      el.classList.toggle('is-lit', i <= activeIdx || prog >= 0.72);
      el.classList.toggle('is-active', i === activeIdx);
    });
  } else if (vtype === 'layer_stack') {
    const layers = root.querySelectorAll('.vc-layer');
    const n = Math.max(1, layers.length);
    const activeIdx = Math.min(n - 1, Math.floor(prog / 0.74 * n));
    layers.forEach((el, i) => {
      const lit = i <= activeIdx || prog >= 0.72;
      el.classList.toggle('is-lit', lit);
      el.classList.toggle('is-active', i === activeIdx);
      el.style.transform = `translateX(${lit ? 0 : 24}px)`;
    });
  } else if (vtype === 'metric_bars') {
    const fills = root.querySelectorAll('.vc-bar-fill');
    fills.forEach((el, i) => {
      const target = parseFloat(el.getAttribute('data-pct') || '50');
      const start = 0.08 + i * 0.14;
      const bp = Math.max(0, Math.min(1, (prog - start) / 0.32));
      const eased = 1 - Math.pow(1 - bp, 3);
      el.style.width = `${(target * eased).toFixed(1)}%`;
    });
  } else if (vtype === 'split_compare') {
    const items = root.querySelectorAll('.vc-split-item');
    const n = Math.max(1, items.length);
    const activeIdx = Math.min(n - 1, Math.floor(prog / 0.72 * n));
    items.forEach((el, i) => {
      el.classList.toggle('is-lit', i <= activeIdx || prog >= 0.70);
    });
  } else if (vtype === 'recap_table') {
    const rows = root.querySelectorAll('.vc-recap-row');
    const n = Math.max(1, rows.length);
    const activeIdx = Math.min(n - 1, Math.floor(prog / 0.65 * n));
    rows.forEach((el, i) => {
      const lit = i <= activeIdx || prog >= 0.62;
      el.classList.toggle('is-lit', lit);
      el.style.transform = `translateX(${lit ? 0 : -16}px)`;
    });
    const cta = root.querySelector('.vc-cta-pill');
    if (cta) {
      const cp = Math.max(0, Math.min(1, (prog - 0.38) / 0.22));
      cta.style.opacity = cp.toFixed(3);
      cta.style.transform = `scale(${(0.94 + 0.06 * cp).toFixed(3)})`;
    }
  }
};
"""


def has_visual_spec(scene: dict) -> bool:
    vis = scene.get("visual")
    return isinstance(vis, dict) and vis.get("type") in ALLOWED_VISUAL_TYPES


def render_visual_html(scene: dict, dark_surface: bool = False) -> str:
    """Return HTML for `scene['visual']` (or empty string if scene has no structured visual)."""
    vis = scene.get("visual")
    if not isinstance(vis, dict):
        return ""
    vtype = str(vis.get("type", "")).strip()
    if vtype not in ALLOWED_VISUAL_TYPES:
        return ""

    sid = scene.get("id", 1)
    mode_cls = "vc-wrap vc-dark" if dark_surface else "vc-wrap"
    badge_txt = str(vis.get("badge") or "").strip()
    badge_tone = _tone_cls(vis.get("badge_tone") or "info")
    badge_html = f'<div class="vc-badge {badge_tone}">{_esc(badge_txt)}</div>' if badge_txt else ""

    inner = ""
    if vtype == "code_block":
        lang = str(vis.get("language") or "sql").upper()
        lines = vis.get("lines") or []
        l_html: list[str] = []
        for idx, ln in enumerate(lines[:8], start=1):
            if isinstance(ln, str):
                txt, role, note = ln, "normal", ""
            else:
                txt = str(ln.get("text", ""))
                role = str(ln.get("role", "normal")).lower()
                note = str(ln.get("note", "")).strip()
            note_html = f'<span class="vc-line-note">{_esc(note)}</span>' if note else ""
            l_html.append(
                f'<div class="vc-code-line role-{_esc(role)}">'
                f'<span class="vc-ln">{idx}</span>'
                f'<span class="vc-code-text">{_highlight_code_line(txt, lang)}</span>'
                f'{note_html}</div>'
            )
        title = _esc(vis.get("title") or f"QUERY.{lang.lower()}")
        inner = (
            f'<div class="vc-code-wrap"><div class="vc-code-win">'
            f'<div class="vc-code-bar">'
            f'<div class="vc-dots"><span class="vc-dot" style="background:#FB7185"></span>'
            f'<span class="vc-dot" style="background:#FBBF24"></span>'
            f'<span class="vc-dot" style="background:#34D399"></span></div>'
            f'<span class="vc-code-lang">{title} · {lang}</span></div>'
            f'<div class="vc-code-body">{"".join(l_html)}</div></div>{badge_html}</div>'
        )

    elif vtype == "pipeline_flow":
        nodes = vis.get("nodes") or []
        parts: list[str] = []
        for ni, nd in enumerate(nodes[:5]):
            lbl = _esc(nd.get("label", f"Step {ni + 1}"))
            sub = _esc(nd.get("sub", ""))
            tone = _tone_cls(nd.get("tone") or "accent")
            tag = str(nd.get("tag") or "").strip()
            tag_html = f'<span class="vc-flow-tag {tone}">{_esc(tag)}</span>' if tag else ""
            parts.append(
                f'<div class="vc-flow-node {tone}">'
                f'<div class="vc-flow-idx">{ni + 1}</div>'
                f'<div class="vc-flow-txt"><div class="vc-flow-lbl">{lbl}</div>'
                f'{f"<div class=\"vc-flow-sub\">{sub}</div>" if sub else ""}</div>'
                f'{tag_html}</div>'
            )
            if ni < len(nodes[:5]) - 1:
                parts.append('<div class="vc-flow-arrow">↓</div>')
        inner = f'<div class="vc-panel vc-flow-box">{"".join(parts)}</div>{badge_html}'

    elif vtype == "decision_matrix":
        cols = vis.get("columns") or ["A", "B"]
        rows = vis.get("rows") or []
        th_html = '<th>Check</th>' + "".join(f'<th>{_esc(c)}</th>' for c in cols[:3])
        r_html: list[str] = []
        for rw in rows[:5]:
            metric = _esc(rw.get("metric", ""))
            vals = rw.get("values") or []
            tones = rw.get("tones") or []
            tds = [f'<td>{metric}</td>']
            for ci in range(len(cols[:3])):
                v = _esc(vals[ci]) if ci < len(vals) else "—"
                t_cls = _tone_cls(tones[ci] if ci < len(tones) else "info")
                tds.append(f'<td><span class="vc-cell-pill {t_cls}">{v}</span></td>')
            r_html.append(f'<tr class="vc-mrow">{"".join(tds)}</tr>')
        inner = f'<div class="vc-panel"><table class="vc-matrix"><thead><tr>{th_html}</tr></thead><tbody>{"".join(r_html)}</tbody></table></div>{badge_html}'

    elif vtype == "layer_stack":
        layers = vis.get("layers") or []
        parts = []
        for li, ly in enumerate(layers[:4], start=1):
            tone = _tone_cls(ly.get("tone") or "accent")
            sub = _esc(ly.get("sub", ""))
            parts.append(
                f'<div class="vc-layer {tone}">'
                f'<div><div class="vc-layer-lbl">{_esc(ly.get("label", ""))}</div>'
                f'{f"<div class=\"vc-layer-sub\">{sub}</div>" if sub else ""}</div>'
                f'<div class="vc-layer-lvl {tone}">L{li}</div></div>'
            )
        inner = f'<div class="vc-panel vc-stack-box">{"".join(parts)}</div>{badge_html}'

    elif vtype == "metric_bars":
        bars = vis.get("bars") or []
        parts = []
        for b in bars[:4]:
            pct = max(5, min(100, int(float(b.get("pct", 50)))))
            tone = _tone_cls(b.get("tone") or "accent")
            parts.append(
                f'<div class="vc-bar-item">'
                f'<div class="vc-bar-top"><span class="vc-bar-lbl">{_esc(b.get("label", ""))}</span>'
                f'<span class="vc-bar-val {tone}" style="border:none;background:none;padding:0;">{_esc(b.get("val", f"{pct}%"))}</span></div>'
                f'<div class="vc-bar-track"><div class="vc-bar-fill {tone}" data-pct="{pct}"></div></div></div>'
            )
        inner = f'<div class="vc-panel vc-bars-box">{"".join(parts)}</div>{badge_html}'

    elif vtype == "split_compare":
        left = vis.get("left") or {}
        right = vis.get("right") or {}
        def _side(data: dict, cls: str, tone: str) -> str:
            items = "".join(f'<div class="vc-split-item">{_esc(it)}</div>' for it in (data.get("items") or [])[:4])
            tag = _esc(data.get("tag") or "")
            return (
                f'<div class="vc-split-card {cls}">'
                f'{f"<div class=\"vc-split-tag {tone}\">{tag}</div>" if tag else ""}'
                f'<div class="vc-split-title">{_esc(data.get("title", ""))}</div>'
                f'{items}</div>'
            )
        inner = f'<div class="vc-split">{_side(left, "side-a", "vc-tone-warn")}{_side(right, "side-b", "vc-tone-good")}</div>{badge_html}'

    elif vtype == "recap_table":
        rows = vis.get("rows") or []
        parts = []
        for ri, r in enumerate(rows[:4], start=1):
            t_cls = _tone_cls(r.get("tone") or ["info", "accent", "good", "warn"][(ri - 1) % 4])
            parts.append(
                f'<div class="vc-recap-row">'
                f'<div class="vc-recap-left"><span style="opacity:0.6">{ri}</span><span>{_esc(r.get("left", ""))}</span></div>'
                f'<div class="vc-recap-arrow">→</div>'
                f'<div class="vc-recap-right {t_cls}">{_esc(r.get("right", ""))}</div></div>'
            )
        cta_txt = str(scene.get("cta_text") or vis.get("cta_text") or "").strip()
        cta_html = f'<div class="vc-cta-pill">{_esc(cta_txt)}</div>' if cta_txt else ""
        inner = f'<div class="vc-recap">{"".join(parts)}</div>{cta_html}'

    return f'<div class="{mode_cls}" id="vc-{sid}" data-vtype="{_esc(vtype)}">{inner}</div>'
