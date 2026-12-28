"""Generate expressive human-like Hinglish voiceover (Gemini 3.8 Flash TTS default,
EdgeTTS fallback), align exact word timestamps (Whisper + Romanized alignment or
EdgeTTS WordBoundary), trim dead air, apply warm studio vocal EQ, mix SFX + ducked
ambient BGM, and normalize loudness to -14 LUFS.
"""

from __future__ import annotations

import asyncio
import base64
import json
import os
import re
import subprocess
import time
import urllib.error
import urllib.request
from pathlib import Path

import edge_tts

ROOT = Path(__file__).resolve().parent.parent
BGM_DIR = ROOT / "assets" / "bgm"
SFX_DIR = ROOT / "assets" / "sfx"

_WHISPER_CACHE: dict[str, object] = {}


def ffprobe_duration(path: Path) -> float:
    out = subprocess.check_output(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            str(path),
        ],
        text=True,
    ).strip()
    return float(out)


def get_gemini_key() -> str:
    return (
        os.environ.get("GEMINI_RAW_API_KEY", "").strip()
        or os.environ.get("GOOGLE_API_KEY", "").strip()
        or os.environ.get("GEMINI_API_KEY", "").strip()
    )


def strip_tts_tags(text: str) -> str:
    """Remove inline Gemini TTS vocal tags like <short pause> so captions stay clean."""
    cleaned = re.sub(r"<[^>]+>", " ", text)
    return re.sub(r"\s+", " ", cleaned).strip()


