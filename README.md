# Daily Hinglish Tech Shorts Factory

Automated end-to-end vertical video pipeline (`1080×1920`, 30 fps) for **technology education & explainers** in natural **Hinglish**, publishing **2 complementary Shorts/Reels per day** via **GitHub Actions** at **1:00 AM IST** (`morning`) and **11:00 AM IST** (`afternoon`).

## Primary Tech Domains (10)
1. Artificial Intelligence & Generative AI
2. Database Management & SQL
3. Software Engineering
4. Data Engineering
5. Data Science & Machine Learning
6. Microsoft Fabric
7. Databricks
8. Cloud Computing & Distributed Systems
9. Data Architecture & Analytics
10. Emerging Technology Concepts

## Stack & Strategy Engine
- **Gemini `gemini-3.5-flash-lite`** (`src/generate_script.py`) — writes a **60–90s** (`130–190` spoken Hinglish words, 7–8 scenes) explainer keeping all tech terms in English, rotating **7 creative styles** (`STORYTELLING`, `CINEMATIC`, `EDUCATIONAL`, `MYTH-BUSTING`, `COMPARISON`, `PROBLEM-SOLUTION`, `ANALOGY-BASED`), natural brand-free CTAs (**no channel name/handle**), and complementary `morning`/`afternoon` pairing.
- **8-Dimension Originality Gate (`PASS` / `REVIEW` / `REJECT`)** — checks topic, core concept, learning objective, hook, storytelling style/angle, analogy/example, key terms, and takeaway against enriched `history.json` (plus real Gemini embedding cosine similarity when available; retries up to 3 candidates on overlap).
- **Optional Gemini Google Search Grounding** — collects real verified `source_urls` for trending/platform topics (Fabric, Databricks, Cloud, GenAI, Emerging Tech); never fabricates URLs.
- **Gemini `gemini-3.8-flash-tts` (`Charon`)** — expressive, human-like Hinglish educator voiceover (with automatic retries and **EdgeTTS** fallback).
- **Whisper (`openai-whisper`)** — extracts real speech timing and aligns clean Romanized Hinglish progressive captions.
- **FFmpeg Mastering** — silence trimming, warm vocal EQ + gentle compression, restrained cut SFX (`sfx_volume: 0.24`), subtle ducked ambient BGM (**`bgm_volume: 0.045`**), normalized to **`-14 LUFS`**.
- **Git-Mirrored 5-Tab Database (no Google Sheets required):**
  - `TRACKER.md` / `tracker.csv` / `tracker.json` → `Content_Log`
  - `content_db/topic_backlog.json` → `Topic_Backlog` (18 seeded topics across all 10 domains)
  - `content_db/content_calendar.json` → `Content_Calendar` (`morning` / `afternoon` pairing log)
  - `content_db/research_references.json` → `Research_References` (verified grounding URLs)
  - `content_db/performance_log.json` → `Performance_Log` (ready for YouTube/Reels analytics)
- **Full Production Package & Upload Kit** — every run outputs:
  - `output/<run_id>.mp4` (full master quality, `CRF 17`, `192 kbps` AAC)
  - `output/<run_id>.srt` (captions)
  - `output/<run_id>_UPLOAD_KIT.txt` (copy-paste title, A/B titles, description, hashtags, pinned comment, keywords)
  - `output/<run_id>_PRODUCTION_KIT.md` (complete A–J package: metadata, hooks, storyboard, visual/sound direction, thumbnail concept ≤ 5 words, 8D originality audit, sources)
  - `output/<run_id>_qc.json` (automated QC report)

