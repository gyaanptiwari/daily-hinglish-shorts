"""Generate royalty-free ambient science/history BGM loops and cut SFX locally.

Uses numpy + Python wave + FFmpeg so zero external downloads or licensing issues exist.
"""

from __future__ import annotations

import os
import subprocess
import wave
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
BGM_DIR = ROOT / "assets" / "bgm"
SFX_DIR = ROOT / "assets" / "sfx"
SR = 44100


def write_wav(path: Path, samples: np.ndarray, sr: int = SR) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    peak = np.max(np.abs(samples))
    if peak > 0:
        samples = samples / peak * 0.88
    pcm = np.clip(samples * 32767.0, -32768, 32767).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(2 if pcm.ndim == 2 else 1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())


def lowpass_smooth(x: np.ndarray, win: int) -> np.ndarray:
    if win <= 1:
        return x
    kernel = np.ones(win, dtype=np.float64) / win
    if x.ndim == 2:
        return np.column_stack([np.convolve(x[:, c], kernel, mode="same") for c in range(x.shape[1])])
    return np.convolve(x, kernel, mode="same")


def generate_sfx_whoosh() -> Path:
    dur = 0.34
    n = int(SR * dur)
    t = np.linspace(0, dur, n, endpoint=False)
    rng = np.random.default_rng(42)
    noise = rng.normal(0, 1, n)
    # Band-swept feel via two smoothed layers blended across time
    low = lowpass_smooth(noise, 48)
    mid = lowpass_smooth(noise, 14)
    high = noise - lowpass_smooth(noise, 6)
    sweep = np.sin(np.pi * (t / dur) ** 0.85) ** 1.6
    blend = (1.0 - t / dur) * low * 1.1 + np.sin(np.pi * t / dur) * mid * 0.8 + (t / dur) * high * 0.14
    # Subtle stereo pan left -> right
    pan = np.linspace(0.25, 0.75, n)
    stereo = np.column_stack([blend * sweep * (1.0 - pan * 0.65), blend * sweep * (0.35 + pan * 0.65)])
    out = SFX_DIR / "whoosh.wav"
    write_wav(out, stereo)
    return out


def generate_sfx_impact() -> Path:
    dur = 0.65
    n = int(SR * dur)
    t = np.linspace(0, dur, n, endpoint=False)
    # Sub drop 115Hz -> 38Hz
    freq = 38.0 + 77.0 * np.exp(-t * 9.5)
    phase = 2 * np.pi * np.cumsum(freq) / SR
    sub = np.sin(phase) * np.exp(-t * 4.8)
    # Soft punch transient
    rng = np.random.default_rng(7)
    click = lowpass_smooth(rng.normal(0, 1, n), 18) * np.exp(-t * 36.0) * 0.45
    mono = sub * 0.9 + click
    stereo = np.column_stack([mono, mono])
    out = SFX_DIR / "impact.wav"
    write_wav(out, stereo)
    return out


def generate_sfx_pop() -> Path:
    dur = 0.12
    n = int(SR * dur)
    t = np.linspace(0, dur, n, endpoint=False)
    freq = 520.0 + 380.0 * np.exp(-t * 45.0)
    phase = 2 * np.pi * np.cumsum(freq) / SR
    env = np.sin(np.pi * np.minimum(1.0, t / 0.008)) * np.exp(-t * 32.0)
    mono = np.sin(phase) * env
    stereo = np.column_stack([mono, mono])
    out = SFX_DIR / "pop.wav"
    write_wav(out, stereo)
    return out


def generate_sfx_chime() -> Path:
    dur = 0.95
    n = int(SR * dur)
    t = np.linspace(0, dur, n, endpoint=False)
    notes = [(587.33, 0.0, 0.55), (880.0, 0.09, 0.45), (1174.66, 0.18, 0.35)]
    left = np.zeros(n)
    right = np.zeros(n)
    for freq, delay, amp in notes:
        dt = np.maximum(0.0, t - delay)
        active = (t >= delay).astype(np.float64)
        env = active * (1.0 - np.exp(-dt * 120.0)) * np.exp(-dt * 4.2)
        left += np.sin(2 * np.pi * freq * dt) * env * amp * (0.95 if freq < 900 else 0.7)
        right += np.sin(2 * np.pi * freq * 1.002 * dt) * env * amp * (0.7 if freq < 900 else 0.95)
    out = SFX_DIR / "chime.wav"
    write_wav(out, np.column_stack([left, right]))
    return out


