# Daily Hinglish Shorts Factory

Automated end-to-end vertical video pipeline (`1080×1920`, 30 fps) for **interesting facts, science, history & mysteries** in **Hinglish**, scheduled daily via **GitHub Actions** at **4:00 AM IST**.

## Stack
- **Gemini `gemini-3.5-flash-lite`** — writes a fresh daily 6–8 scene Hinglish script with topic deduplication (`history.json`), viral titles, A/B titles, SEO description, 12–15 hashtags, pinned comment, and keywords.
- **Gemini `gemini-3.8-flash-tts` (`Charon`)** — expressive, human-like Hinglish storytelling voiceover (with automatic retries and **EdgeTTS** fallback).
- **Whisper (`openai-whisper`)** — extracts real speech rhythm & word timing from the generated audio and projects timestamps onto clean Romanized Hinglish captions.
- **FFmpeg** — tight silence trimming, warm studio vocal EQ + gentle compression, cut SFX, ducked ambient BGM, and `-14 LUFS` loudness normalization.
- **HyperFrames** — kinetic HTML/CSS/GSAP motion graphics, 7 rotating scene templates (`hook_impact`, `timeline_year`, `split_compare`, `big_stat`, `fact_card`, `reveal_twist`, `cta_outro`), animated SVG icons, flash cuts, progress bar, and karaoke captions inside Shorts/Reels safe zones.
- **Tracker & Upload Kit** — logs every run (`READY` / `FAILED` / `UPLOADED`) into `TRACKER.md`, `tracker.csv`, and `tracker.json`, and generates a copy-paste `output/<run_id>_UPLOAD_KIT.txt`.

## Daily Rotating Visual Styles (`--style rotate`)
Every day's Short automatically cycles through **8 distinct 1080×1920 visual styles** (never repeating back-to-back), logged in `TRACKER.md`:
1. **`halftone-dossier`** — Cream archive paper, rotated Ben-Day halftone dots, rubber stamps, diagonal dot wipes
2. **`dark-documentary`** — Matte black radar sweep, contour rings, cold echoes, warm amber target accent
3. **`swiss-motion`** — Museum white, 12-column hairline grid, stark black & vermilion editorial blocks
4. **`vintage-collage`** — Aged parchment, dashed compass rings, muted crimson/olive/brass taped cards
5. **`blueprint`** — Prussian blue drafting sheet, dual coordinate grid, cyan schematic callouts
6. **`whiteboard`** — Marker-board dot grid, hand-drawn line-boil boxes, highlighter swipes
7. **`neon-glass`** — HyperFrames dark atmospheric glassmorphism with glowing medallions
8. **`tech-hybrid-reel`** — Alternates warm sunset `Three.js` toon-shaded 3D mascot cutaways (vendored offline in `assets/vendor/`) with `#0C0B19` midnight-grid color-coded diagrams, segmented progress rail, progressive white→grey subtitles, and a color-coded Recap cheat-sheet table (auto-preferred for tech/system-design/process topics)

All rendered outputs are encoded at **full master quality** (`CRF 17` / `high`, `192 kbps` AAC, `+faststart`, no bitrate cap) for sharp uploads to YouTube Shorts, Instagram Reels, and Facebook Reels. Pass `--max-mb 18` only if you want a smaller preview file.

### Special Conditional Style: `mythic-cinema-reel` (`24 fps` Letterboxed Cinema)
- **Layout:** `#090A19` midnight letterbox bars, persistent cream (`#F5F0E4`) + gold (`#EEC649`) italic hook title, edge-to-edge **`4:3` (`1080×813`) animated window**, minimalist single-line subtitles, burnt-orange/cream **`● SOURCE`** citation pill, mist/embers/shake/shockwave overlays, blurred chapter card, and a clean brand-free closing fade.
- **Smart suitability gate (`mythic_auto_prefer: true`):** During `--style rotate`, the pipeline automatically picks `mythic-cinema-reel` **only when the script genuinely fits** mythology, folklore, epics, temples, warriors, or ancient mysteries (never repeating back-to-back). Modern science, tech, biology, or space-data topics automatically stay on the 7 graphic styles.
- **Quota Note (important):** Automatic daily generation of `4:3` cel-shaded anime keyframe plates calls Gemini Image API (`gemini-3.1-flash-image` / `gemini-3.1-flash-lite-image`). **On the free tier, Google AI Studio returns `HTTP 429` (image generation quota = 0).** To enable live daily anime plates:
  1. Enable **paid billing** on your Google AI Studio project for `GEMINI_RAW_API_KEY`, **or**
  2. Supply pre-staged `4:3` images locally with `--style mythic-cinema-reel --plates-dir path/to/plates/`.
  3. Whenever image quota is unavailable, the pipeline **logs the quota note** inside `_UPLOAD_KIT.txt` / `_meta.json` and **falls back cleanly to `dark-documentary`** so daily scheduled runs never fail.

