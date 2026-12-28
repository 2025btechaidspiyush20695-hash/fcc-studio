"""FCC Studio — Frame-Accurate Audio-Waveform Lip-Sync Engine.

Decodes actual TTS audio (MP3/WAV) via FFmpeg into mono PCM, computes per-frame
RMS energy envelopes via NumPy, applies noise-gating + attack/release smoothing,
and maps amplitude levels to expressive mouth openness & viseme shapes.
"""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Any

import numpy as np

DECODE_SR = 16000


def compute_lip_sync_envelope(
    audio_path: Path | None,
    fps: int = 24,
    total_frames: int | None = None,
    lead_in_sec: float = 0.0,
) -> list[float]:
    """Return a list of normalized mouth-open values (0.0..1.0), one per video frame."""
    if not audio_path or not audio_path.exists() or audio_path.stat().st_size < 100:
        n = max(1, int(total_frames or fps * 2))
        return [0.0] * n

    # Decode audio to raw 16-bit mono PCM via FFmpeg
    cmd = [
        "ffmpeg", "-v", "error", "-i", str(audio_path),
        "-ac", "1", "-ar", str(DECODE_SR), "-f", "s16le", "-",
    ]
    try:
        proc = subprocess.run(cmd, capture_output=True, timeout=15)
        if proc.returncode != 0 or not proc.stdout:
            return [0.0] * max(1, int(total_frames or fps * 2))
        samples = np.frombuffer(proc.stdout, dtype=np.int16).astype(np.float32) / 32768.0
    except Exception:
        return [0.0] * max(1, int(total_frames or fps * 2))

    if samples.size == 0:
        return [0.0] * max(1, int(total_frames or fps * 2))

    samples_per_frame = max(1, int(round(DECODE_SR / max(1, fps))))
    n_audio_frames = max(1, int(np.ceil(samples.size / samples_per_frame)))
    padded_len = n_audio_frames * samples_per_frame
    if padded_len > samples.size:
        samples = np.pad(samples, (0, padded_len - samples.size))

    framed = samples.reshape(n_audio_frames, samples_per_frame)
    rms = np.sqrt(np.mean(framed ** 2, axis=1) + 1e-12)

    # Normalize robustly using 95th percentile so occasional spikes don't crush normal speech
    peak = float(np.percentile(rms, 95))
    if peak < 1e-4:
        raw_env = np.zeros(n_audio_frames, dtype=np.float32)
    else:
        raw_env = np.clip(rms / peak, 0.0, 1.0)

    # Noise gate to keep mouth closed during quiet pauses between words
    gate = 0.14
    raw_env[raw_env < gate] = 0.0

    # Fast attack, slightly slower release smoothing for natural jaw movement
    smoothed = np.zeros_like(raw_env)
    prev = 0.0
    for i, val in enumerate(raw_env):
        v = float(val)
        alpha = 0.58 if v > prev else 0.36
        prev = prev + (v - prev) * alpha
        smoothed[i] = 0.0 if prev < 0.06 else min(1.0, prev)

    # Shift forward by lead_in_sec (matches FFmpeg adelay in audio mix)
    lead_frames = max(0, int(round(lead_in_sec * fps)))
    if lead_frames > 0:
        env = [0.0] * lead_frames + [round(float(x), 3) for x in smoothed]
    else:
        env = [round(float(x), 3) for x in smoothed]

    if total_frames is not None:
        if len(env) < total_frames:
            env.extend([0.0] * (total_frames - len(env)))
        elif len(env) > total_frames:
            env = env[:total_frames]
    return env


def openness_to_viseme(openness: float) -> str:
    """Map continuous mouth openness (0..1) to a discrete animation viseme."""
    if openness < 0.08:
        return "closed"
    if openness < 0.32:
        return "small"
    if openness < 0.68:
        return "mid"
    return "wide"


def summarize_envelope(env: list[float]) -> dict[str, Any]:
    if not env:
        return {"frames": 0, "activeFrames": 0, "peak": 0.0, "activeRatio": 0.0}
    arr = np.asarray(env, dtype=np.float32)
    active = int(np.sum(arr >= 0.08))
    return {
        "frames": int(arr.size),
        "activeFrames": active,
        "peak": round(float(arr.max()), 3),
        "activeRatio": round(active / max(1, int(arr.size)), 3),
    }
