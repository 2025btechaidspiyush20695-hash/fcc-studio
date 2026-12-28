"""FCC Studio — Social Media Export Presets & Animated Karaoke Captions (.srt / .ass)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

PLATFORM_PRESETS: dict[str, dict[str, Any]] = {
    "youtube_shorts": {
        "label": "YouTube Shorts (9:16)",
        "aspect": "9:16",
        "width": 720,
        "height": 1280,
        "fps": 24,
        "max_duration": 180,
        "font_size": 46,
        "margin_v": 150,
    },
    "instagram_reels": {
        "label": "Instagram Reels (9:16)",
        "aspect": "9:16",
        "width": 720,
        "height": 1280,
        "fps": 24,
        "max_duration": 90,
        "font_size": 46,
        "margin_v": 170,
    },
    "youtube_landscape": {
        "label": "YouTube Video (16:9)",
        "aspect": "16:9",
        "width": 1280,
        "height": 720,
        "fps": 24,
        "max_duration": 300,
        "font_size": 42,
        "margin_v": 58,
    },
    "square_feed": {
        "label": "Square Feed (1:1)",
        "aspect": "1:1",
        "width": 720,
        "height": 720,
        "fps": 24,
        "max_duration": 120,
        "font_size": 40,
        "margin_v": 70,
    },
}


def _fmt_srt_time(sec: float) -> str:
    ms = int(round(max(0.0, sec) * 1000))
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def _fmt_ass_time(sec: float) -> str:
    cs = int(round(max(0.0, sec) * 100))
    h, cs = divmod(cs, 360_000)
    m, cs = divmod(cs, 6000)
    s, cs = divmod(cs, 100)
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"


def _escape_ass(text: str) -> str:
    return (text or "").replace("{", "(").replace("}", ")").replace("\n", " ").strip()


def chunk_words(text: str, max_words: int = 4) -> list[str]:
    words = (text or "").split()
    if not words:
        return []
    return [" ".join(words[i : i + max_words]) for i in range(0, len(words), max_words)]


def generate_word_timed_srt(segments: list[dict[str, Any]], out_srt: Path, words_per_cue: int = 6) -> Path:
    """Write crisp social-media SRT cues synchronized to actual per-scene voice durations."""
    blocks: list[str] = []
    cue_idx = 1
    cursor = 0.0
    for seg in segments:
        seg_dur = float(seg.get("duration") or 3.0)
        voice_dur = float(seg.get("voice_dur") or max(1.0, seg_dur - 0.5))
        lead_in = 0.28 if seg.get("voice_ok") else 0.1
        text = str(seg.get("dialogue") or seg.get("text") or "").strip()
        chunks = chunk_words(text, max_words=words_per_cue)
        if chunks:
            total_chars = sum(max(1, len(c)) for c in chunks)
            t_pos = cursor + lead_in
            avail = max(0.8, min(seg_dur - lead_in - 0.05, voice_dur))
            for ch in chunks:
                cdur = avail * (max(1, len(ch)) / total_chars)
                blocks.append(f"{cue_idx}\n{_fmt_srt_time(t_pos)} --> {_fmt_srt_time(t_pos + cdur)}\n{ch}\n")
                cue_idx += 1
                t_pos += cdur
        cursor += seg_dur
    out_srt.write_text("\n".join(blocks), encoding="utf-8")
    return out_srt


def generate_karaoke_ass(
    segments: list[dict[str, Any]],
    out_ass: Path,
    width: int = 720,
    height: int = 1280,
    font_size: int = 44,
    margin_v: int = 140,
    words_per_line: int = 4,
) -> Path:
    """Generate styled ASS subtitles with karaoke word-highlight tags (\\kf)."""
    header = (
        "[Script Info]\n"
        "ScriptType: v4.00+\n"
        f"PlayResX: {width}\n"
        f"PlayResY: {height}\n"
        "WrapStyle: 0\n"
        "ScaledBorderAndShadow: yes\n\n"
        "[V4+ Styles]\n"
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, "
        "Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, "
        "Alignment, MarginL, MarginR, MarginV, Encoding\n"
        # Primary = warm golden highlight (#FFE066 -> &H0066E0FF), Secondary = crisp white (&H00FFFFFF)
        f"Style: Social,Segoe UI,{font_size},&H0066E0FF,&H00FFFFFF,&H00101218,&H80000000,"
        f"-1,0,0,0,100,100,0,0,1,3,2,2,42,42,{margin_v},1\n\n"
        "[Events]\n"
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"
    )
    events: list[str] = []
    cursor = 0.0
    for seg in segments:
        seg_dur = float(seg.get("duration") or 3.0)
        voice_dur = float(seg.get("voice_dur") or max(1.0, seg_dur - 0.5))
        lead_in = 0.28 if seg.get("voice_ok") else 0.1
        text = str(seg.get("dialogue") or seg.get("text") or "").strip()
        chunks = chunk_words(text, max_words=words_per_line)
        if chunks:
            total_chars = sum(max(1, len(c)) for c in chunks)
            t_pos = cursor + lead_in
            avail = max(0.8, min(seg_dur - lead_in - 0.05, voice_dur))
            for ch in chunks:
                cdur = avail * (max(1, len(ch)) / total_chars)
                words = ch.split()
                w_total = sum(max(1, len(w)) for w in words)
                k_parts = []
                for w in words:
                    cs = max(8, int(round((cdur * (max(1, len(w)) / w_total)) * 100)))
                    k_parts.append(f"{{\\kf{cs}}}{_escape_ass(w)}")
                karaoke_txt = " ".join(k_parts)
                events.append(f"Dialogue: 0,{_fmt_ass_time(t_pos)},{_fmt_ass_time(t_pos + cdur)},Social,,0,0,0,,{karaoke_txt}")
                t_pos += cdur
        cursor += seg_dur

    out_ass.write_text(header + "\n".join(events) + "\n", encoding="utf-8")
    return out_ass


def get_active_caption_window(
    text: str,
    elapsed_in_voice: float,
    voice_dur: float,
    words_per_window: int = 4,
) -> tuple[list[str], int]:
    """Return (window_words, active_word_index) for live word-highlighted rendering."""
    words = (text or "").split()
    if not words:
        return [], -1
    if voice_dur <= 0.05 or elapsed_in_voice < 0:
        return words[:words_per_window], -1

    # Weight timing slightly by word length for better speech alignment
    weights = [max(1.5, len(w) + 0.5) for w in words]
    total_w = sum(weights)
    ratio = min(0.999, max(0.0, elapsed_in_voice / voice_dur))
    target = ratio * total_w

    acc = 0.0
    active_idx = len(words) - 1
    for i, wv in enumerate(weights):
        acc += wv
        if target <= acc:
            active_idx = i
            break

    win_start = (active_idx // words_per_window) * words_per_window
    win_words = words[win_start : win_start + words_per_window]
    return win_words, active_idx - win_start
