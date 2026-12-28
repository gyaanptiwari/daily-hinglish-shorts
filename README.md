# Daily Hinglish Shorts Factory

Automated end-to-end vertical video pipeline (`1080×1920`, 30 fps) for **interesting facts, science, history & mysteries** in **Hinglish** (45–60s, 6–8 scenes) using:

- **Gemini / OpenAI API** — auto-writes a fresh daily scene-wise JSON script with topic deduplication (`history.json`)
- **EdgeTTS** (`hi-IN-MadhurNeural` default) — energetic Hinglish voiceover + exact word-boundary timestamps
- **Whisper** (`openai-whisper`) — optional local transcription/word-timing engine (`--caption-engine whisper`)
- **FFmpeg** — tight silence trimming, SFX cut hits, ducked ambient BGM mixing, and `-14 LUFS` broadcast loudness normalization
- **HyperFrames** — kinetic HTML/CSS/GSAP motion graphics, 7 rotating scene templates, flash cuts, progress bar, animated SVG icons, and word-by-word karaoke captions

## Folder Layout

```
daily-shorts/
├── config.json           # Defaults: voice, rate, FPS, quality, BGM/SFX volume, LLM model
├── history.json          # Tracks past topics so daily Shorts never repeat
├── run_daily.sh          # One-command launcher (cron-ready)
├── assets/               # Local GSAP, Space Grotesk/Poppins/Devanagari fonts, royalty-free BGM & SFX
├── scripts/              # Daily generated scene-wise JSON scripts
├── projects/             # Generated HyperFrames projects & audio work files
├── output/               # Final MP4 videos, .srt captions, and _meta.json upload info
└── src/
    ├── generate_script.py
    ├── generate_audio.py
    ├── build_composition.py
    ├── make_assets.py
    └── run_daily.py
```

## Quick Commands

### 1. Render a fresh AI-generated daily Short
Set `GEMINI_API_KEY` (or `OPENAI_API_KEY`) in your environment or `.env`, then run:

```bash
./run_daily.sh --generate
```

Optional topic:
```bash
./run_daily.sh --generate --topic "Harappan drainage system mystery"
```

### 2. Render from an existing JSON script (no API key needed)
```bash
./run_daily.sh --script scripts/sample_blood_falls.json
```

### 3. Useful options
- `--voice hi-IN-SwaraNeural` (female Hindi/Hinglish) or `en-IN-PrabhatNeural` (Indian English male)
- `--caption-engine whisper` (use local OpenAI Whisper word timestamps instead of EdgeTTS boundaries)
- `--quality draft` (faster preview render) / `--quality standard` / `--quality high`
- `--snapshot` (save PNG QA frames of key moments)

## Daily Automation (Cron)

Inside this VM, add a cron entry (e.g. daily at 9:00 AM IST = `03:30 UTC`):

```bash
30 3 * * * /home/antigravity/daily-shorts/run_daily.sh --generate >> /home/antigravity/daily-shorts/output/cron.log 2>&1
```

## Customization

Edit `config.json` to change:
- `channel_name` and `channel_handle` (shown in top corner & CTA outro)
- `tts.voice` / `tts.rate`
- `audio.bgm_volume`, `audio.sfx_volume`, `audio.target_lufs`
- `video.fps` / `video.quality`