def generate_bgm(name: str, chords: list[list[float]], bpm: float, seed: int) -> Path:
    """Create a warm, cinematic 16-second loopable documentary ambient bed."""
    bar_sec = 4.0 * 60.0 / bpm
    total_dur = len(chords) * bar_sec
    n = int(SR * total_dur)
    t = np.linspace(0, total_dur, n, endpoint=False)
    left = np.zeros(n, dtype=np.float64)
    right = np.zeros(n, dtype=np.float64)
    rng = np.random.default_rng(seed)

    for ci, chord in enumerate(chords):
        start_s = ci * bar_sec
        end_s = (ci + 1) * bar_sec
        i0 = int(start_s * SR)
        i1 = min(n, int(end_s * SR))
        lt = np.linspace(0, bar_sec, i1 - i0, endpoint=False)
        # Smooth crossfade pad envelope (overlaps slightly via soft tails)
        env = np.sin(np.pi * lt / bar_sec) ** 0.45
        for fi, freq in enumerate(chord):
            detune = 1.0 + (rng.uniform(-0.004, 0.004))
            lfo = 0.85 + 0.15 * np.sin(2 * np.pi * (0.25 + 0.05 * fi) * lt + fi)
            wave_l = (
                0.65 * np.sin(2 * np.pi * freq * lt)
                + 0.25 * np.sin(2 * np.pi * freq * 2.0 * lt + 0.4)
                + 0.10 * np.sin(2 * np.pi * freq * 0.5 * lt)
            )
            wave_r = (
                0.65 * np.sin(2 * np.pi * freq * detune * lt + 0.3)
                + 0.25 * np.sin(2 * np.pi * freq * 2.0 * detune * lt)
                + 0.10 * np.sin(2 * np.pi * freq * 0.5 * lt)
            )
            left[i0:i1] += wave_l * env * lfo * (0.16 / len(chord))
            right[i0:i1] += wave_r * env * lfo * (0.16 / len(chord))

        # Subtle pulsing bass eighth-note heartbeat for forward momentum
        beat_sec = 60.0 / bpm
        sub_freq = chord[0] * 0.5
        for b in range(int(bar_sec / beat_sec)):
            bi0 = i0 + int(b * beat_sec * SR)
            bi1 = min(n, bi0 + int(beat_sec * 0.72 * SR))
            if bi1 <= bi0:
                continue
            bt = np.linspace(0, (bi1 - bi0) / SR, bi1 - bi0, endpoint=False)
            benv = (1.0 - np.exp(-bt * 45.0)) * np.exp(-bt * 4.5)
            pulse = np.sin(2 * np.pi * sub_freq * bt) * benv * 0.18
            left[bi0:bi1] += pulse
            right[bi0:bi1] += pulse

        # Gentle arpeggiated pluck sparkle
        arp_step = bar_sec / 4.0
        for ai in range(4):
            afreq = chord[ai % len(chord)] * 2.0
            ai0 = i0 + int(ai * arp_step * SR)
            ai1 = min(n, ai0 + int(arp_step * 0.95 * SR))
            if ai1 <= ai0:
                continue
            at = np.linspace(0, (ai1 - ai0) / SR, ai1 - ai0, endpoint=False)
            aenv = (1.0 - np.exp(-at * 90.0)) * np.exp(-at * 5.2)
            pluck = (np.sin(2 * np.pi * afreq * at) + 0.25 * np.sin(2 * np.pi * afreq * 2.0 * at)) * aenv * 0.045
            pan = 0.35 if ai % 2 == 0 else 0.65
            left[ai0:ai1] += pluck * (1.0 - pan * 0.5)
            right[ai0:ai1] += pluck * (0.5 + pan * 0.5)

    # Warm analog lowpass soften
    stereo = lowpass_smooth(np.column_stack([left, right]), 5)
    wav_path = BGM_DIR / f"{name}.wav"
    mp3_path = BGM_DIR / f"{name}.mp3"
    write_wav(wav_path, stereo)
    subprocess.run(
        ["ffmpeg", "-y", "-i", str(wav_path), "-codec:a", "libmp3lame", "-b:a", "192k", str(mp3_path)],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    os.remove(wav_path)
    return mp3_path


def main() -> None:
    print("Generating SFX...")
    for fn in (generate_sfx_whoosh, generate_sfx_impact, generate_sfx_pop, generate_sfx_chime):
        p = fn()
        print("  created:", p.relative_to(ROOT))

    print("Generating ambient royalty-free BGM tracks...")
    tracks = [
        # Science / Wonder — Am9 -> Fmaj7 -> Cmaj9 -> G6
        ("wonder", [[220.0, 261.63, 329.63, 392.0], [174.61, 220.0, 261.63, 329.63], [196.0, 246.94, 293.66, 392.0], [164.81, 196.0, 246.94, 329.63]], 82, 11),
        # Mystery / History — Dm -> Bbmaj7 -> Gm7 -> A7sus4
        ("mystery", [[146.83, 220.0, 261.63, 349.23], [116.54, 174.61, 220.0, 293.66], [196.0, 233.08, 293.66, 349.23], [164.81, 220.0, 293.66, 329.63]], 76, 23),
        # Discovery / Space — Em -> Cmaj7 -> D -> Bm7
        ("cosmos", [[164.81, 196.0, 246.94, 293.66], [130.81, 196.0, 246.94, 329.63], [146.83, 220.0, 293.66, 369.99], [123.47, 185.0, 246.94, 293.66]], 78, 37),
    ]
    for name, chords, bpm, seed in tracks:
        p = generate_bgm(name, chords, bpm, seed)
        print("  created:", p.relative_to(ROOT))


if __name__ == "__main__":
    main()
