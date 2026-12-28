"""FCC Studio — Free Neural Multi-Character TTS (edge-tts) + Procedural Mood Music Generator."""

from __future__ import annotations

import asyncio
import math
import re
import struct
import subprocess
import wave
from pathlib import Path
from typing import Any

# Free Microsoft Neural voices available via edge-tts (works in Hindi, Hinglish & English!)
VOICE_CAST: dict[str, str] = {
    "male_hi": "hi-IN-MadhurNeural",
    "female_hi": "hi-IN-SwaraNeural",
    "male_en": "en-IN-PrabhatNeural",
    "female_en": "en-IN-NeerjaNeural",
    "narrator": "en-US-AndrewNeural",
    "dramatic": "en-US-BrianNeural",
    "bright": "en-US-AvaNeural",
}

TONE_PROSODY: dict[str, tuple[str, str]] = {
    "excited": ("+12%", "+4Hz"),
    "angry": ("+10%", "+6Hz"),
    "serious": ("-6%", "-4Hz"),
    "sad": ("-12%", "-6Hz"),
    "calm": ("-5%", "-2Hz"),
    "whisper": ("-10%", "-3Hz"),
    "normal": ("+0%", "+0Hz"),
}

MOOD_CHORDS: dict[str, list[tuple[float, float, float]]] = {
    "epic": [(110.0, 164.81, 220.0), (130.81, 196.0, 261.63), (98.0, 146.83, 196.0), (87.31, 130.81, 174.61)],
    "calm": [(261.63, 329.63, 392.0), (220.0, 261.63, 329.63), (174.61, 220.0, 261.63), (196.0, 246.94, 293.66)],
    "dark": [(110.0, 130.81, 164.81), (103.83, 123.47, 155.56), (98.0, 116.54, 146.83), (82.41, 98.0, 123.47)],
    "happy": [(261.63, 329.63, 392.0), (293.66, 369.99, 440.0), (329.63, 415.30, 493.88), (261.63, 329.63, 392.0)],
    "cyber": [(146.83, 220.0, 293.66), (130.81, 196.0, 261.63), (116.54, 174.61, 233.08), (110.0, 164.81, 220.0)],
}


def pick_voice(voice_hint: str, text: str, gender: str = "male", char_idx: int = 0) -> str:
    h = (voice_hint or "").lower().strip()
    if h in VOICE_CAST:
        return VOICE_CAST[h]
    # Detect Devanagari Hindi characters
    has_hindi = bool(re.search(r"[\u0900-\u097F]", text or ""))
    # Detect common Hinglish words
    low = (text or "").lower()
    is_hinglish = has_hindi or any(
        w in low.split() for w in ("hai", "nahi", "kya", "bhai", "mera", "tera", "tum", "hum", "kaise", "aur", "karo", "yaar")
    )
    is_female = str(gender).lower().startswith("f") or char_idx % 2 == 1
    if is_hinglish:
        return VOICE_CAST["female_hi" if is_female else "male_hi"]
    return VOICE_CAST["female_en" if is_female else "male_en"]


def get_audio_duration(audio_path: Path) -> float:
    try:
        proc = subprocess.run(
            [
                "ffprobe", "-v", "error", "-show_entries", "format=duration",
                "-of", "default=noprint_wrappers=1:nokey=1", str(audio_path),
            ],
            capture_output=True, text=True, timeout=8,
        )
        return max(0.5, float(proc.stdout.strip()))
    except Exception:
        return 3.0


async def _edge_tts_save(text: str, voice: str, rate: str, pitch: str, out_mp3: Path) -> None:
    import edge_tts

    comm = edge_tts.Communicate(text=text, voice=voice, rate=rate, pitch=pitch)
    await comm.save(str(out_mp3))


def synthesize_line(
    text: str,
    out_mp3: Path,
    voice_hint: str = "",
    tone: str = "normal",
    gender: str = "male",
    char_idx: int = 0,
) -> tuple[bool, float, str]:
    """Synthesize a dialogue line to MP3 and return (ok, duration_sec, voice_used)."""
    clean = re.sub(r"\s+", " ", (text or "").strip())
    if not clean:
        return False, 2.5, ""
    voice = pick_voice(voice_hint, clean, gender=gender, char_idx=char_idx)
    rate, pitch = TONE_PROSODY.get((tone or "normal").lower(), ("+0%", "+0Hz"))
    try:
        asyncio.run(_edge_tts_save(clean, voice, rate, pitch, out_mp3))
        if out_mp3.exists() and out_mp3.stat().st_size > 200:
            return True, get_audio_duration(out_mp3), voice
    except Exception:
        pass
    # Retry once with default reliable English voice
    try:
        fallback_v = "en-IN-NeerjaNeural" if char_idx % 2 == 1 else "en-IN-PrabhatNeural"
        asyncio.run(_edge_tts_save(clean, fallback_v, "+0%", "+0Hz", out_mp3))
        if out_mp3.exists() and out_mp3.stat().st_size > 200:
            return True, get_audio_duration(out_mp3), fallback_v
    except Exception:
        pass
    return False, max(2.6, len(clean.split()) * 0.42), voice


def generate_mood_music_wav(out_wav: Path, duration_sec: float, mood: str = "epic", sample_rate: int = 22050) -> Path:
    """Generate a smooth, soft ambient chord-pad background music WAV (zero external files needed)."""
    mkey = (mood or "epic").lower()
    if mkey not in MOOD_CHORDS:
        if any(k in mkey for k in ("dark", "crime", "horror", "sad")):
            mkey = "dark"
        elif any(k in mkey for k in ("happy", "fun", "bright", "comedy")):
            mkey = "happy"
        elif any(k in mkey for k in ("cyber", "neon", "tech", "ai")):
            mkey = "cyber"
        elif any(k in mkey for k in ("calm", "minimal", "love", "warm")):
            mkey = "calm"
        else:
            mkey = "epic"

    chords = MOOD_CHORDS[mkey]
    n_samples = int(max(1.0, duration_sec) * sample_rate)
    chord_len = sample_rate * 3.5  # slow ambient evolution

    with wave.open(str(out_wav), "w") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        frames = bytearray()
        for i in range(n_samples):
            t = i / sample_rate
            c_idx = int(i // chord_len) % len(chords)
            f1, f2, f3 = chords[c_idx]
            # Gentle pad envelope
            fade_in = min(1.0, t / 1.2)
            fade_out = min(1.0, (duration_sec - t) / 1.5)
            lfo = 0.72 + 0.28 * math.sin(2 * math.pi * 0.35 * t)
            s = (
                0.42 * math.sin(2 * math.pi * f1 * t)
                + 0.32 * math.sin(2 * math.pi * f2 * t)
                + 0.26 * math.sin(2 * math.pi * f3 * t)
                + 0.14 * math.sin(2 * math.pi * (f1 * 0.5) * t)
            )
            val = int(max(-32767, min(32767, s * lfo * fade_in * fade_out * 9500)))
            frames.extend(struct.pack("<h", val))
        wf.writeframes(bytes(frames))
    return out_wav