def synth_scene_gemini_tts(
    text: str,
    out_wav: Path,
    api_key: str,
    model: str = "gemini-3.8-flash-tts",
    voice: str = "Charon",
    style: str = "warm, energetic, natural young Indian male YouTube Shorts storyteller, conversational Hinglish",
) -> None:
    """Synthesize expressive studio-grade speech with Gemini 3.8 Flash TTS."""
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    part: dict = {"text": text}
    if style:
        part["speechMetadata"] = {"style": style}
    payload = {
        "contents": [{"parts": [part]}],
        "generationConfig": {
            "responseModalities": ["AUDIO"],
            "speechConfig": {
                "voiceConfig": {
                    "prebuiltVoiceConfig": {"voiceName": voice}
                }
            },
        },
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", "x-goog-api-key": api_key},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=60) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    try:
        inline = data["candidates"][0]["content"]["parts"][0]["inlineData"]
        audio_bytes = base64.b64decode(inline["data"])
    except (KeyError, IndexError) as exc:
        raise RuntimeError(f"Unexpected Gemini TTS response: {json.dumps(data)[:400]}") from exc
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    out_wav.write_bytes(audio_bytes)


async def synth_scene_edgetts(
    text: str,
    out_mp3: Path,
    voice: str,
    rate: str,
    pitch: str,
    volume: str,
) -> list[dict]:
    """Synthesize speech via EdgeTTS and capture exact WordBoundary timestamps."""
    clean_text = strip_tts_tags(text)
    comm = edge_tts.Communicate(
        clean_text,
        voice=voice,
        rate=rate,
        pitch=pitch,
        volume=volume,
        boundary="WordBoundary",
    )
    words: list[dict] = []
    out_mp3.parent.mkdir(parents=True, exist_ok=True)
    with open(out_mp3, "wb") as f:
        async for chunk in comm.stream():
            if chunk["type"] == "audio":
                f.write(chunk["data"])
            elif chunk["type"] == "WordBoundary":
                start = chunk["offset"] / 1e7
                dur = chunk["duration"] / 1e7
                word = chunk["text"].strip()
                if word:
                    words.append({
                        "word": word,
                        "start": round(start, 3),
                        "end": round(start + max(0.05, dur), 3),
                    })
    return words


def load_whisper_model(model_name: str):
    if model_name not in _WHISPER_CACHE:
        import whisper

        print(f"Loading local Whisper model ({model_name}) for word-level caption sync...")
        _WHISPER_CACHE[model_name] = whisper.load_model(model_name)
    return _WHISPER_CACHE[model_name]


def transcribe_with_whisper(audio_path: Path, model_name: str = "base", language: str | None = None) -> list[dict]:
    """Extract word-level timestamps using local OpenAI Whisper."""
    model = load_whisper_model(model_name)
    kwargs = {"word_timestamps": True, "fp16": False, "verbose": False}
    if language:
        kwargs["language"] = language
    result = model.transcribe(str(audio_path), **kwargs)
    words: list[dict] = []
    for seg in result.get("segments", []):
        for w in seg.get("words", []):
            token = w.get("word", "").strip()
            if token:
                words.append({
                    "word": token,
                    "start": round(float(w["start"]), 3),
                    "end": round(float(w["end"]), 3),
                })
    return words


def align_script_words_to_timestamps(script_text: str, spoken_words: list[dict], clip_dur: float) -> list[dict]:
    """Project exact speech timing from Whisper onto clean Romanized Hinglish script words.

    Preserves clean Romanized spelling (no Devanagari drift) while tracking real speech pauses
    and pacing accurately across the full scene clip.
    """
    tokens = strip_tts_tags(script_text).split()
    if not tokens:
        return []

    if not spoken_words:
        # Pure proportional fallback weighted by token character length
        weights = [max(2, len(t)) for t in tokens]
        total_w = float(sum(weights))
        cur = 0.0
        out = []
        for t, w in zip(tokens, weights):
            dur = max(0.08, clip_dur * (w / total_w))
            out.append({"word": t, "start": round(cur, 3), "end": round(min(clip_dur, cur + dur), 3)})
            cur += dur
        return out

    # Use Whisper's real speech span + per-word timing envelope mapped monotonically
    speech_start = max(0.0, spoken_words[0]["start"])
    speech_end = min(clip_dur, max(spoken_words[-1]["end"], speech_start + 0.25))
    n_tok = len(tokens)
    n_spk = len(spoken_words)

    # Character-weighted cumulative positions match spoken syllable rhythm even when
    # Whisper splits/merges Hindi words differently from Romanized script tokens
    tok_weights = [max(2, len(re.sub(r"[^a-zA-Z0-9]", "", t))) for t in tokens]
    tok_cum = [0.0]
    for w in tok_weights:
        tok_cum.append(tok_cum[-1] + w)
    tok_total = tok_cum[-1] or 1.0

    spk_durs = [max(0.05, sw["end"] - sw["start"]) for sw in spoken_words]
    spk_points: list[tuple[float, float]] = [(0.0, speech_start)]
    acc = 0.0
    tot_spk = sum(spk_durs) or 1.0
    for sw, d in zip(spoken_words, spk_durs):
        acc += d
        spk_points.append((acc / tot_spk, sw["end"]))
    spk_points[-1] = (1.0, speech_end)

    def interp_time(frac: float) -> float:
        frac = max(0.0, min(1.0, frac))
        for i in range(1, len(spk_points)):
            f0, t0 = spk_points[i - 1]
            f1, t1 = spk_points[i]
            if frac <= f1:
                if f1 == f0:
                    return t1
                alpha = (frac - f0) / (f1 - f0)
                return t0 + alpha * (t1 - t0)
        return speech_end

    # Exact 1:1 shortcut when token counts match closely
    if n_tok == n_spk:
        return [
            {
                "word": t,
                "start": round(max(0.0, sw["start"]), 3),
                "end": round(min(clip_dur, max(sw["start"] + 0.05, sw["end"])), 3),
            }
            for t, sw in zip(tokens, spoken_words)
        ]

    aligned: list[dict] = []
    for i, t in enumerate(tokens):
        s_t = interp_time(tok_cum[i] / tok_total)
        e_t = interp_time(tok_cum[i + 1] / tok_total)
        aligned.append({
            "word": t,
            "start": round(max(0.0, s_t), 3),
            "end": round(min(clip_dur, max(s_t + 0.06, e_t)), 3),
        })
    return aligned


def trim_silence_and_convert(in_audio: Path, out_wav: Path) -> tuple[float, float]:
    """Trim leading/trailing dead air conservatively so natural breaths remain intact."""
    raw_dur = ffprobe_duration(in_audio)
    tmp_wav = out_wav.with_suffix(".raw.wav")
    subprocess.run(
        ["ffmpeg", "-y", "-i", str(in_audio), "-ar", "44100", "-ac", "2", str(tmp_wav)],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    proc = subprocess.run(
        [
            "ffmpeg",
            "-i",
            str(tmp_wav),
            "-af",
            "silencedetect=noise=-46dB:d=0.06",
            "-f",
            "null",
            "-",
        ],
        capture_output=True,
        text=True,
    )
    lead_trim = 0.0
    for line in proc.stderr.splitlines():
        if "silence_start: 0" in line:
            continue
        if "silence_end:" in line and lead_trim == 0.0:
            try:
                val = float(line.split("silence_end:")[1].split("|")[0].strip())
                if val < 1.0:
                    lead_trim = max(0.0, val - 0.04)
            except ValueError:
                pass
            break

    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-ss",
            f"{lead_trim:.3f}",
            "-i",
            str(tmp_wav),
            "-af",
            "highpass=f=65,areverse,silenceremove=start_periods=1:start_threshold=-48dB:start_silence=0.06,areverse",
            "-ar",
            "44100",
            "-ac",
            "2",
            str(out_wav),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    tmp_wav.unlink(missing_ok=True)
    new_dur = ffprobe_duration(out_wav)
    if new_dur < max(0.3, raw_dur * 0.35):
        subprocess.run(
            ["ffmpeg", "-y", "-i", str(in_audio), "-ar", "44100", "-ac", "2", str(out_wav)],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        return 0.0, ffprobe_duration(out_wav)
    return lead_trim, new_dur


def fmt_srt_time(seconds: float) -> str:
    ms = int(round(max(0.0, seconds) * 1000))
    hrs, rem = divmod(ms, 3_600_000)
    mins, rem = divmod(rem, 60_000)
    secs, ms = divmod(rem, 1000)
    return f"{hrs:02d}:{mins:02d}:{secs:02d},{ms:03d}"


def group_caption_chunks(words: list[dict], max_words: int = 4, max_chars: int = 23) -> list[dict]:
    """Group word timestamps into punchy mobile-friendly caption chunks (2-4 words)."""
    chunks: list[dict] = []
    current: list[dict] = []
    for w in words:
        if not current:
            current.append(w)
            continue
        prev = current[-1]
        gap = w["start"] - prev["end"]
        proj_chars = sum(len(x["word"]) for x in current) + len(current) + len(w["word"])
        punct_break = prev["word"].endswith((".", "?", "!", "—"))
        if len(current) >= max_words or proj_chars > max_chars or gap > 0.45 or punct_break:
            chunks.append({
                "start": current[0]["start"],
                "end": current[-1]["end"],
                "words": current,
            })
            current = [w]
        else:
            current.append(w)
    if current:
        chunks.append({
            "start": current[0]["start"],
            "end": current[-1]["end"],
            "words": current,
        })
    return chunks


def write_srt(chunks: list[dict], srt_path: Path) -> None:
    lines: list[str] = []
    for i, ch in enumerate(chunks, start=1):
        text = " ".join(w["word"] for w in ch["words"])
        lines.append(str(i))
        lines.append(f"{fmt_srt_time(ch['start'])} --> {fmt_srt_time(ch['end'])}")
        lines.append(text)
        lines.append("")
    srt_path.write_text("\n".join(lines), encoding="utf-8")


def build_audio_pipeline(
    script: dict,
    work_dir: Path,
    cfg: dict,
    voice_override: str | None = None,
    caption_engine_override: str | None = None,
    tts_engine_override: str | None = None,
) -> dict:
    """Create complete voiceover, timeline JSON, SFX/BGM master mix, and SRT captions."""
    tts_cfg = cfg.get("tts", {})
    audio_cfg = cfg.get("audio", {})

    gemini_key = get_gemini_key()
    tts_engine = tts_engine_override or tts_cfg.get("engine", "gemini")
    if tts_engine == "gemini" and not gemini_key:
        print("WARN: No Gemini API key found; falling back to EdgeTTS.")
        tts_engine = "edgetts"

    gemini_model = tts_cfg.get("gemini_model", "gemini-3.8-flash-tts")
    gemini_voice = voice_override if (tts_engine == "gemini" and voice_override) else tts_cfg.get("gemini_voice", "Charon")
    gemini_style = tts_cfg.get(
        "gemini_style",
        "warm, energetic, natural young Indian male YouTube Shorts storyteller, conversational Hinglish, human rhythm",
    )

    edge_voice = voice_override if (tts_engine == "edgetts" and voice_override) else tts_cfg.get("voice", "hi-IN-MadhurNeural")
    fallback_voice = tts_cfg.get("fallback_voice", "en-IN-PrabhatNeural")
    rate = tts_cfg.get("rate", "+2%")
    pitch = tts_cfg.get("pitch", "+0Hz")
    volume = tts_cfg.get("volume", "+0%")

    caption_engine = caption_engine_override or audio_cfg.get("caption_engine", "auto")
    if caption_engine == "auto":
        caption_engine = "whisper" if tts_engine == "gemini" else "edgetts"
    whisper_model = audio_cfg.get("whisper_model", "base")

    lead_in = float(audio_cfg.get("hook_lead_in_sec", 0.06))
    pad_after = float(audio_cfg.get("scene_pad_after_sec", 0.14))
    outro_hold = float(audio_cfg.get("outro_hold_sec", 0.55))
    bgm_vol = float(audio_cfg.get("bgm_volume", 0.10))
    sfx_vol = float(audio_cfg.get("sfx_volume", 0.30))
    target_lufs = float(audio_cfg.get("target_lufs", -14.0))

    vo_dir = work_dir / "vo"
    vo_dir.mkdir(parents=True, exist_ok=True)

    scenes_out: list[dict] = []
    all_words: list[dict] = []
    sfx_events: list[tuple[str, float]] = []
    vo_clips: list[tuple[Path, float]] = []

    cursor = 0.0
    scenes = script["scenes"]
    active_voice_label = f"{gemini_model}:{gemini_voice}" if tts_engine == "gemini" else edge_voice
    print(f"Synthesizing {len(scenes)} scenes with {tts_engine.upper()} ({active_voice_label}) [captions={caption_engine}]...")

    for idx, scene in enumerate(scenes):
        sid = scene["id"]
        clean_wav = vo_dir / f"scene_{sid:02d}.wav"
        narration = scene["narration"].strip()
        used_edgetts_words: list[dict] = []
        lead_trim = 0.0

        if idx > 0:
            time.sleep(0.55)

        if tts_engine == "gemini":
            raw_wav = vo_dir / f"scene_{sid:02d}_raw.wav"
            # Subtle per-scene emotional arc while keeping speaker identity stable
            tpl = scene.get("template", "fact_card")
            scene_style = gemini_style
            if tpl == "hook_impact":
                scene_style = gemini_style + ", intrigued and energetic opening hook"
            elif tpl == "reveal_twist":
                scene_style = gemini_style + ", amazed, punchy reveal"
            elif tpl == "cta_outro":
                scene_style = gemini_style + ", friendly, upbeat closing"

            tts_models = [gemini_model]
            for fb_model in ("gemini-3.8-flash-lite-tts", "gemini-2.5-flash-preview-tts"):
                if fb_model not in tts_models:
                    tts_models.append(fb_model)

            ok = False
            last_exc: Exception | None = None
            for tm in tts_models:
                for attempt, delay in enumerate([0.0, 2.0, 5.0], start=1):
                    if delay > 0:
                        print(f"  RETRY {attempt}/3 for scene {sid} ({tm}) after {delay:.1f}s...")
                        time.sleep(delay)
                    try:
                        synth_scene_gemini_tts(
                            text=narration,
                            out_wav=raw_wav,
                            api_key=gemini_key,
                            model=tm,
                            voice=gemini_voice,
                            style=scene_style,
                        )
                        if tm != gemini_model:
                            print(f"  INFO: scene {sid} synthesized via fallback Gemini TTS ({tm})")
                        ok = True
                        break
                    except urllib.error.HTTPError as exc:
                        last_exc = exc
                        if exc.code in (429, 404):
                            print(f"  WARN: {tm} returned HTTP {exc.code}; trying next TTS model...")
                            break
                    except Exception as exc:
                        last_exc = exc
                if ok:
                    break

            if ok:
                lead_trim, clip_dur = trim_silence_and_convert(raw_wav, clean_wav)
            else:
                print(f"  WARN: Gemini TTS failed on scene {sid} ({last_exc}); falling back to EdgeTTS {edge_voice}")
                raw_mp3 = vo_dir / f"scene_{sid:02d}.mp3"
                fb_words = None
                for e_att, e_del in enumerate([0.0, 1.5, 3.0, 5.5, 8.0], start=1):
                    if e_del > 0:
                        print(f"  RETRY {e_att}/5 EdgeTTS fallback scene {sid} after {e_del:.1f}s...")
                        time.sleep(e_del)
                    try:
                        fb_words = asyncio.run(
                            synth_scene_edgetts(narration, raw_mp3, edge_voice, rate, pitch, volume)
                        )
                        break
                    except Exception:
                        pass
                if fb_words is None:
                    time.sleep(2.0)
                    fb_words = asyncio.run(
                        synth_scene_edgetts(narration, raw_mp3, fallback_voice, rate, pitch, volume)
                    )
                used_edgetts_words = fb_words
                lead_trim, clip_dur = trim_silence_and_convert(raw_mp3, clean_wav)
        else:
            raw_mp3 = vo_dir / f"scene_{sid:02d}.mp3"
            words_res = None
            last_exc = None
            for attempt, delay in enumerate([0.0, 1.5, 3.0, 5.5, 8.0], start=1):
                if delay > 0:
                    print(f"  RETRY {attempt}/5 for scene {sid} ({edge_voice}) after {delay:.1f}s...")
                    time.sleep(delay)
                try:
                    words_res = asyncio.run(
                        synth_scene_edgetts(narration, raw_mp3, edge_voice, rate, pitch, volume)
                    )
                    break
                except Exception as exc:
                    last_exc = exc
            if words_res is None:
                print(f"  WARN: {edge_voice} failed on scene {sid} ({last_exc}); retrying with {fallback_voice}")
                time.sleep(2.0)
                words_res = asyncio.run(
                    synth_scene_edgetts(narration, raw_mp3, fallback_voice, rate, pitch, volume)
                )
            used_edgetts_words = words_res
            lead_trim, clip_dur = trim_silence_and_convert(raw_mp3, clean_wav)

        scene_lead = lead_in if idx == 0 else 0.06
        scene_tail = outro_hold if idx == len(scenes) - 1 else pad_after
        scene_start = cursor
        vo_start = scene_start + scene_lead
        scene_dur = scene_lead + clip_dur + scene_tail
        scene_end = scene_start + scene_dur

        if caption_engine == "whisper" and not used_edgetts_words:
            # Transcribe locally with Whisper to capture real human speech rhythm & pauses,
            # then project timestamps cleanly onto our Romanized Hinglish narration text.
            raw_whisper = transcribe_with_whisper(clean_wav, model_name=whisper_model, language="hi")
            aligned = align_script_words_to_timestamps(narration, raw_whisper, clip_dur)
            shifted_words = [
                {
                    "word": w["word"],
                    "start": round(vo_start + w["start"], 3),
                    "end": round(vo_start + max(w["start"] + 0.05, w["end"]), 3),
                    "scene_id": sid,
                }
                for w in aligned
            ]
        else:
            shifted_words = [
                {
                    "word": w["word"],
                    "start": round(vo_start + max(0.0, w["start"] - lead_trim), 3),
                    "end": round(vo_start + max(0.05, w["end"] - lead_trim), 3),
                    "scene_id": sid,
                }
                for w in used_edgetts_words
            ]
            for w in shifted_words:
                w["start"] = min(w["start"], round(vo_start + clip_dur - 0.05, 3))
                w["end"] = min(max(w["end"], w["start"] + 0.05), round(vo_start + clip_dur + 0.04, 3))

        sfx_name = scene.get("sfx", "whoosh" if idx > 0 else "impact")
        if sfx_name and sfx_name != "none":
            sfx_time = max(0.0, scene_start - (0.04 if sfx_name == "whoosh" else 0.0))
            sfx_events.append((sfx_name, round(sfx_time, 3)))

        vo_clips.append((clean_wav, vo_start))
        all_words.extend(shifted_words)

        enriched = dict(scene)
        enriched.update({
            "start": round(scene_start, 3),
            "end": round(scene_end, 3),
            "duration": round(scene_dur, 3),
            "vo_start": round(vo_start, 3),
            "vo_duration": round(clip_dur, 3),
            "words": shifted_words,
        })
        scenes_out.append(enriched)
        print(f"  scene {sid:02d} [{scene['template']:<13}] {scene_start:5.2f}s -> {scene_end:5.2f}s ({len(shifted_words)} words)")
        cursor = scene_end

    total_duration = round(cursor, 3)

    # Mix voiceover (warm studio EQ + gentle dynamics) + SFX + ducked ambient BGM
    bgm_name = script.get("bgm", "wonder")
    bgm_path = BGM_DIR / f"{bgm_name}.mp3"
    if not bgm_path.exists():
        bgm_path = BGM_DIR / "wonder.mp3"

    inputs = ["-i", str(bgm_path)]
    filter_parts: list[str] = []
    mix_labels: list[str] = []

    fade_out_start = max(0.1, total_duration - 1.5)
    filter_parts.append(
        f"[0:a]aloop=loop=-1:size=2e+09,atrim=0:{total_duration:.3f},"
        f"lowpass=f=3600,volume={bgm_vol:.3f},"
        f"afade=t=in:st=0:d=0.45,afade=t=out:st={fade_out_start:.3f}:d=1.5[bgm]"
    )
    mix_labels.append("[bgm]")

    vo_labels: list[str] = []
    next_idx = 1
    for clip_path, start_s in vo_clips:
        inputs.extend(["-i", str(clip_path)])
        delay_ms = int(round(start_s * 1000))
        lbl = f"[vo{next_idx}]"
        filter_parts.append(f"[{next_idx}:a]adelay={delay_ms}|{delay_ms},volume=1.0{lbl}")
        vo_labels.append(lbl)
        next_idx += 1

    # Warm human podcast/studio vocal chain (gentle warmth + presence + soft glue compression)
    vocal_fx = (
        "equalizer=f=175:width_type=o:width=1.2:g=1.8,"
        "equalizer=f=3200:width_type=o:width=1.4:g=1.4,"
        "treble=g=1.2:f=9500,"
        "acompressor=threshold=-22dB:ratio=2.2:attack=15:release=180:makeup=1.4"
    )
    if len(vo_labels) == 1:
        filter_parts.append(f"{vo_labels[0]}{vocal_fx}[vobus]")
    else:
        filter_parts.append(
            f"{''.join(vo_labels)}amix=inputs={len(vo_labels)}:normalize=0:dropout_transition=0,"
            f"{vocal_fx}[vobus]"
        )
    mix_labels.append("[vobus]")

    sfx_labels: list[str] = []
    for sfx_name, sfx_t in sfx_events:
        sfx_file = SFX_DIR / f"{sfx_name}.wav"
        if not sfx_file.exists():
            continue
        inputs.extend(["-i", str(sfx_file)])
        delay_ms = int(round(sfx_t * 1000))
        lbl = f"[sfx{next_idx}]"
        vol = sfx_vol * (0.80 if sfx_name == "whoosh" else 1.0)
        filter_parts.append(f"[{next_idx}:a]adelay={delay_ms}|{delay_ms},volume={vol:.3f}{lbl}")
        sfx_labels.append(lbl)
        next_idx += 1

    if sfx_labels:
        mix_labels.extend(sfx_labels)

    filter_parts.append(
        f"{''.join(mix_labels)}amix=inputs={len(mix_labels)}:normalize=0:dropout_transition=0,"
        f"atrim=0:{total_duration:.3f},"
        f"loudnorm=I={target_lufs}:TP=-1.5:LRA=11,"
        f"alimiter=limit=0.95[outa]"
    )

    master_mp3 = work_dir / "master_audio.mp3"
    cmd = [
        "ffmpeg",
        "-y",
        *inputs,
        "-filter_complex",
        ";".join(filter_parts),
        "-map",
        "[outa]",
        "-ar",
        "44100",
        "-ac",
        "2",
        "-codec:a",
        "libmp3lame",
        "-b:a",
        "192k",
        str(master_mp3),
    ]
    print("Applying studio vocal EQ, mixing SFX + BGM, and normalizing to -14 LUFS...")
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)

    caption_chunks: list[dict] = []
    for s in scenes_out:
        caption_chunks.extend(group_caption_chunks(s["words"], max_words=4, max_chars=23))

    srt_path = work_dir / "captions.srt"
    write_srt(caption_chunks, srt_path)

    timeline = {
        "title": script["title"],
        "slug": script["slug"],
        "category": script.get("category", "science"),
        "episode_tag": script.get("episode_tag", "DAILY FACT"),
        "bgm": bgm_name,
        "tts_engine": tts_engine,
        "voice": active_voice_label,
        "caption_engine": caption_engine,
        "total_duration": total_duration,
        "master_audio": str(master_mp3),
        "srt_path": str(srt_path),
        "scenes": scenes_out,
        "captions": caption_chunks,
    }
    timeline_path = work_dir / "timeline.json"
    timeline_path.write_text(json.dumps(timeline, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Master audio ready: {master_mp3.name} ({total_duration:.2f}s, {len(caption_chunks)} caption chunks)")
    return timeline
