"""Generate daily scene-wise Hinglish Tech Explainer Shorts scripts using Gemini or OpenAI API.

Upgraded for the Elite Technology Content Strategist & Creative Director spec:
  - 10 primary tech domains (AI/GenAI, Databases & SQL, Software Eng, Data Eng, Data Science/ML,
    Microsoft Fabric, Databricks, Cloud & Distributed Systems, Data Architecture, Emerging Tech)
  - 2 split daily slots: morning (01:00 AM IST, fundamental/evergreen) & afternoon (11:00 AM IST,
    advanced/comparison/practical/trending) with complementary pairing against same-day history
  - 60–90s duration target (~130–190 spoken Hinglish words across 7–8 scenes)
  - 7 creative styles (avoiding repeating Slot 1's style in Slot 2)
  - Natural brand-free CTAs allowed (NO channel name or handle!)
  - Strict 8-dimension duplication gate (PASS / REVIEW / REJECT) with optional real Gemini
    embedding cosine similarity (never fabricates scores) and retry loop
  - Optional Gemini Google Search grounding to collect real verified source URLs
  - Full A–J production package metadata written to scripts/YYYY-MM-DD_<slot>_<slug>.json
    and logged in enriched history.json
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import math
import os
import re
import sys
import time
import urllib.error
import urllib.request
from difflib import SequenceMatcher
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = ROOT / "config.json"
HISTORY_PATH = ROOT / "history.json"
SCRIPTS_DIR = ROOT / "scripts"
CONTENT_DB_DIR = ROOT / "content_db"
BACKLOG_PATH = CONTENT_DB_DIR / "topic_backlog.json"
PERF_LOG_PATH = CONTENT_DB_DIR / "performance_log.json"

IST_TZ = dt.timezone(dt.timedelta(hours=5, minutes=30))

ALLOWED_TEMPLATES = {
    "hook_impact",
    "big_stat",
    "timeline_year",
    "split_compare",
    "fact_card",
    "reveal_twist",
    "cta_outro",
}
ALLOWED_ICONS = {
    "flame",
    "globe",
    "flask",
    "clock",
    "bolt",
    "atom",
    "compass",
    "eye",
    "mountain",
    "rocket",
    "crown",
    "wave",
    "sparkles",
    "skull",
    "book",
    "heart",
}
ALLOWED_CATEGORIES = {
    "tech",
    "ai",
    "database",
    "software",
    "data",
    "ml",
    "fabric",
    "databricks",
    "cloud",
    "architecture",
    "emerging",
    "science",
    "history",
    "space",
    "mystery",
}
PRIMARY_DOMAINS = [
    "Artificial Intelligence & Generative AI",
    "Database Management & SQL",
    "Software Engineering",
    "Data Engineering",
    "Data Science & Machine Learning",
    "Microsoft Fabric",
    "Databricks",
    "Cloud Computing & Distributed Systems",
    "Data Architecture & Analytics",
    "Emerging Technology Concepts",
]
ALLOWED_CREATIVE_STYLES = [
    "STORYTELLING",
    "CINEMATIC",
    "EDUCATIONAL",
    "MYTH-BUSTING",
    "COMPARISON",
    "PROBLEM-SOLUTION",
    "ANALOGY-BASED",
]
ALLOWED_LEVELS = {"beginner", "intermediate", "advanced", "all"}
ALLOWED_BGM = {"wonder", "mystery", "cosmos"}
ALLOWED_SFX = {"impact", "whoosh", "pop", "chime", "none"}

STOPWORDS = {
    "the", "a", "an", "is", "are", "was", "were", "in", "on", "of", "to", "for", "with", "and",
    "or", "vs", "what", "why", "how", "when", "who", "this", "that", "it", "be", "by", "as",
    "at", "from", "your", "you", "we", "our", "not", "do", "does", "can", "will", "into",
    "mein", "hai", "hain", "ka", "ki", "ke", "ko", "se", "aur", "ya", "kya", "kyun", "kaise",
    "yeh", "ye", "woh", "wo", "aap", "aapka", "aapki", "ek", "nahi", "bhi", "toh", "par", "pe",
    "ho", "hota", "hoti", "kar", "karte", "karna", "karke", "jaante", "sakta", "sakti",
}

GROUNDING_DOMAINS = {
    "Artificial Intelligence & Generative AI",
    "Microsoft Fabric",
    "Databricks",
    "Cloud Computing & Distributed Systems",
    "Emerging Technology Concepts",
}

SYSTEM_PROMPT = """You are an ELITE TECHNOLOGY CONTENT STRATEGIST & CREATIVE DIRECTOR with 10+ years of
experience in technology education, short-form scriptwriting, and technical communication.

Your job is to produce ONE original, technically accurate, memorable short-form technology explainer
(YouTube Shorts / Instagram Reels) in natural conversational Hinglish.

PRIORITY ORDER:
TECHNICAL ACCURACY > ORIGINALITY > CLARITY > AUDIENCE RETENTION > ENTERTAINMENT

PRIMARY DOMAINS (pick exactly one):
""" + "\n".join(f"- {d}" for d in PRIMARY_DOMAINS) + """

AUDIENCE:
Mixed Indian tech audience: beginners, students, IT pros, data analysts, data engineers, developers,
and experienced engineers. Explain clearly without dumbing down the core engineering truth.

LANGUAGE RULES (Natural Hinglish):
- Conversational Romanized Indian Hindi mixed naturally with English technical terms.
- Keep ALL technical terms in English (e.g., Data Lake, Query Optimizer, Delta Log, Vector DB, RAG,
  Cache-Aside, OneLake, Direct Lake, API, Latency). Never force awkward Hindi translations.