### Automated QC Gate (`src/qc_check.py`)
Every daily render automatically runs quality rules adapted from `anything2explainer` (writing `output/<run_id>_qc.json` and adding **`QC SUMMARY:`** to `_UPLOAD_KIT.txt`):
- **Brand-free / Zero-CTA check:** flags any leftover channel name or like/follow/subscribe/comment/share phrasing.
- **FX scarcity:** camera shake & white flash capped strictly to the **hook** and **first climax (`reveal_twist`)** beat (`≤ 2` heavy bursts per film); warns on excessive `impact` SFX.
- **Settle hold & motion rhythm:** `camPush` eases into a **`~1.0s` steady settle hold** before every cut, and QC checks that no dead-static span exceeds **`3.0s`** (`2 fps` frame diff check).
- **Hero contrast, blank frames & Shorts safe zone:** verifies strong hero contrast (`y: 18%–68%`), zero accidental black frames, bottom UI clearance (`y: 86%–100%`), and audio mastering (**`-14 ± 2 LUFS`**, true peak **`≤ -0.5 dBFS`**).

## Setup (GitHub Actions Daily Automation)
1. Go to **Settings → Secrets and variables → Actions → New repository secret**.
2. Add **`GEMINI_RAW_API_KEY`** with your Google AI Studio API key.
3. The workflow in `.github/workflows/daily-shorts.yml` runs automatically every day at **4:00 AM IST (`22:30 UTC`)**:
   - Generates the fresh script, voiceover, MP4, `.srt` captions, and `_UPLOAD_KIT.txt`.
   - Uploads them as downloadable **Actions Artifacts** (retained 30 days).
   - Commits updated `history.json`, `TRACKER.md`, `tracker.csv`, `tracker.json`, and `scripts/` back to the repo.
4. You can also run it on demand from the **Actions → Daily Hinglish Short Generator → Run workflow** button (with optional custom `topic`, `voice`, `upload_youtube`, and `youtube_privacy`).

## Auto-Upload to YouTube Shorts (Optional)
Once these 3 GitHub Actions secrets are added, every daily run automatically publishes to YouTube Shorts, posts the first comment, and logs the live `https://youtube.com/shorts/...` URL in `TRACKER.md`:
1. In [Google Cloud Console](https://console.cloud.google.com/), create/select a project and enable **YouTube Data API v3**.
2. Go to **Google Auth platform / OAuth consent screen** → choose **External** → add your YouTube Google account as a **Test user**.
3. Go to **Credentials → Create Credentials → OAuth client ID → Desktop app**, then copy your **Client ID** and **Client Secret** (or download `client_secret.json`).
4. Run this once on your own computer (opens browser sign-in):
   ```bash
   python3 src/get_youtube_token.py --client-id YOUR_ID --client-secret YOUR_SECRET
   ```
   *(If you only want upload permission without auto-posting the first comment, add `--upload-only`.)*
5. Save the printed values under **GitHub Repo → Settings → Secrets and variables → Actions**:
   - `YOUTUBE_CLIENT_ID`
   - `YOUTUBE_CLIENT_SECRET`
   - `YOUTUBE_REFRESH_TOKEN`

Test safely anytime via **Run workflow** with `youtube_privacy = private` before switching to `public`.

## Telegram Delivery (Optional)
Automatically receives the **video MP4**, the **`_UPLOAD_KIT.txt` notepad file**, and a **copy-paste summary message** (title, alt titles, description, hashtags, and YouTube link if uploaded) in your Telegram:
1. Open **@BotFather** in Telegram → send `/newbot` → copy the bot token.
2. Open your new bot and tap **Start** (so it's allowed to message you).
3. Message **@userinfobot** to copy your numeric **Chat ID**.
4. Add both secrets under **GitHub Repo → Settings → Secrets and variables → Actions**:
   - `TELEGRAM_BOT_TOKEN`
   - `TELEGRAM_CHAT_ID`

*(If a master MP4 ever exceeds Telegram's 50 MB Bot API cap, `send_telegram.py` makes a temporary ~42 MB copy strictly for Telegram without touching the full-quality master.)*

## Local / Manual Usage
```bash
# Generate and render a brand-new Short
export GEMINI_RAW_API_KEY="your-key-here"
./run_daily.sh --generate

# Custom topic & voice (Charon, Puck, Orus, Fenrir, Kore, Aoede)
./run_daily.sh --generate --topic "Harappan drainage system mystery" --voice Puck

# Render from an existing script JSON (no LLM call)
./run_daily.sh --script scripts/sample_blood_falls.json

# View tracker & mark a Short as uploaded
python3 src/tracker.py list
python3 src/tracker.py mark-uploaded brain-time-delay --url "https://youtube.com/shorts/..."
```

## Repo Structure
```
daily-hinglish-shorts/
├── .github/workflows/daily-shorts.yml   # Daily 4:00 AM IST cloud schedule
├── config.json                          # Voice, TTS style, FPS, quality, BGM/SFX levels
├── history.json                         # Topic deduplication history
├── TRACKER.md / tracker.csv / .json     # Generation & upload status tracker
├── run_daily.sh                         # One-command launcher
├── assets/                              # Local GSAP, fonts, royalty-free BGM & SFX
├── scripts/                             # Generated scene-wise JSON scripts
└── src/                                 # Pipeline source modules
```
