"""FCC Studio — Emotional Neural TTS, Procedural Music & Environmental SFX Engine.

Uses edge-tts for Hindi/English expressive voices and numpy/scipy for high-quality
procedural ambience, music, and story-specific sound effects (zero external assets required).
"""

from __future__ import annotations

import asyncio
import math
import re
import subprocess
import wave
from pathlib import Path
from typing import Any

import numpy as np

SAMPLE_RATE = 44100

VOICE_PROFILES: dict[str, dict[str, str]] = {
    "hi_male_young": {"voice": "hi-IN-MadhurNeural", "label": "Hindi Male (Madhur)"},
    "hi_male_elder": {"voice": "hi-IN-MadhurNeural", "label": "Hindi Elder Male (Madhur Deep)"},
    "hi_female": {"voice": "hi-IN-SwaraNeural", "label": "Hindi Female (Swara)"},
    "hi_narrator": {"voice": "hi-IN-MadhurNeural", "label": "Hindi Narrator"},
    "en_male_young": {"voice": "en-IN-PrabhatNeural", "label": "English Male (Prabhat)"},
    "en_female": {"voice": "en-IN-NeerjaNeural", "label": "English Female (Neerja)"},
    "en_narrator": {"voice": "en-US-AndrewNeural", "label": "English Narrator (Andrew)"},
    "en_dramatic": {"voice": "en-US-BrianNeural", "label": "English Dramatic (Brian)"},
}

EMOTION_PROSODY: dict[str, tuple[str, str, str]] = {
    # (rate, pitch, volume)
    "happy": ("+8%", "+4Hz", "+0%"),
    "excited": ("+14%", "+6Hz", "+5%"),
    "angry": ("+10%", "+5Hz", "+10%"),
    "sad": ("-14%", "-5Hz", "-5%"),
    "fearful": ("+6%", "+4Hz", "-2%"),
    "surprised": ("+12%", "+7Hz", "+5%"),
    "calm": ("-8%", "-2Hz", "+0%"),
    "whisper": ("-16%", "-3Hz", "-18%"),
    "dramatic": ("-10%", "-6Hz", "+5%"),
    "serious": ("-7%", "-4Hz", "+0%"),
    "elder": ("-14%", "-10Hz", "+0%"),
    "storytelling": ("-4%", "-2Hz", "+0%"),
    "normal": ("+0%", "+0Hz", "+0%"),
}


def resolve_voice(char: dict[str, Any], text: str, language: str = "hi", char_idx: int = 0) -> tuple[str, str]:
    """Return (edge_tts_voice_name, extra_pitch_shift_tag)."""
    role = str(char.get("role") or "").lower()
    age = str(char.get("age") or "young").lower()
    gender = str(char.get("gender") or "male").lower()
    lang = (language or "hi").lower()
    has_devanagari = bool(re.search(r"[\u0900-\u097F]", text or ""))
    use_hi = lang.startswith("hi") or has_devanagari or any(
        w in (text or "").lower().split() for w in ("hai", "nahi", "kya", "bhai", "yahan", "ghar", "raat", "sun", "mat", "darr", "woh")
    )

    explicit = str(char.get("voice") or "").strip()
    if explicit.endswith("Neural"):
        return explicit, ("elder" if "elder" in age or "old" in age or "old" in role else "")

    if use_hi:
        if gender.startswith("f"):
            return VOICE_PROFILES["hi_female"]["voice"], ""
        if any(k in age + " " + role for k in ("elder", "old", "baba", "budh", "grand")):
            return VOICE_PROFILES["hi_male_elder"]["voice"], "elder"
        return VOICE_PROFILES["hi_male_young"]["voice"], ""
    else:
        if gender.startswith("f"):
            return VOICE_PROFILES["en_female"]["voice"], ""
        if any(k in age + " " + role for k in ("elder", "old", "narrator")):
            return VOICE_PROFILES["en_dramatic"]["voice"], "elder"
        return VOICE_PROFILES["en_male_young"]["voice"], ""


