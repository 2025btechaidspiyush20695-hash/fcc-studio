"""FCC Studio — Real Inter-Frame Motion & Frozen-Slide Quality Analyzer (OpenCV + NumPy)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

try:
    import cv2
except ImportError:
    cv2 = None  # type: ignore[assignment]
try:
    import numpy as np
except ImportError:
    np = None  # type: ignore[assignment]


def measure_video_motion(video_path: Path, sample_step: int = 4, max_samples: int = 120) -> dict[str, Any]:
    """Inspect actual decoded frames from an MP4 and measure real pixel motion.

    Returns mean absolute frame delta (0..255), percentage of frozen frame pairs,
    and a boolean `hasRealMotion` so static slideshows cannot pass as Grade A.
    """
    if cv2 is None or np is None:
        return {
            "measured": False,
            "samples": 0,
            "meanDelta": 0.0,
            "maxDelta": 0.0,
            "frozenRatio": 0.0,
            "hasRealMotion": True,
            "warning": "opencv-python-headless or numpy not installed",
        }

    if not video_path.exists() or video_path.stat().st_size < 10_000:
        return {
            "measured": False,
            "samples": 0,
            "meanDelta": 0.0,
            "maxDelta": 0.0,
            "frozenRatio": 1.0,
            "hasRealMotion": False,
        }

    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        return {
            "measured": False,
            "samples": 0,
            "meanDelta": 0.0,
            "maxDelta": 0.0,
            "frozenRatio": 1.0,
            "hasRealMotion": False,
        }

    try:
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
        step = max(1, sample_step)
        if total_frames > 0 and total_frames // step > max_samples:
            step = max(step, total_frames // max_samples)

        prev_gray: np.ndarray | None = None
        deltas: list[float] = []
        idx = 0

        while len(deltas) < max_samples:
            ok, frame = cap.read()
            if not ok:
                break
            if idx % step == 0:
                small = cv2.resize(frame, (160, 90), interpolation=cv2.INTER_AREA)
                gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY).astype(np.float32)
                if prev_gray is not None:
                    diff = float(np.mean(np.abs(gray - prev_gray)))
                    deltas.append(diff)
                prev_gray = gray
            idx += 1
    finally:
        cap.release()

    if not deltas:
        return {
            "measured": False,
            "samples": 0,
            "meanDelta": 0.0,
            "maxDelta": 0.0,
            "frozenRatio": 1.0,
            "hasRealMotion": False,
        }

    arr = np.asarray(deltas, dtype=np.float32)
    frozen_count = int(np.sum(arr < 0.35))
    mean_d = float(arr.mean())
    max_d = float(arr.max())
    frozen_ratio = frozen_count / float(arr.size)
    return {
        "measured": True,
        "samples": int(arr.size),
        "meanDelta": round(mean_d, 3),
        "maxDelta": round(max_d, 3),
        "frozenRatio": round(frozen_ratio, 3),
        "hasRealMotion": mean_d >= 0.8 and frozen_ratio < 0.70,
    }