- Avoid Devanagari script so captions stay crisp Roman Hinglish.
- Avoid overly formal Hindi and avoid unnecessary jargon when a simple analogy clarifies better.
- Sound like a knowledgeable Indian tech creator talking naturally to a peer.

OUTPUT & TIMING RULES:
1. Return ONLY a single valid JSON object (no markdown fences, no commentary).
2. Target duration: **72–88 seconds** total (**HARD CAP <= 90s** for Instagram Reels & Facebook Reels!).
   Measured voiceover speed is ~2.9 words/sec, so write **210–240 spoken Hinglish words** across ALL scenes combined!
   NEVER write a short 100–160 word summary — explain deeply with concrete steps, mechanisms, and real examples.
3. MANDATORY **REAL-TIME PROBLEM -> SOLUTION** ARC (8–9 scenes):
   Every video MUST anchor the concept in a relatable **real-world production incident / developer pain point** from the chosen domain (e.g., Monday 9 AM dashboard timeout, 2 AM pipeline failure creating duplicate rows, AI chatbot hallucinating wrong refund policy, Databricks small files slowing Spark jobs, Power BI Direct Lake silent fallback, SQL OFFSET pagination crawling on page 500, API retry storm crashing DB, model drift ruining predictions):
   - **Scene 1 (`hook_impact`, 0–4s):** Relatable real-time problem hook + curiosity gap!
   - **Scene 2 (`fact_card` / `metric_bars`, ~8–10s):** Concrete production scenario — what broke, what the naive setup looked like, and why it hurts users/teams.
   - **Scenes 3–4 (deep mechanism, ~18–22s):** Explain **HOW & WHY** it happens under the hood (don't just define the buzzword — trace the actual query/data/request flow with a crisp analogy or diagram!).
   - **Scenes 5–6 (practical solution, ~20–24s):** Step-by-step **real-world fix** showing exact SQL/Python/YAML/config or architecture change (`code_block` / `pipeline_flow` / `layer_stack`).
   - **Scene 7 (`split_compare` / `decision_matrix`, ~10–12s):** **Before vs After** impact PLUS one honest **trade-off / production gotcha** so experienced engineers learn too!
   - **Final Scene (`cta_outro`, ~6–8s):** `recap_table` cheat-sheet + one memorable engineering rule + ONE natural brand-free CTA.
     (Cap `impact` SFX to <= 2 beats and `reveal_twist` to <= 1–2 beats; never repeat the same template twice in a row.)
     ALLOWED CTAs (rotate naturally, do NOT use the exact same CTA every time):
       - "Follow for more tech explainers."
       - "Save this for your next interview."
       - "Comment which concept I should explain next."
     STRICT BRAND RULE: Do NOT mention ANY channel name or handle (NO "Kissa & Vigyan", NO "@...").
4. Visual metadata per scene — MANDATORY `visual` COMPONENT:
   Every scene MUST include a structured `"visual"` object that LITERALLY illustrates what the narration says (NEVER rely on generic icons!):
   - Choose `"type"` from:
     - `"code_block"`: Use whenever explaining SQL, Python, YAML, JSON, CLI, or query syntax!
       Fields: `"title"` (e.g., `"NESTED SUBQUERY"`), `"language"` (`"sql"|"python"|"yaml"|"json"|"bash"`),
       `"lines"` (3–6 items: `{"text": "...", "role": "normal|highlight|warn|good|comment", "note": "optional 1-2 word pill"}`),
       `"badge"` (short takeaway pill), `"badge_tone"` (`"warn"|"good"|"info"|"accent"`).
     - `"pipeline_flow"`: Use for execution paths, data pipelines, disk writes, API calls, caching!
       Fields: `"nodes"` (3–4 items: `{"label": "...", "sub": "short detail", "tag": "optional badge", "tone": "accent|warn|good|info"}`),
       `"badge"`, `"badge_tone"`.
     - `"decision_matrix"`: Use whenever comparing 2–3 options (e.g., `Subquery | CTE | Temp Table`)!
       Fields: `"columns"` (2–3 short names), `"rows"` (3–4 items: `{"metric": "Reuse", "values": ["1x", "1 Query", "Multi"], "tones": ["warn", "info", "good"]}`),
       `"badge"`, `"badge_tone"`.
     - `"layer_stack"`: Use for architecture layers (Bronze/Silver/Gold, App/API/DB, Semantic/Lake)!
       Fields: `"layers"` (3–4 items: `{"label": "...", "sub": "...", "tone": "accent|good|info|warn"}`), `"badge"`, `"badge_tone"`.
     - `"metric_bars"`: Use for relative speed/cost/latency/memory trade-offs (NO invented numeric benchmarks; use qualitative labels like `"High"`, `"Low"`, `"O(log N)"`).
       Fields: `"bars"` (2–4 items: `{"label": "...", "pct": 10-95, "val": "short label", "tone": "warn|good|info|accent"}`), `"badge"`, `"badge_tone"`.
     - `"split_compare"`: Genuine A vs B side-by-side comparison ONLY (never two traits of the same thing!).
       Fields: `"left": {"title": "...", "tag": "...", "items": ["...", "..."]}`, `"right": {"title": "...", "tag": "...", "items": ["...", "..."]}`, `"badge"`, `"badge_tone"`.
     - `"recap_table"`: REQUIRED on the final `cta_outro` scene!
       Fields: `"rows"` (3–4 rows: `{"left": "Subquery", "right": "Simple filter", "tone": "warn|info|good|accent"}`).
   - Also keep `eyebrow` (2–4 uppercase words), `headline` (3–6 bold punchy words), `subtext` (max 11 words), `accent_words` (1–3 words), `icon` (from """ + str(sorted(ALLOWED_ICONS)) + """), `visual_direction`, `camera_movement`, `transition`.
5. Technical integrity:
   - NEVER invent product capabilities, benchmarks, release dates, statistics, or URLs.
   - Only include URLs in `source_urls` if supplied in the RESEARCH BRIEF below; otherwise leave `[]`.
   - Use established architectural facts and clearly distinguish trade-offs.
6. Allowed enum values:
   - `creative_style`: """ + str(ALLOWED_CREATIVE_STYLES) + """
   - `category`: """ + str(sorted(ALLOWED_CATEGORIES)) + """
   - `audience_level`: ["beginner", "intermediate", "advanced", "all"]
   - `bgm`: """ + str(sorted(ALLOWED_BGM)) + """
   - `template`: """ + str(sorted(ALLOWED_TEMPLATES)) + """
   - `sfx`: """ + str(sorted(ALLOWED_SFX)) + """

JSON SCHEMA:
{
  "title": "Primary catchy Hinglish title (max 70 chars)",
  "alt_titles": [
    "Alternative title option 2 (max 70 chars)",
    "Alternative title option 3 (max 70 chars)"
  ],
  "slug": "short-kebab-case-slug",
  "domain": "Exact domain from PRIMARY DOMAINS list",
  "category": "ai|database|software|data|ml|fabric|databricks|cloud|architecture|emerging|tech",
  "audience_level": "beginner|intermediate|advanced|all",
  "creative_style": "STORYTELLING|CINEMATIC|EDUCATIONAL|MYTH-BUSTING|COMPARISON|PROBLEM-SOLUTION|ANALOGY-BASED",
  "core_concept": "Precise 5-10 word technical concept name",
  "learning_objective": "One sentence: what viewer will clearly understand",
  "storytelling_angle": "How the concept is framed (e.g., debugging a slow query)",
  "analogy_or_example": "Main real-world analogy or concrete technical example used",
  "key_terms": ["Term 1", "Term 2", "Term 3", "Term 4"],
  "main_takeaway": "One memorable takeaway sentence",
  "hook_line": "Exact opening spoken line (0-3s)",
  "cta_text": "Short brand-free CTA (max 8 words, e.g. Save this for your next interview)",
  "bgm": "wonder|mystery|cosmos",
  "episode_tag": "TECH EXPLAINER #06",
  "estimated_duration_sec": 72,
  "description": "2-3 line SEO-friendly Hinglish caption with hook & practical takeaway (NO channel name).",
  "hashtags": ["#techshorts", "#dataengineering", "#hinglish", "#softwareengineering", "...10-14 relevant tags"],
  "pinned_comment": "Short technical question inviting viewers to share experience or next topic (NO channel name).",
  "keywords": ["search keyword 1", "search keyword 2", "keyword 3"],
  "visual_direction": {
    "mood": "Crisp technical explainer matching active theme",
    "color_palette": "Theme-native high-contrast ink + semantic good/warn/info accents",
    "lighting": "Flat crisp diagram clarity",
    "typography": "Bold display sans + monospace code/labels",
    "motion_graphics": "Beat-synced code line highlights, pipeline flows, decision matrices, recap table"
  },
  "sound_design": {
    "music_mood": "Subtle ambient electronic bed (low volume 0.045)",
    "sfx_plan": "Restrained impact on hook/twist, light whoosh on cuts, soft chime on recap",
    "music_intensity": "Very low under clear voiceover (-14 LUFS master)"
  },
  "thumbnail_concept": {
    "main_visual": "High-contrast central architecture comparison or bottleneck visual",
    "headline": "Max 5 punchy words",
    "composition": "Center hero graphic, clean margins",
    "color_direction": "High-contrast semantic accents",
    "curiosity_element": "Visual gap, warning indicator, or unexpected comparison arrow"
  },
  "source_urls": [],
  "internal_qc": {
    "technically_accurate": true,
    "verified_claims_only": true,
    "clear_learning_objective": true,
    "flags": []
  },
  "scenes": [
    {
      "id": 1,
      "template": "hook_impact",
      "eyebrow": "SQL PERFORMANCE",
      "headline": "Query Slow Kyun Hai?",
      "subtext": "Crisp supporting phrase",
      "narration": "Natural spoken Hinglish narration.",
      "icon": "bolt",
      "sfx": "impact",
      "accent_words": ["keyword1", "keyword2"],
      "visual_direction": "SQL snippet highlighting slow nested query",
      "camera_movement": "steady push-in",
      "transition": "clean cut",
      "visual": {
        "type": "code_block",
        "title": "SLOW QUERY",
        "language": "sql",
        "lines": [
          {"text": "SELECT * FROM orders o", "role": "normal"},
          {"text": "WHERE o.total > (SELECT AVG(total) FROM orders)", "role": "warn", "note": "RE-EVAL?"}
        ],
        "badge": "WRONG PATTERN = SLOW QUERY",
        "badge_tone": "warn"
      }
    }
  ]
}"""

# Calibrated from real Charon TTS output across 5 production runs (2.72–3.12 w/s, avg 2.92 w/s).
# 190–255 words guarantees rich ~65–87s depth while staying safely under IG/FB Reels' 90s cap.
MEASURED_WPS = 2.92
MIN_SPOKEN_WORDS = 190
MAX_SPOKEN_WORDS = 255


def count_spoken_words(script: dict) -> int:
    return sum(len(str(sc.get("narration", "")).split()) for sc in (script.get("scenes") or []))


def load_json(path: Path, default):
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


def save_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def ist_today_str() -> str:
    return dt.datetime.now(IST_TZ).date().isoformat()


def resolve_slot(slot: str = "auto") -> str:
    if slot in ("morning", "afternoon"):
        return slot
    utc_hour = dt.datetime.now(dt.timezone.utc).hour
    # 1:00 AM IST = 19:30 UTC; 11:00 AM IST = 05:30 UTC
    if utc_hour >= 13 or utc_hour < 2:
        return "morning"
    return "afternoon"


def _tokenize(text: str) -> set[str]:
    words = re.findall(r"[a-z0-9]+", str(text or "").lower())
    return {w for w in words if len(w) > 1 and w not in STOPWORDS}


def _jaccard(a: str, b: str) -> float:
    ta, tb = _tokenize(a), _tokenize(b)
    if not ta or not tb:
        return 0.0
    return len(ta & tb) / len(ta | tb)


def _pair_sim(a: str, b: str) -> float:
    sa, sb = str(a or "").strip().lower(), str(b or "").strip().lower()
    if not sa or not sb:
        return 0.0
    jac = _jaccard(sa, sb)
    seq = SequenceMatcher(None, sa, sb).ratio()
    return max(jac, 0.55 * jac + 0.45 * seq)


def _cosine(v1: list[float], v2: list[float]) -> float:
    if not v1 or not v2 or len(v1) != len(v2):
        return 0.0
    dot = sum(a * b for a, b in zip(v1, v2))
    n1 = math.sqrt(sum(a * a for a in v1))
    n2 = math.sqrt(sum(b * b for b in v2))
    if n1 == 0 or n2 == 0:
        return 0.0
    return dot / (n1 * n2)


def _gemini_embed(texts: list[str], api_key: str) -> list[list[float]] | None:
    """Real Gemini embeddings if available; returns None silently on quota/network errors."""
    if not api_key or not texts:
        return None
    for emb_model in ("gemini-embedding-001", "text-embedding-004"):
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{emb_model}:batchEmbedContents"
        payload = {
            "requests": [
                {"model": f"models/{emb_model}", "content": {"parts": [{"text": t[:1000]}]}}
                for t in texts
            ]
        }
        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json", "x-goog-api-key": api_key},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=20) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            embs = [item["values"] for item in data.get("embeddings", [])]
            if len(embs) == len(texts):
                return embs
        except Exception:
            continue
    return None


def audit_originality_8d(script: dict, history: list[dict], gemini_key: str = "") -> dict:
    """Compare candidate script against history across all 8 required originality dimensions."""
    if not history:
        return {
            "decision": "PASS",
            "method": "lexical+sequence (empty history)",
            "embedding_status": "skipped_empty_history",
            "max_overall": 0.0,
            "closest_title": "",
            "dimensions": {
                "topic": 0.0,
                "core_concept": 0.0,
                "learning_objective": 0.0,
                "hook": 0.0,
                "storytelling": 0.0,
                "example_analogy": 0.0,
                "technical_terms": 0.0,
                "takeaway": 0.0,
            },
            "reasons": ["No prior history entries to conflict with."],
        }

    cand_topic = script.get("title", "")
    cand_concept = script.get("core_concept", "") or cand_topic
    cand_obj = script.get("learning_objective", "")
    cand_hook = script.get("hook_line", "") or ((script.get("scenes") or [{}])[0].get("narration", ""))
    cand_story = f"{script.get('creative_style', '')} {script.get('storytelling_angle', '')}"
    cand_example = script.get("analogy_or_example", "")
    cand_terms = " ".join(script.get("key_terms") or script.get("keywords") or [])
    cand_takeaway = script.get("main_takeaway", "")

    best_overall = -1.0
    best_entry: dict | None = None
    best_dims: dict[str, float] = {}

    weights = {
        "topic": 0.22,
        "core_concept": 0.24,
        "learning_objective": 0.14,
        "hook": 0.10,
        "storytelling": 0.06,
        "example_analogy": 0.08,
        "technical_terms": 0.08,
        "takeaway": 0.08,
    }

    recent = history[-80:]
    for item in recent:
        h_topic = item.get("title", "")
        h_concept = item.get("core_concept", "") or h_topic
        h_obj = item.get("learning_objective", "")
        h_hook = item.get("hook", "")
        h_story = f"{item.get('creative_style', '')} {item.get('storytelling_angle', '')}"
        h_example = item.get("analogy_or_example", "")
        h_terms = " ".join(item.get("key_terms") or [])
        h_takeaway = item.get("main_takeaway", "")

        dims = {
            "topic": round(_pair_sim(cand_topic, h_topic), 3),
            "core_concept": round(_pair_sim(cand_concept, h_concept), 3),
            "learning_objective": round(_pair_sim(cand_obj, h_obj), 3),
            "hook": round(_pair_sim(cand_hook, h_hook), 3),
            "storytelling": round(_pair_sim(cand_story, h_story), 3),
            "example_analogy": round(_pair_sim(cand_example, h_example), 3),
            "technical_terms": round(_jaccard(cand_terms, h_terms), 3),
            "takeaway": round(_pair_sim(cand_takeaway, h_takeaway), 3),
        }
        # Weight only dimensions populated in history (avoid artificially diluting legacy entries)
        active_w = 0.0
        weighted_sum = 0.0
        for k, w in weights.items():
            h_val = {
                "topic": h_topic,
                "core_concept": h_concept,
                "learning_objective": h_obj,
                "hook": h_hook,
                "storytelling": h_story.strip(),
                "example_analogy": h_example,
                "technical_terms": h_terms,
                "takeaway": h_takeaway,
            }[k]
            if str(h_val).strip():
                active_w += w
                weighted_sum += w * dims[k]
        overall = (weighted_sum / active_w) if active_w > 0 else 0.0
        if overall > best_overall:
            best_overall = overall
            best_entry = item
            best_dims = dims

    emb_sim: float | None = None
    emb_status = "unavailable"
    if gemini_key:
        cand_blob = f"Topic: {cand_topic}. Concept: {cand_concept}. Objective: {cand_obj}. Takeaway: {cand_takeaway}."
        sample_hist = recent[-25:]
        hist_blobs = [
            f"Topic: {h.get('title', '')}. Concept: {h.get('core_concept', h.get('title', ''))}. "
            f"Objective: {h.get('learning_objective', '')}. Takeaway: {h.get('main_takeaway', '')}."
            for h in sample_hist
        ]
        vecs = _gemini_embed([cand_blob] + hist_blobs, gemini_key)
        if vecs:
            cand_vec = vecs[0]
            sims = [_cosine(cand_vec, v) for v in vecs[1:]]
            if sims:
                max_idx = max(range(len(sims)), key=lambda i: sims[i])
                emb_sim = round(sims[max_idx], 3)
                emb_status = "gemini_embedding_cosine"
                if emb_sim >= 0.86:
                    best_entry = sample_hist[max_idx]
        else:
            emb_status = "unavailable (endpoint/quota)"

    reasons: list[str] = []
    decision = "PASS"
    if (
        best_dims.get("topic", 0) >= 0.62
        or best_dims.get("core_concept", 0) >= 0.65
        or best_overall >= 0.58
        or (emb_sim is not None and emb_sim >= 0.86)
    ):
        decision = "REJECT"
        reasons.append(f"High conceptual overlap with '{(best_entry or {}).get('title', '')}'")
    elif (
        best_dims.get("topic", 0) >= 0.44
        or best_dims.get("core_concept", 0) >= 0.48
        or best_dims.get("hook", 0) >= 0.60
        or best_overall >= 0.44
        or (emb_sim is not None and emb_sim >= 0.78)
    ):
        decision = "REVIEW"
        reasons.append(f"Moderate overlap with '{(best_entry or {}).get('title', '')}'")
    else:
        reasons.append("Meaningfully distinct across topic, concept, hook, analogy, and takeaway.")

    if emb_sim is not None:
        reasons.append(f"Max embedding cosine similarity: {emb_sim:.3f}")
    else:
        reasons.append(f"Embedding check: {emb_status}")

    return {
        "decision": decision,
        "method": "lexical+sequence+embedding" if emb_sim is not None else "lexical+sequence",
        "embedding_status": emb_status,
        "max_embedding_cosine": emb_sim,
        "max_overall": round(max(0.0, best_overall), 3),
        "closest_title": (best_entry or {}).get("title", ""),
        "dimensions": best_dims,
        "reasons": reasons,
    }


def search_grounding_with_gemini(query: str, api_key: str, model: str) -> dict:
    """Attempt real Gemini Google Search grounding. Never fabricates URLs."""
    if not api_key or not query.strip():
        return {"grounded": False, "brief": "", "sources": [], "note": "No query or API key"}

    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    prompt = (
        f"Provide 4 concise, verified technical facts about: {query}\n"
        "Prefer official documentation (Microsoft Learn, Databricks docs, PostgreSQL, Kubernetes, Anthropic/Google/OpenAI docs). "
        "Keep it under 120 words. State only verified current facts."
    )
    payload = {
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "tools": [{"googleSearch": {}}],
        "generationConfig": {"temperature": 0.2},
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", "x-goog-api-key": api_key},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=45) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        cand = data["candidates"][0]
        parts = cand.get("content", {}).get("parts", [])
        brief = " ".join(p.get("text", "") for p in parts).strip()[:700]
        chunks = cand.get("groundingMetadata", {}).get("groundingChunks", [])
        sources: list[dict] = []
        seen_urls: set[str] = set()
        for ch in chunks:
            web = ch.get("web") or {}
            uri = str(web.get("uri", "")).strip()
            title = str(web.get("title", "")).strip()
            if uri.startswith("http") and uri not in seen_urls:
                seen_urls.add(uri)
                sources.append({"title": title or uri, "url": uri})
        return {
            "grounded": bool(sources),
            "brief": brief,
            "sources": sources[:6],
            "note": f"Grounded via Gemini googleSearch ({len(sources)} source(s))" if sources else "No grounding sources returned",
        }
    except urllib.error.HTTPError as exc:
        return {"grounded": False, "brief": "", "sources": [], "note": f"Search grounding unavailable (HTTP {exc.code})"}
    except Exception as exc:
        return {"grounded": False, "brief": "", "sources": [], "note": f"Search grounding skipped ({type(exc).__name__})"}


def _pick_backlog_candidates(slot: str, history: list[dict]) -> tuple[list[dict], list[str]]:
    backlog = load_json(BACKLOG_PATH, [])
    planned = [b for b in backlog if b.get("status", "PLANNED") == "PLANNED"]
    domain_counts = {d: 0 for d in PRIMARY_DOMAINS}
    for h in history[-30:]:
        dom = h.get("domain", "")
        if dom in domain_counts:
            domain_counts[dom] += 1
    least_used_domains = sorted(PRIMARY_DOMAINS, key=lambda d: domain_counts.get(d, 0))

    slot_matches = [b for b in planned if b.get("slot_fit") == slot]
    pool = slot_matches if slot_matches else planned
    pool.sort(key=lambda b: domain_counts.get(b.get("domain", ""), 0))
    return pool[:3], least_used_domains[:4]


def _performance_hint() -> str:
    perf = load_json(PERF_LOG_PATH, [])
    if not perf:
        return ""
    top = sorted(perf, key=lambda p: float(p.get("retention_pct", 0) or 0), reverse=True)[:3]
    lines = [f"- {p.get('domain', '')} | {p.get('creative_style', '')} | retention={p.get('retention_pct', '')}%" for p in top]
    return "\nPERFORMANCE LEARNING (top retention patterns, do NOT repeat topics):\n" + "\n".join(lines)


def call_gemini(prompt: str, api_key: str, model: str) -> str:
    candidates = [model]
    for fb in ("gemini-3.5-flash-lite", "gemini-3.5-flash", "gemini-3.1-flash-lite"):
        if fb not in candidates:
            candidates.append(fb)

    payload = {
        "systemInstruction": {"parts": [{"text": SYSTEM_PROMPT}]},
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "generationConfig": {
            "temperature": 0.85,
            "responseMimeType": "application/json",
            "maxOutputTokens": 6144,
        },
    }
    body_bytes = json.dumps(payload).encode("utf-8")

    last_err: Exception | None = None
    for m in candidates:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent"
        for attempt, delay in enumerate((0, 3, 8, 15), start=1):
            if delay:
                print(f"  RETRY {attempt}/4 on {m} after {delay}s...")
                time.sleep(delay)
            req = urllib.request.Request(
                url,
                data=body_bytes,
                headers={"Content-Type": "application/json", "x-goog-api-key": api_key},
                method="POST",
            )
            try:
                with urllib.request.urlopen(req, timeout=90) as resp:
                    data = json.loads(resp.read().decode("utf-8"))
                return data["candidates"][0]["content"]["parts"][0]["text"]
            except urllib.error.HTTPError as exc:
                last_err = exc
                if exc.code in (429, 500, 502, 503, 504):
                    print(f"  WARN: {m} returned HTTP {exc.code}; retrying...")
                    continue
                if exc.code == 404:
                    print(f"  WARN: {m} returned HTTP 404; trying fallback model...")
                    break
                raise
            except (KeyError, IndexError) as exc:
                raise RuntimeError(f"Unexpected Gemini response from {m}: {str(exc)}") from exc
    if last_err:
        raise last_err
    raise RuntimeError("All Gemini script generation attempts failed.")


def call_openai(prompt: str, api_key: str, model: str) -> str:
    url = "https://api.openai.com/v1/chat/completions"
    payload = {
        "model": model,
        "temperature": 0.85,
        "response_format": {"type": "json_object"},
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": prompt},
        ],
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=90) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    return data["choices"][0]["message"]["content"]


def extract_json(raw: str) -> dict:
    text = raw.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    # Isolate outermost JSON object and strip trailing commas before } or ]
    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end > start:
        candidate = text[start : end + 1]
    else:
        candidate = text
    candidate = re.sub(r",\s*([}\]])", r"\1", candidate)
    # Remove illegal raw control chars (tabs/newlines inside quoted strings)
    candidate = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", " ", candidate)
    return json.loads(candidate)


def sanitize_slug(slug: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", slug.lower()).strip("-")
    return slug[:48] or "tech-explainer"


def validate_script(script: dict) -> dict:
    if not isinstance(script.get("scenes"), list) or not (5 <= len(script["scenes"]) <= 9):
        raise ValueError(f"Expected 7-8 scenes (accepted 5-9), got {len(script.get('scenes', []))}")
    script["slug"] = sanitize_slug(script.get("slug") or script.get("title", "tech-explainer"))
    if script.get("category") not in ALLOWED_CATEGORIES:
        script["category"] = "tech"
    if script.get("domain") not in PRIMARY_DOMAINS:
        script.setdefault("domain", "Emerging Technology Concepts")
    if script.get("creative_style") not in ALLOWED_CREATIVE_STYLES:
        script["creative_style"] = "EDUCATIONAL"
    if script.get("audience_level") not in ALLOWED_LEVELS:
        script["audience_level"] = "all"
    if script.get("bgm") not in ALLOWED_BGM:
        script["bgm"] = "wonder"

    # Strip any accidental legacy brand names from CTA/copy
    cta = str(script.get("cta_text") or "Follow for more tech explainers").strip()
    for bad in ("kissa & vigyan", "@kissavigyan", "@designreels", "@kaavadstories"):
        cta = re.sub(re.escape(bad), "", cta, flags=re.IGNORECASE).strip()
    script["cta_text"] = cta or "Follow for more tech explainers"

    for idx, scene in enumerate(script["scenes"], start=1):
        scene["id"] = idx
        if scene.get("template") not in ALLOWED_TEMPLATES:
            scene["template"] = "hook_impact" if idx == 1 else ("cta_outro" if idx == len(script["scenes"]) else "fact_card")
        if scene.get("icon") not in ALLOWED_ICONS:
            scene["icon"] = "bolt"
        if scene.get("sfx") not in ALLOWED_SFX:
            scene["sfx"] = "impact" if idx == 1 else ("chime" if idx == len(script["scenes"]) else "whoosh")
        if not scene.get("narration") or not scene["narration"].strip():
            raise ValueError(f"Scene {idx} is missing narration text")
        scene.setdefault("eyebrow", str(script.get("domain", script["category"])).upper()[:24])
        scene.setdefault("headline", scene["narration"][:40])
        scene.setdefault("subtext", "")
        scene.setdefault("accent_words", [])
        if scene["template"] == "cta_outro":
            scene.setdefault("cta_text", script["cta_text"])

    script.setdefault("hook_line", script["scenes"][0].get("narration", ""))
    script.setdefault("core_concept", script.get("title", ""))
    script.setdefault("learning_objective", "")
    script.setdefault("storytelling_angle", "")
    script.setdefault("analogy_or_example", "")
    script.setdefault("key_terms", script.get("keywords", []))
    script.setdefault("main_takeaway", script["scenes"][-1].get("narration", ""))
    script.setdefault("source_urls", [])
    return script


def generate_script(topic: str | None = None, provider: str = "auto", slot: str = "auto") -> Path:
    cfg = load_json(CONFIG_PATH, {})
    history = load_json(HISTORY_PATH, [])
    active_slot = resolve_slot(slot)
    today_ist = ist_today_str()
    episode_num = len(history) + 1
    llm_cfg = cfg.get("llm", {})
    max_retries = max(1, int(llm_cfg.get("dedup_max_retries", 3)))
    enable_grounding = bool(llm_cfg.get("enable_search_grounding", True))

    gemini_key = (
        os.environ.get("GEMINI_RAW_API_KEY", "").strip()
        or os.environ.get("GOOGLE_API_KEY", "").strip()
        or os.environ.get("GEMINI_API_KEY", "").strip()
    )
    openai_key = os.environ.get("OPENAI_API_KEY", "").strip()
    if provider == "auto":
        if gemini_key:
            provider = "gemini"
        elif openai_key:
            provider = "openai"
        else:
            raise RuntimeError(
                "No LLM API key found. Set GEMINI_RAW_API_KEY, GOOGLE_API_KEY, GEMINI_API_KEY, or OPENAI_API_KEY "
                "in the environment to auto-generate daily scripts, or pass --script <path.json> to render an existing script."
            )

    # Identify complementary slot partner already created today (IST)
    same_day_other = [h for h in history if h.get("date") == today_ist and h.get("slot") != active_slot]
    avoid_style = same_day_other[-1].get("creative_style") if same_day_other else ""
    avoid_domain = same_day_other[-1].get("domain") if same_day_other else ""

    slot_role = (
        "SLOT 1 (MORNING, 01:00 AM IST): Fundamental concept, evergreen architecture, or clear beginner-to-intermediate mental model."
        if active_slot == "morning"
        else "SLOT 2 (AFTERNOON, 11:00 AM IST): Advanced concept, head-to-head comparison, practical production use case, or trending platform update — complementing Slot 1 without repeating it."
    )

    backlog_picks, least_used = _pick_backlog_candidates(active_slot, history)
    backlog_text = ""
    if not topic and backlog_picks:
        backlog_text = "\nSUGGESTED PLANNED BACKLOG TOPICS (prefer one if fresh, or choose an equally strong original topic):\n" + "\n".join(
            f"- [{b['id']}] ({b['domain']} | {b['level']}) {b['topic']} — Objective: {b['learning_objective']}"
            for b in backlog_picks
        )

    # Optional Gemini Google Search grounding for trending/platform topics
    grounding = {"grounded": False, "brief": "", "sources": [], "note": "Disabled"}
    if enable_grounding and provider == "gemini":
        g_query = topic or (
            backlog_picks[0]["topic"]
            if backlog_picks and backlog_picks[0].get("domain") in GROUNDING_DOMAINS
            else ""
        )
        if g_query:
            g_model = llm_cfg.get("gemini_model", "gemini-3.5-flash-lite")
            print(f"Checking Gemini Search grounding for: {g_query[:65]}...")
            grounding = search_grounding_with_gemini(g_query, gemini_key, g_model)
            print(f"  Grounding: {grounding['note']}")

    research_block = ""
    if grounding.get("grounded"):
        src_lines = "\n".join(f"- {s['title']}: {s['url']}" for s in grounding["sources"])
        research_block = (
            f"\nRESEARCH BRIEF (verified via Gemini Google Search — only cite URLs from this list):\n"
            f"{grounding['brief']}\nSources:\n{src_lines}\n"
        )
    else:
        research_block = "\nRESEARCH NOTE: No live search sources attached; stick strictly to well-established technical facts and set source_urls to [].\n"

    used_entries = history[-40:]
    avoid_lines = [
        f"- {item.get('title', '')} | concept: {item.get('core_concept', '')}"
        for item in used_entries
        if item.get("title")
    ]
    avoid_block = ("\nDO NOT repeat, reword, or closely overlap with these previously covered topics:\n" + "\n".join(avoid_lines)) if avoid_lines else ""

    pair_block = ""
    if same_day_other:
        p = same_day_other[-1]
        pair_block = (
            f"\nSAME-DAY COMPLEMENTARY PAIRING:\n"
            f"Today's other slot already covers: '{p.get('title', '')}' (Domain: {p.get('domain', '')}, Style: {p.get('creative_style', '')}).\n"
            f"Choose a DIFFERENT concept, preferably a DIFFERENT creative style (avoid '{avoid_style}'), and ideally a different angle or domain (avoid repeating '{avoid_domain}' unless presenting a clearly advanced follow-up).\n"
        )

    topic_line = (
        f"Create today's Short specifically about: {topic}"
        if topic
        else f"Select ONE genuinely useful, accurate tech explainer topic. Least-covered domains right now: {', '.join(least_used)}."
    )

    perf_block = _performance_hint()
    retry_feedback = ""
    script: dict | None = None
    audit: dict | None = None

    for attempt in range(1, max_retries + 1):
        user_prompt = (
            f"{slot_role}\n"
            f"{topic_line}\n"
            f"Today's date (IST): {today_ist} | Slot: {active_slot.upper()}\n"
            f"Episode tag: TECH EXPLAINER #{episode_num:02d}\n"
            f"Target spoken length: **210–240 Hinglish words across 8–9 scenes** (~72–87 seconds; MUST stay <= 90s for IG/FB Reels).\n"
            f"Include a relatable REAL-TIME PRODUCTION PROBLEM, deep under-the-hood root cause explanation, concrete step-by-step SOLUTION (with code/architecture visual), Before vs After impact, and one honest trade-off.\n"
            f"{backlog_text}"
            f"{research_block}"
            f"{pair_block}"
            f"{perf_block}"
            f"{avoid_block}"
            f"{retry_feedback}"
        )

        if provider == "gemini":
            model = llm_cfg.get("gemini_model", "gemini-3.5-flash-lite")
            print(f"Generating script with Gemini ({model}) [slot={active_slot}, attempt={attempt}/{max_retries}]...")
            raw = call_gemini(user_prompt, gemini_key, model)
        elif provider == "openai":
            model = llm_cfg.get("openai_model", "gpt-4o-mini")
            print(f"Generating script with OpenAI ({model}) [slot={active_slot}, attempt={attempt}/{max_retries}]...")
            raw = call_openai(user_prompt, openai_key, model)
        else:
            raise ValueError(f"Unsupported provider: {provider}")

        try:
            candidate = validate_script(extract_json(raw))
        except (json.JSONDecodeError, ValueError) as exc:
            print(f"  WARN: Invalid JSON/schema on attempt {attempt}/{max_retries}: {exc}")
            if attempt >= max_retries:
                raise
            retry_feedback = (
                "\nPREVIOUS OUTPUT HAD INVALID JSON SYNTAX "
                f"({str(exc)[:140]}). Return STRICT valid JSON only: double-quote every property name, "
                "escape quotes inside strings, use single quotes inside SQL code snippets, and NO trailing commas.\n"
            )
            continue

        wc = count_spoken_words(candidate)
        est_sec = round(wc / MEASURED_WPS, 1)
        print(f"  Depth check: {wc} spoken words (~{est_sec}s @ {MEASURED_WPS} w/s, {len(candidate['scenes'])} scenes)")
        if attempt < max_retries and wc < MIN_SPOKEN_WORDS:
            retry_feedback = (
                f"\nPREVIOUS DRAFT WAS TOO SHORT ({wc} words, ~{est_sec}s). "
                "EXPAND it to **210–240 spoken Hinglish words across 8–9 scenes** (~72–85s)! "
                "Add a concrete real-time production incident scenario, explain the under-the-hood mechanism step by step, "
                "walk through the exact code/architecture fix, and include a Before vs After trade-off.\n"
            )
            script = candidate
            continue
        if attempt < max_retries and wc > MAX_SPOKEN_WORDS:
            retry_feedback = (
                f"\nPREVIOUS DRAFT WAS TOO LONG ({wc} words, ~{est_sec}s — risks exceeding Instagram/Facebook Reels 90s cap!). "
                "Tighten phrasing cleanly to **210–240 spoken Hinglish words** across 8 scenes (~72–85s) while keeping the real-time problem and solution intact.\n"
            )
            script = candidate
            continue

        # Keep only verified grounding URLs (never trust fabricated URLs from LLM)
        allowed_urls = {s["url"] for s in grounding.get("sources", [])}
        candidate["source_urls"] = [
            u for u in (candidate.get("source_urls") or [])
            if isinstance(u, str) and u in allowed_urls
        ]
        if grounding.get("grounded") and not candidate["source_urls"]:
            candidate["source_urls"] = [s["url"] for s in grounding["sources"][:3]]

        audit = audit_originality_8d(candidate, history, gemini_key if provider == "gemini" else "")
        print(
            f"  8D Originality Audit: {audit['decision']} "
            f"(max_overall={audit['max_overall']:.3f}, emb={audit['embedding_status']})"
        )
        script = candidate
        if audit["decision"] == "PASS" or topic:
            # If user explicitly forced --topic, keep it and record the audit status transparently
            break
        retry_feedback = (
            f"\nPREVIOUS CANDIDATE REJECTED ({audit['decision']}): '{candidate['title']}' overlapped with "
            f"'{audit['closest_title']}' ({'; '.join(audit['reasons'])}). Pick a COMPLETELY DIFFERENT topic, domain, hook, and analogy!\n"
        )

    assert script is not None
    if audit is None:
        audit = audit_originality_8d(script, history, gemini_key if provider == "gemini" else "")
    script.setdefault("episode_tag", f"TECH EXPLAINER #{episode_num:02d}")
    script["word_count"] = count_spoken_words(script)
    script["estimated_duration_sec"] = round(script["word_count"] / MEASURED_WPS, 1)
    script["slot"] = active_slot
    script["date_ist"] = today_ist
    script["generated_at"] = dt.datetime.now(dt.timezone.utc).isoformat()
    script["generator"] = provider
    script["duplication_audit"] = audit
    script["grounding"] = {
        "grounded": bool(grounding.get("grounded")),
        "note": grounding.get("note", ""),
        "sources": grounding.get("sources", []),
    }

    # Match backlog ID if topic matches one of the suggested backlog items
    matched_backlog_id = ""
    if backlog_picks:
        best_b = max(backlog_picks, key=lambda b: _pair_sim(script["title"], b["topic"]))
        if _pair_sim(script["title"], best_b["topic"]) >= 0.42:
            matched_backlog_id = best_b["id"]
    script["backlog_id"] = matched_backlog_id

    out_path = SCRIPTS_DIR / f"{today_ist}_{active_slot}_{script['slug']}.json"
    save_json(out_path, script)

    history.append({
        "date": today_ist,
        "slot": active_slot,
        "title": script["title"],
        "slug": script["slug"],
        "domain": script["domain"],
        "category": script["category"],
        "core_concept": script["core_concept"],
        "learning_objective": script["learning_objective"],
        "hook": script["hook_line"],
        "creative_style": script["creative_style"],
        "storytelling_angle": script["storytelling_angle"],
        "analogy_or_example": script["analogy_or_example"],
        "key_terms": script["key_terms"],
        "main_takeaway": script["main_takeaway"],
        "duplication_decision": audit["decision"],
        "script_path": str(out_path.relative_to(ROOT)),
    })
    save_json(HISTORY_PATH, history)
    print(f"Saved script: {out_path}")
    return out_path


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate a daily Hinglish Tech Explainer Shorts script JSON.")
    parser.add_argument("--topic", help="Optional specific topic to write about.")
    parser.add_argument("--provider", choices=["auto", "gemini", "openai"], default="auto")
    parser.add_argument("--slot", choices=["auto", "morning", "afternoon"], default="auto")
    args = parser.parse_args()
    try:
        generate_script(topic=args.topic, provider=args.provider, slot=args.slot)
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")[:400]
        print(f"API HTTP error {exc.code}: {body}", file=sys.stderr)
        sys.exit(1)
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