def probe_duration(path: Path) -> float:
    try:
        proc = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(path)],
            capture_output=True, text=True, timeout=10,
        )
        return max(0.2, float(proc.stdout.strip()))
    except Exception:
        return 3.0


async def _tts_edge(text: str, voice: str, rate: str, pitch: str, volume: str, out_mp3: Path) -> None:
    import edge_tts

    comm = edge_tts.Communicate(text=text, voice=voice, rate=rate, pitch=pitch, volume=volume)
    await comm.save(str(out_mp3))


def _adjust_pitch_hz(base_pitch: str, delta_hz: int) -> str:
    m = re.match(r"([+-]?\d+)Hz", base_pitch or "+0Hz")
    val = (int(m.group(1)) if m else 0) + delta_hz
    return f"{val:+d}Hz"


def synthesize_dialogue(
    text: str,
    out_mp3: Path,
    char: dict[str, Any],
    emotion: str = "normal",
    language: str = "hi",
    char_idx: int = 0,
) -> tuple[bool, float, str]:
    """Generate expressive neural TTS MP3 for a character line."""
    clean = re.sub(r"\s+", " ", (text or "").strip())
    if not clean:
        return False, 2.0, ""
    voice, extra_tag = resolve_voice(char, clean, language=language, char_idx=char_idx)
    rate, pitch, volume = EMOTION_PROSODY.get((emotion or "normal").lower(), EMOTION_PROSODY["normal"])
    if extra_tag == "elder":
        rate = "-14%"
        pitch = _adjust_pitch_hz(pitch, -10)
    elif char_idx == 2:
        pitch = _adjust_pitch_hz(pitch, 3)

    for attempt_voice, r_, p_, v_ in (
        (voice, rate, pitch, volume),
        (voice, "+0%", "+0Hz", "+0%"),
        ("en-IN-PrabhatNeural" if not str(char.get("gender", "")).lower().startswith("f") else "en-IN-NeerjaNeural", "+0%", "+0Hz", "+0%"),
    ):
        try:
            asyncio.run(_tts_edge(clean, attempt_voice, r_, p_, v_, out_mp3))
            if out_mp3.exists() and out_mp3.stat().st_size > 200:
                return True, probe_duration(out_mp3), attempt_voice
        except Exception:
            continue
    return False, max(2.8, len(clean.split()) * 0.45), voice


def _save_wav(out_wav: Path, signal: np.ndarray, sr: int = SAMPLE_RATE) -> Path:
    clipped = np.clip(signal, -1.0, 1.0)
    pcm = (clipped * 32767.0).astype(np.int16)
    with wave.open(str(out_wav), "w") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())
    return out_wav


def _lowpass(sig: np.ndarray, cutoff_hz: float, sr: int = SAMPLE_RATE) -> np.ndarray:
    """Fast FFT low-pass filter (no scipy dependency issues)."""
    n = len(sig)
    if n == 0:
        return sig
    freqs = np.fft.rfftfreq(n, d=1.0 / sr)
    spec = np.fft.rfft(sig)
    spec[freqs > cutoff_hz] = 0.0
    return np.fft.irfft(spec, n=n)


def _bandpass(sig: np.ndarray, low_hz: float, high_hz: float, sr: int = SAMPLE_RATE) -> np.ndarray:
    n = len(sig)
    if n == 0:
        return sig
    freqs = np.fft.rfftfreq(n, d=1.0 / sr)
    spec = np.fft.rfft(sig)
    spec[(freqs < low_hz) | (freqs > high_hz)] = 0.0
    return np.fft.irfft(spec, n=n)