## Visual Styles (`--style rotate`)
During `--style rotate`, tech explainers auto-prefer the crisp pure dark-grid **`tech-hybrid-reel`** (never repeating back-to-back) and cycle across **8 distinct `1080×1920` styles**:
1. **`tech-hybrid-reel`** — Pure `#0C0B19` midnight drafting-grid animated diagrams (**no 3D toon mascot**), rotating concept accents, domain mono header, segmented progress rail, progressive white→grey captions, pulsing `hook_impact` node architecture card, and color-coded **Quick Recap** cheat-sheet + natural brand-free CTA pill
2. **`blueprint`** — Prussian blue drafting sheet, dual coordinate grid, cyan schematic callouts
3. **`dark-documentary`** — Matte black radar sweep, contour rings, warm amber accent
4. **`swiss-motion`** — Museum white, 12-column hairline grid, black & vermilion editorial blocks
5. **`halftone-dossier`** — Cream archive paper, Ben-Day halftone dots, rubber stamps
6. **`whiteboard`** — Marker-board dot grid, hand-drawn boxes, highlighter swipes
7. **`vintage-collage`** — Aged parchment, dashed compass rings, muted crimson/olive/brass cards
8. **`neon-glass`** — HyperFrames dark atmospheric glassmorphism with glowing medallions

*(Conditional style `mythic-cinema-reel` remains available manually via `--style mythic-cinema-reel`; `mythic_auto_prefer` is set to `false` since Gemini Image API free-tier quota is `0`.)*

### Automated QC Gate (`src/qc_check.py`)
Every render checks:
- **`NO_LEGACY_BRAND`:** allows natural brand-free CTAs (`Follow for more`, `Save this for your next interview`, etc.) while blocking unsolicited legacy channel names/handles.
- **FX scarcity & pacing:** restrained `impact` SFX and `reveal_twist` beats, `≥ 2.5s` body scenes, no dead-static spans `> 3.0s`, zero blank frames, hero contrast, Shorts UI safe zone, and **`-14 ± 2 LUFS`** / peak `≤ -0.5 dBFS`.

## Split Daily Schedule (GitHub Actions)
Workflow: `.github/workflows/daily-shorts.yml`
- **Slot 1 (`morning`):** `cron: '30 19 * * *'` (**1:00 AM IST**) — Fundamental / Concept / Evergreen
- **Slot 2 (`afternoon`):** `cron: '30 5 * * *'` (**11:00 AM IST**) — Advanced / Comparison / Practical / Trending

*(Note: GitHub Actions free-tier cron schedules can occasionally experience start-time jitter during peak UTC hours.)*

Each run uploads `MP4`, `SRT`, `_UPLOAD_KIT.txt`, `_PRODUCTION_KIT.md`, `_meta.json`, `_qc.json`, `TRACKER.md`, and `tracker.csv` as Actions artifacts (30 days), optionally delivers them to **Telegram**, optionally publishes to **YouTube Shorts**, and auto-commits `history.json`, `tracker.*`, `TRACKER.md`, `content_db/`, and `scripts/`.

## Setup & Secrets (GitHub → Settings → Secrets → Actions)
- **Required:** `GEMINI_RAW_API_KEY`
- **Telegram delivery (active):** `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`
- **YouTube Shorts auto-upload (optional):** `YOUTUBE_CLIENT_ID`, `YOUTUBE_CLIENT_SECRET`, `YOUTUBE_REFRESH_TOKEN` (run `python3 src/get_youtube_token.py --client-id ... --client-secret ...` once locally)

## Local / Manual Usage
```bash
export GEMINI_RAW_API_KEY="your-key-here"
./run_daily.sh --generate --slot morning
./run_daily.sh --generate --slot afternoon --topic "Direct Lake vs Import Mode in Microsoft Fabric"
./run_daily.sh --script scripts/<file>.json --style tech-hybrid-reel
python3 src/tracker.py list
python3 src/tracker.py mark-uploaded <slug> --url "https://youtube.com/shorts/..."
```

## Repo Structure
```
daily-hinglish-shorts/
├── .github/workflows/daily-shorts.yml   # Split 1 AM / 11 AM IST cloud schedule
├── config.json                          # 10 domains, slots, TTS, bgm_volume=0.045, dedup/grounding
├── history.json                         # Enriched 8-dimension originality history
├── TRACKER.md / tracker.csv / .json     # Content_Log dashboard
├── content_db/                          # Git-mirrored roadmap, calendar, research & perf logs
├── run_daily.sh                         # One-command launcher
├── assets/                              # Local GSAP, fonts, royalty-free BGM & SFX
├── scripts/                             # Generated scene-wise JSON scripts
└── src/                                 # Pipeline source modules
```
