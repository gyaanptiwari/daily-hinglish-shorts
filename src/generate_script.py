"""Generate daily scene-wise Hinglish Shorts scripts using Gemini or OpenAI API.

Reads config.json and history.json (to avoid repeating topics), requests a strictly
structured 6-8 scene (~45-60s) JSON script about interesting facts, science, or history,
validates it, and writes it to scripts/YYYY-MM-DD_<slug>.json.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = ROOT / "config.json"
HISTORY_PATH = ROOT / "history.json"
SCRIPTS_DIR = ROOT / "scripts"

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
ALLOWED_CATEGORIES = {"science", "history", "space", "mystery"}
ALLOWED_BGM = {"wonder", "mystery", "cosmos"}
ALLOWED_SFX = {"impact", "whoosh", "pop", "chime", "none"}

SYSTEM_PROMPT = """You are an elite viral YouTube Shorts / Instagram Reels scriptwriter specializing in
mind-blowing facts, science, space, and forgotten history — written in natural, energetic Hinglish
(Romanized Hindi mixed naturally with English keywords, the way top Indian creators like Dhruv Rathee,
GetsetflySCIENCE, and FactTechz speak).

OUTPUT RULES:
1. Return ONLY a single valid JSON object (no markdown fences, no commentary).
2. Target spoken duration: 45–58 seconds total (about 125–155 spoken words across ALL scenes combined).
3. Structure: 7 scenes (allowed: 6 to 8 scenes):
   - Scene 1: `hook_impact` (must stop the scroll in the first 3 seconds with a bold curiosity gap!)
   - Middle scenes: mix of `fact_card`, `big_stat`, `timeline_year`, `split_compare`, `reveal_twist` (never repeat the same template twice in a row!).
   - Final scene: `cta_outro` — make it a VERY brief, clean closing visual (4–8 spoken words max, ~1.5–2 seconds): just one crisp final thought/punchline. Do NOT mention any channel name/handle, and do NOT ask viewers to like, follow, subscribe, share, or comment.
4. Narration (`narration`):
   - Smooth, conversational Romanized Hinglish (avoid Devanagari script so captions stay crisp Roman Hinglish).
   - Keep sentences short, punchy, and conversational — write as if speaking to a friend on camera!
   - Use natural pauses (`...` or commas) before big twists or shocking numbers so the voice sounds genuinely human, never like reading a textbook.
   - Write numbers clearly (e.g., "20 lakh saal", "1911 mein", "minus 17 degree").
   - Target slightly richer storytelling (145–170 words total) so Shorts hit the 45–56s sweet spot.
   - NEVER mention any channel name or say "like", "follow", "subscribe", "share", or "comment" anywhere in the narration or on-screen text.
   - Every fact MUST be scientifically or historically accurate. Do NOT exaggerate fake myths.
5. Visual metadata:
   - `eyebrow`: 2–4 uppercase words (e.g., "ANTARCTICA MYSTERY", "1911 DISCOVERY").
   - `headline`: 3–6 bold punchy words (fits cleanly on 1–2 lines at large mobile font size).
   - `subtext`: concise 1-line supporting detail (max 11 words).
   - `accent_words`: 1–3 key words from that scene's narration to pop in highlight color inside captions.
   - `icon`: choose from """ + str(sorted(ALLOWED_ICONS)) + """.
   - Template-specific optional fields:
     - `big_stat`: `stat_value` (numeric string or number like "20" or "400"), `stat_suffix` (e.g., "LAKH SAAL", "°C", "KM/H", "%"), `stat_label` (short label).
     - `timeline_year`: `year` (e.g., "1911"), `event_label` (2–4 words).
     - `split_compare`: `left_title`, `left_value`, `right_title`, `right_value`.
     - `fact_card`: `badge` (e.g., "SCIENCE FACT"), `bullets` (array of 2 short punchy items, max 6 words each).
6. Allowed values:
   - `category`: """ + str(sorted(ALLOWED_CATEGORIES)) + """
   - `bgm`: """ + str(sorted(ALLOWED_BGM)) + """
   - `template`: """ + str(sorted(ALLOWED_TEMPLATES)) + """
   - `sfx`: """ + str(sorted(ALLOWED_SFX)) + """ (use `impact` on hook/twist, `whoosh` on regular cuts, `pop` on big_stat, `chime` on cta_outro).