def generate_background_music(out_wav: Path, duration: float, mood: str = "mystery") -> Path:
    """Procedural cinematic ambient score tailored to mood (epic, mystery, horror, warm, sad, cyber)."""
    n = int(max(1.0, duration) * SAMPLE_RATE)
    t = np.linspace(0.0, duration, n, endpoint=False, dtype=np.float32)
    m = (mood or "mystery").lower()

    chord_bank = {
        "mystery": [(110.0, 130.81, 164.81), (98.0, 123.47, 146.83), (103.83, 130.81, 155.56), (82.41, 123.47, 164.81)],
        "horror": [(65.41, 69.30, 98.0), (61.74, 92.50, 98.0), (55.0, 82.41, 87.31), (58.27, 87.31, 92.50)],
        "dramatic": [(110.0, 164.81, 220.0), (87.31, 130.81, 174.61), (98.0, 146.83, 196.0), (82.41, 123.47, 164.81)],
        "warm": [(196.0, 246.94, 293.66), (174.61, 220.0, 261.63), (130.81, 164.81, 196.0), (146.83, 185.0, 220.0)],
        "sad": [(146.83, 174.61, 220.0), (130.81, 164.81, 196.0), (116.54, 146.83, 174.61), (110.0, 130.81, 164.81)],
        "cyber": [(146.83, 220.0, 293.66), (130.81, 196.0, 261.63), (116.54, 174.61, 233.08), (110.0, 164.81, 220.0)],
    }
    key = "mystery"
    for k in chord_bank:
        if k in m:
            key = k
            break
    chords = chord_bank[key]

    sig = np.zeros(n, dtype=np.float32)
    seg_len = int(SAMPLE_RATE * 5.0)
    for start in range(0, n, seg_len):
        end = min(n, start + seg_len)
        c_idx = (start // seg_len) % len(chords)
        f1, f2, f3 = chords[c_idx]
        tt = t[start:end]
        # Smooth crossfade envelope per chord
        env = np.hanning(end - start) ** 0.35
        pad = (
            0.35 * np.sin(2 * np.pi * f1 * tt)
            + 0.28 * np.sin(2 * np.pi * f2 * tt)
            + 0.22 * np.sin(2 * np.pi * f3 * tt)
            + 0.16 * np.sin(2 * np.pi * (f1 * 0.5) * tt)
        )
        sig[start:end] += (pad * env).astype(np.float32)

    # Gentle shimmer / breathing LFO
    lfo = 0.72 + 0.28 * np.sin(2 * np.pi * 0.22 * t)
    sig *= lfo

    # Add subtle tension heartbeat pulse for horror / dramatic / mystery
    if key in ("horror", "dramatic", "mystery"):
        beat_period = 1.0 if key == "horror" else 1.4
        beat_env = np.exp(-((t % beat_period) * 14.0))
        sig += (0.18 * np.sin(2 * np.pi * 55.0 * t) * beat_env).astype(np.float32)

    # Fade in/out
    fi = min(n, int(SAMPLE_RATE * 1.5))
    fo = min(n, int(SAMPLE_RATE * 2.0))
    sig[:fi] *= np.linspace(0.0, 1.0, fi)
    sig[-fo:] *= np.linspace(1.0, 0.0, fo)
    return _save_wav(out_wav, sig * 0.34)


def synthesize_sfx_layer(out_wav: Path, duration: float, ambience: str = "wind", sfx_list: list[str] | None = None) -> Path:
    """Create a realistic procedural ambience + SFX track for a scene."""
    n = int(max(0.5, duration) * SAMPLE_RATE)
    t = np.linspace(0.0, duration, n, endpoint=False, dtype=np.float32)
    rng = np.random.default_rng(abs(hash(ambience + str(sfx_list))) % (2**31))
    sig = np.zeros(n, dtype=np.float32)
    amb = (ambience or "").lower()
    sfx_all = " ".join(str(x).lower() for x in (sfx_list or [])) + " " + amb

    # 1. Wind / eerie breeze
    if any(k in sfx_all for k in ("wind", "breeze", "village", "sunset", "night", "forest", "mystery", "abandon", "haunted")):
        noise = rng.normal(0, 1, n).astype(np.float32)
        wind = _bandpass(noise, 120.0, 520.0)
        swirl = 0.45 + 0.55 * (0.5 + 0.5 * np.sin(2 * np.pi * 0.19 * t + 0.7))
        sig += (wind * swirl * 0.20).astype(np.float32)

    # 2. Birds chirping (for sunset/village/morning)
    if any(k in sfx_all for k in ("bird", "village", "morning", "forest", "nature")):
        n_chirps = max(1, int(duration // 2.4))
        for _ in range(n_chirps):
            pos = int(rng.uniform(0.2, max(0.3, duration - 0.5)) * SAMPLE_RATE)
            clen = int(0.14 * SAMPLE_RATE)
            if pos + clen >= n:
                continue
            ct = np.linspace(0, 0.14, clen, endpoint=False)
            f0 = rng.uniform(2200, 3600)
            chirp = np.sin(2 * np.pi * (f0 + 900 * np.sin(2 * np.pi * 16 * ct)) * ct) * np.hanning(clen)
            sig[pos : pos + clen] += (chirp * 0.08).astype(np.float32)

    # 3. Rain ambience
    if "rain" in sfx_all:
        noise = rng.normal(0, 1, n).astype(np.float32)
        rain = _bandpass(noise, 800.0, 4500.0)
        sig += (rain * 0.14).astype(np.float32)

    # 4. Footsteps
    if any(k in sfx_all for k in ("footstep", "walk", "step")):
        step_gap = 0.58
        pos_s = 0.3
        while pos_s + 0.18 < duration:
            idx = int(pos_s * SAMPLE_RATE)
            slen = int(0.12 * SAMPLE_RATE)
            st = np.linspace(0, 0.12, slen, endpoint=False)
            thud = np.sin(2 * np.pi * 88.0 * st) * np.exp(-st * 34.0)
            crunch = _bandpass(rng.normal(0, 1, slen).astype(np.float32), 300, 1800) * np.exp(-st * 28.0) * 0.35
            sig[idx : idx + slen] += ((thud * 0.45 + crunch) * 0.40).astype(np.float32)
            pos_s += step_gap + float(rng.uniform(-0.05, 0.05))

    # 5. Door creak / mysterious sound
    if any(k in sfx_all for k in ("door", "creak", "eerie", "mysterious", "ghost", "sound", "whisper")):
        idx = int(min(duration * 0.45, max(0.3, duration - 1.8)) * SAMPLE_RATE)
        clen = min(n - idx, int(1.4 * SAMPLE_RATE))
        if clen > 1000:
            ct = np.linspace(0, clen / SAMPLE_RATE, clen, endpoint=False)
            freq = 320.0 + 180.0 * np.sin(2 * np.pi * 2.2 * ct) + 90.0 * ct
            creak = np.sin(2 * np.pi * freq * ct) * (0.5 + 0.5 * np.sin(2 * np.pi * 19 * ct)) * np.hanning(clen)
            sig[idx : idx + clen] += (creak * 0.16).astype(np.float32)

    # 6. Dramatic boom / cliffhanger hit / thunder
    if any(k in sfx_all for k in ("boom", "hit", "thunder", "cliffhanger", "fear", "shock", "horror", "dramatic")):
        idx = int(max(0.1, duration - 1.6) * SAMPLE_RATE)
        blen = min(n - idx, int(1.5 * SAMPLE_RATE))
        if blen > 1000:
            bt = np.linspace(0, blen / SAMPLE_RATE, blen, endpoint=False)
            boom = np.sin(2 * np.pi * (95.0 * np.exp(-bt * 2.2) + 32.0) * bt) * np.exp(-bt * 2.4)
            rumble = _lowpass(rng.normal(0, 1, blen).astype(np.float32), 260.0) * np.exp(-bt * 2.0) * 0.4
            sig[idx : idx + blen] += ((boom * 0.6 + rumble) * 0.50).astype(np.float32)

    return _save_wav(out_wav, np.clip(sig, -1.0, 1.0))