JSON SCHEMA:
{
  "title": "Scroll-stopping viral Hinglish title (max 70 chars, curiosity gap)",
  "alt_titles": [
    "Alternative punchy A/B title 1 (max 70 chars)",
    "Alternative punchy A/B title 2 (max 70 chars)"
  ],
  "slug": "short-kebab-case-slug",
  "category": "science|history|space|mystery",
  "bgm": "wonder|mystery|cosmos",
  "episode_tag": "DAILY FACT #01",
  "description": "2-3 line SEO-friendly Hinglish description: hook line and factual takeaway (do NOT mention any channel name or ask to like/follow/subscribe).",
  "hashtags": ["#shorts", "#viralshorts", "#youtubeshorts", "#hindifacts", "#factsinhindi", "#hinglish", "#sciencefacts", "#amazingfacts", "#mindblowing", "#dailyfacts", "#didyouknow", "#topicSpecific1", "#topicSpecific2"],
  "pinned_comment": "Short thought-provoking Hinglish question about the topic (no follow/like/subscribe requests)",
  "keywords": ["keyword 1", "keyword 2", "keyword 3", "hindi facts", "science shorts"],
  "scenes": [
    {
      "id": 1,
      "template": "hook_impact",
      "eyebrow": "SHORT TAG",
      "headline": "Bold Headline Here",
      "subtext": "Crisp supporting phrase",
      "narration": "Natural spoken Hinglish sentence(s).",
      "icon": "flame",
      "sfx": "impact",
      "accent_words": ["keyword1", "keyword2"]
    }
  ]
}"""


def load_json(path: Path, default):
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


def save_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def call_gemini(prompt: str, api_key: str, model: str) -> str:
    import time

    candidates = [model]
    for fb in ("gemini-3.5-flash-lite", "gemini-3.5-flash", "gemini-3.1-flash-lite"):
        if fb not in candidates:
            candidates.append(fb)

    payload = {
        "systemInstruction": {"parts": [{"text": SYSTEM_PROMPT}]},
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "generationConfig": {
            "temperature": 0.9,
            "responseMimeType": "application/json",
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
        "temperature": 0.9,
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
    return json.loads(text)


def sanitize_slug(slug: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", slug.lower()).strip("-")
    return slug[:48] or "daily-fact"


def validate_script(script: dict) -> dict:
    if not isinstance(script.get("scenes"), list) or not (5 <= len(script["scenes"]) <= 9):
        raise ValueError(f"Expected 6-8 scenes (accepted 5-9), got {len(script.get('scenes', []))}")
    script["slug"] = sanitize_slug(script.get("slug") or script.get("title", "daily-fact"))
    if script.get("category") not in ALLOWED_CATEGORIES:
        script["category"] = "science"
    if script.get("bgm") not in ALLOWED_BGM:
        script["bgm"] = "wonder"
    for idx, scene in enumerate(script["scenes"], start=1):
        scene["id"] = idx
        if scene.get("template") not in ALLOWED_TEMPLATES:
            scene["template"] = "hook_impact" if idx == 1 else ("cta_outro" if idx == len(script["scenes"]) else "fact_card")
        if scene.get("icon") not in ALLOWED_ICONS:
            scene["icon"] = "sparkles"
        if scene.get("sfx") not in ALLOWED_SFX:
            scene["sfx"] = "impact" if idx == 1 else ("chime" if idx == len(script["scenes"]) else "whoosh")
        if not scene.get("narration") or not scene["narration"].strip():
            raise ValueError(f"Scene {idx} is missing narration text")
        scene.setdefault("eyebrow", script["category"].upper())
        scene.setdefault("headline", scene["narration"][:40])
        scene.setdefault("subtext", "")
        scene.setdefault("accent_words", [])
    return script


def generate_script(topic: str | None = None, provider: str = "auto") -> Path:
    cfg = load_json(CONFIG_PATH, {})
    history = load_json(HISTORY_PATH, [])
    episode_num = len(history) + 1
    used_titles = [item.get("title", "") for item in history[-40:]]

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

    if topic:
        topic_line = f"Create today's Short specifically about: {topic}"
    else:
        topic_line = (
            "Pick ONE genuinely astonishing, lesser-known, 100% real fact from science, history, "
            "nature, or space that makes viewers say 'Wait, really?!' and share it."
        )

    avoid_block = ""
    if used_titles:
        avoid_block = "\nDO NOT repeat or overlap with these previously covered topics:\n- " + "\n- ".join(used_titles)

    user_prompt = (
        f"{topic_line}\n"
        f"Today's date: {dt.date.today().isoformat()}\n"
        f"Episode tag: DAILY FACT #{episode_num:02d}\n"
        f"Target total word count: 130–155 words (for 48–58 seconds of voiceover).\n"
        f"{avoid_block}"
    )

    llm_cfg = cfg.get("llm", {})
    if provider == "gemini":
        if not gemini_key:
            raise RuntimeError("GOOGLE_API_KEY or GEMINI_API_KEY is not set.")
        model = llm_cfg.get("gemini_model", "gemini-3.5-flash-lite")
        print(f"Generating script with Gemini ({model})...")
        raw = call_gemini(user_prompt, gemini_key, model)
    elif provider == "openai":
        if not openai_key:
            raise RuntimeError("OPENAI_API_KEY is not set.")
        model = llm_cfg.get("openai_model", "gpt-4o-mini")
        print(f"Generating script with OpenAI ({model})...")
        raw = call_openai(user_prompt, openai_key, model)
    else:
        raise ValueError(f"Unsupported provider: {provider}")

    script = validate_script(extract_json(raw))
    script.setdefault("episode_tag", f"DAILY FACT #{episode_num:02d}")
    script["generated_at"] = dt.datetime.now(dt.timezone.utc).isoformat()
    script["generator"] = provider

    out_path = SCRIPTS_DIR / f"{dt.date.today().isoformat()}_{script['slug']}.json"
    save_json(out_path, script)

    history.append({
        "date": dt.date.today().isoformat(),
        "title": script["title"],
        "slug": script["slug"],
        "category": script["category"],
        "script_path": str(out_path.relative_to(ROOT)),
    })
    save_json(HISTORY_PATH, history)
    print(f"Saved script: {out_path}")
    return out_path


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate a daily Hinglish Shorts script JSON.")
    parser.add_argument("--topic", help="Optional specific topic to write about.")
    parser.add_argument("--provider", choices=["auto", "gemini", "openai"], default="auto")
    args = parser.parse_args()
    try:
        generate_script(topic=args.topic, provider=args.provider)
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")[:400]
        print(f"API HTTP error {exc.code}: {body}", file=sys.stderr)
        sys.exit(1)
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
