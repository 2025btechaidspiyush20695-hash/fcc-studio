"""FCC Studio — Animated Talking Character + Neural Multi-Voice + Mood Music Video Engine."""

from __future__ import annotations

import math
import random
import subprocess
import tempfile
import textwrap
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFilter, ImageFont

from media_engine import _aspect_size, _hex_to_rgb, _lerp_color, _load_font, _make_theme_bg, _parse_palette
from voice_music import generate_mood_music_wav, synthesize_line


def _draw_anime_character(
    draw: ImageDraw.ImageDraw,
    cx: int,
    base_y: int,
    scale: float,
    char: dict[str, Any],
    is_speaking: bool,
    emotion: str,
    t: float,
    accent: tuple[int, int, int],
) -> None:
    """Draw a clean, expressive stylized anime-inspired bust character with blinking & lip-sync."""
    bob = int(math.sin(t * (5.2 if is_speaking else 2.2)) * (5 if is_speaking else 3) * scale)
    y0 = base_y + bob

    skin = _hex_to_rgb(str(char.get("skin") or "#f2c9ac"))
    hair = _hex_to_rgb(str(char.get("hair") or "#1f2438"))
    outfit = _hex_to_rgb(str(char.get("outfit") or "#3b5bdb"))
    eye_col = _hex_to_rgb(str(char.get("eyes") or "#38bdf8"))
    is_female = str(char.get("gender") or "male").lower().startswith("f")

    def s(v: float) -> int:
        return int(v * scale)

    # Dim non-speaking character slightly via outline glow difference
    if is_speaking:
        aura_r = s(128 + 8 * math.sin(t * 7.0))
        draw.ellipse([cx - aura_r, y0 - s(245) - aura_r, cx + aura_r, y0 - s(245) + aura_r], outline=(*accent, 150), width=4)

    # Long hair back layer for female characters
    if is_female:
        draw.rounded_rectangle([cx - s(76), y0 - s(305), cx + s(76), y0 - s(100)], radius=s(55), fill=(*hair, 255))

    # Shoulders & jacket torso
    draw.rounded_rectangle([cx - s(108), y0 - s(152), cx + s(108), y0 + s(30)], radius=s(64), fill=(*outfit, 255), outline=(255, 255, 255, 55), width=2)
    # Shirt collar V-cut
    draw.polygon([(cx - s(26), y0 - s(152)), (cx + s(26), y0 - s(152)), (cx, y0 - s(92))], fill=(240, 244, 255, 235))
    # Neck
    draw.rectangle([cx - s(22), y0 - s(185), cx + s(22), y0 - s(142)], fill=(*skin, 255))
    # Soft neck shadow
    draw.rectangle([cx - s(22), y0 - s(185), cx + s(22), y0 - s(172)], fill=(*_lerp_color(skin, (0, 0, 0), 0.18), 255))

    # Head (slightly tapered anime oval)
    head_cy = y0 - s(248)
    draw.ellipse([cx - s(64), head_cy - s(74), cx + s(64), head_cy + s(68)], fill=(*skin, 255), outline=(0, 0, 0, 70), width=2)

    # Hair crown & spiky bangs
    draw.pieslice([cx - s(72), head_cy - s(88), cx + s(72), head_cy + s(28)], start=175, end=5, fill=(*hair, 255))
    # Stylized bangs
    for bx in (-46, -22, 2, 26, 48):
        draw.polygon(
            [
                (cx + s(bx - 16), head_cy - s(46)),
                (cx + s(bx + 16), head_cy - s(46)),
                (cx + s(bx + (4 if bx < 0 else -4)), head_cy - s(12 + (abs(bx) % 14))),
            ],
            fill=(*hair, 255),
        )

    # Eyes with periodic blink
    blink_cycle = (t + hash(str(char.get("name", "c"))) % 5) % 3.6
    is_blinking = blink_cycle > 3.44
    eye_y = head_cy - s(2)
    for side in (-1, 1):
        ex = cx + side * s(27)
        if is_blinking:
            draw.line([(ex - s(13), eye_y), (ex + s(13), eye_y)], fill=(25, 25, 35, 255), width=max(2, s(4)))
        else:
            # Sclera
            draw.ellipse([ex - s(14), eye_y - s(12), ex + s(14), eye_y + s(12)], fill=(255, 255, 255, 255))
            # Iris
            draw.ellipse([ex - s(9), eye_y - s(10), ex + s(9), eye_y + s(10)], fill=(*eye_col, 255))
            # Pupil
            draw.ellipse([ex - s(5), eye_y - s(5), ex + s(5), eye_y + s(6)], fill=(15, 18, 28, 255))
            # Catchlight sparkle
            draw.ellipse([ex - s(6), eye_y - s(8), ex - s(1), eye_y - s(3)], fill=(255, 255, 255, 255))
            # Upper lash line
            draw.arc([ex - s(15), eye_y - s(14), ex + s(15), eye_y + s(10)], start=190, end=350, fill=(20, 22, 32, 255), width=max(2, s(4)))

        # Eyebrows matching emotion
        emo = (emotion or "normal").lower()
        by = eye_y - s(24)
        tilt = 0
        if emo in ("angry", "serious", "excited"):
            tilt = s(8) * side
        elif emo == "sad":
            tilt = -s(8) * side
        draw.line([(ex - s(14), by - tilt // 2), (ex + s(14), by + tilt // 2)], fill=(*hair, 255), width=max(2, s(4)))

    # Blush when happy / excited
    if (emotion or "").lower() in ("happy", "excited"):
        draw.ellipse([cx - s(46), head_cy + s(12), cx - s(24), head_cy + s(24)], fill=(255, 120, 140, 95))
        draw.ellipse([cx + s(24), head_cy + s(12), cx + s(46), head_cy + s(24)], fill=(255, 120, 140, 95))

    # Minimal anime nose dot
    draw.line([(cx, head_cy + s(14)), (cx - s(2), head_cy + s(21))], fill=(*_lerp_color(skin, (0, 0, 0), 0.25), 255), width=2)

    # Lip-synced mouth
    my = head_cy + s(38)
    if is_speaking:
        open_h = s(5 + 11 * abs(math.sin(t * 14.0)))
        draw.ellipse([cx - s(14), my - open_h // 2, cx + s(14), my + open_h], fill=(165, 48, 68, 255), outline=(90, 28, 38, 255), width=2)
    else:
        if (emotion or "").lower() in ("happy", "excited"):
            draw.arc([cx - s(12), my - s(6), cx + s(12), my + s(8)], start=10, end=170, fill=(120, 48, 56, 255), width=max(2, s(3)))
        else:
            draw.line([(cx - s(10), my + s(2)), (cx + s(10), my + s(2))], fill=(120, 48, 56, 255), width=max(2, s(3)))


def generate_story_video_with_audio(
    storyboard: dict[str, Any],
    out_path: Path,
    aspect: str = "9:16",
    style: str = "auto",
    model_label: str = "AI Director",
    fps: int = 24,
) -> dict[str, Any]:
    """Render an animated talking-character video with multi-voice neural TTS + background music."""
    w, h = _aspect_size(aspect, for_video=True)
    colors, theme_key = _parse_palette(storyboard, style)
    c0, c1, accent1, accent2, text_c = colors
    bg_base = _make_theme_bg(w, h, c0, c1, accent1, accent2, theme_key)

    characters = storyboard.get("characters") if isinstance(storyboard.get("characters"), list) else []
    if not characters:
        characters = [
            {"id": "c1", "name": "Aarav", "gender": "male", "hair": "#1d2538", "outfit": "#3b82f6", "eyes": "#38bdf8", "skin": "#ecc2a4"},
            {"id": "c2", "name": "Maya", "gender": "female", "hair": "#4a1f3d", "outfit": "#a855f7", "eyes": "#f472b6", "skin": "#f2cdb4"},
        ]
    char_map = {str(c.get("id") or f"c{i+1}"): c for i, c in enumerate(characters)}
    char_idx_map = {str(c.get("id") or f"c{i+1}"): i for i, c in enumerate(characters)}

    lines = storyboard.get("scenes") or storyboard.get("dialogue") or []
    if not lines:
        lines = [
            {"speaker": "c1", "name": characters[0]["name"], "tone": "excited", "text": storyboard.get("title", "Let's begin the story!")}
        ]

    music_mood = str(storyboard.get("music_mood") or theme_key or "epic")

    f_title = _load_font(max(20, int(min(w, h) * 0.032)), bold=True)
    f_name = _load_font(max(18, int(min(w, h) * 0.028)), bold=True)
    f_sub = _load_font(max(22, int(min(w, h) * 0.036)), bold=True)
    f_sm = _load_font(max(14, int(min(w, h) * 0.020)), bold=True)

    rng = random.Random(hash(str(storyboard.get("title", "anime"))) & 0xFFFF)
    sparks = [(rng.uniform(0, w), rng.uniform(0, h), rng.uniform(1.2, 3.0), rng.uniform(0.4, 1.2)) for _ in range(44)]

    with tempfile.TemporaryDirectory(prefix="fcc_vid_") as tmpdir:
        tmp = Path(tmpdir)
        segment_meta: list[dict[str, Any]] = []
        audio_files: list[Path] = []

        # 1. Synthesize real neural voiceover for EVERY dialogue line
        for idx, line in enumerate(lines):
            if not isinstance(line, dict):
                continue
            spoken = str(line.get("text") or line.get("dialogue") or line.get("body") or line.get("headline") or "").strip()
            if not spoken:
                continue
            spk_id = str(line.get("speaker") or list(char_map.keys())[idx % len(char_map)])
            char = char_map.get(spk_id, characters[idx % len(characters)])
            c_idx = char_idx_map.get(spk_id, idx % len(characters))
            tone = str(line.get("tone") or line.get("emotion") or "normal")
            mp3_path = tmp / f"line_{idx}.mp3"

            ok_tts, dur, voice_used = synthesize_line(
                text=spoken,
                out_mp3=mp3_path,
                voice_hint=str(char.get("voice") or ""),
                tone=tone,
                gender=str(char.get("gender") or "male"),
                char_idx=c_idx,
            )
            seg_dur = dur + 0.35  # natural breathing pause between lines
            segment_meta.append(
                {
                    "text": spoken,
                    "speaker_id": spk_id,
                    "char": char,
                    "tone": tone,
                    "duration": seg_dur,
                    "voice_ok": ok_tts,
                    "voice_path": mp3_path if ok_tts else None,
                    "voice_used": voice_used,
                }
            )
            if ok_tts:
                audio_files.append(mp3_path)

        total_dur = sum(s["duration"] for s in segment_meta)
        total_frames = max(24, int(round(total_dur * fps)))

        # 2. Build combined dialogue audio track + mood background music
        mixed_audio = tmp / "mixed.m4a"
        music_wav = generate_mood_music_wav(tmp / "bgm.wav", duration_sec=total_dur + 0.5, mood=music_mood)

        has_mixed_audio = False
        try:
            # Create padded individual voice clips concatenated in order
            concat_txt = tmp / "concat.txt"
            wav_parts: list[Path] = []
            for idx, sm in enumerate(segment_meta):
                part_wav = tmp / f"part_{idx}.wav"
                if sm["voice_path"] and sm["voice_path"].exists():
                    subprocess.run(
                        [
                            "ffmpeg", "-y", "-i", str(sm["voice_path"]),
                            "-af", "apad=pad_dur=0.35", "-t", f"{sm['duration']:.3f}",
                            "-ar", "44100", "-ac", "1", str(part_wav),
                        ],
                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=15,
                    )
                else:
                    subprocess.run(
                        [
                            "ffmpeg", "-y", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=mono",
                            "-t", f"{sm['duration']:.3f}", str(part_wav),
                        ],
                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=10,
                    )
                wav_parts.append(part_wav)
            concat_txt.write_text("\n".join(f"file '{p.as_posix()}'" for p in wav_parts), encoding="utf-8")
            voice_full = tmp / "voice_full.wav"
            subprocess.run(
                ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_txt), "-c", "copy", str(voice_full)],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=20,
            )
            # Mix voice (100%) + ambient mood music (18%)
            mix_proc = subprocess.run(
                [
                    "ffmpeg", "-y", "-i", str(voice_full), "-i", str(music_wav),
                    "-filter_complex", "[0:a]volume=1.0[v];[1:a]volume=0.22[m];[v][m]amix=inputs=2:duration=first:dropout_transition=2[aout]",
                    "-map", "[aout]", "-c:a", "aac", "-b:a", "128k", "-t", f"{total_dur:.3f}", str(mixed_audio),
                ],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=25,
            )
            has_mixed_audio = mix_proc.returncode == 0 and mixed_audio.exists()
        except Exception:
            has_mixed_audio = False

        # 3. Render animated talking character video frames & mux with audio
        cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-vcodec", "rawvideo", "-s", f"{w}x{h}", "-pix_fmt", "rgb24", "-r", str(fps), "-i", "-"]
        if has_mixed_audio:
            cmd += ["-i", str(mixed_audio), "-c:a", "copy", "-shortest"]
        cmd += ["-c:v", "libx264", "-preset", "ultrafast", "-crf", "23", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(out_path)]

        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        assert proc.stdin is not None

        frame_idx = 0
        is_portrait = h > w
        show_chars = characters[:2] if len(characters) >= 2 else characters[:1]
        char_scale = 0.92 if is_portrait else 0.98
        char_base_y = int(h * (0.64 if is_portrait else 0.78))
        title_str = str(storyboard.get("title") or "AI Story").strip()[:40]

        for s_idx, sm in enumerate(segment_meta):
            n_frames = max(12, int(round(sm["duration"] * fps)))
            speaker_id = sm["speaker_id"]
            speaker_name = str(sm["char"].get("name") or "Speaker")
            tone = sm["tone"]
            text = sm["text"]
            talk_end_frame = int(n_frames * 0.88)

            for f_i in range(n_frames):
                global_t = frame_idx / fps
                global_prog = frame_idx / max(1, total_frames - 1)
                frame = bg_base.copy()
                draw = ImageDraw.Draw(frame)

                # Floating ambient sparks
                for sx, sy, sr, spd in sparks:
                    yy = (sy - global_t * 18 * spd) % h
                    alpha = int(80 + 80 * math.sin(global_t * 2.5 + sx))
                    draw.ellipse([sx - sr, yy - sr, sx + sr, yy + sr], fill=(*accent1, alpha))

                # Top scene header bar
                draw.rounded_rectangle([24, 24, w - 24, 78], radius=16, fill=(10, 12, 20, 175), outline=(255, 255, 255, 36), width=1)
                draw.text((44, 38), title_str, font=f_title, fill=(*text_c, 245))
                mood_txt = f"♪ {music_mood.upper()}"
                mb = draw.textbbox((0, 0), mood_txt, font=f_sm)
                draw.text((w - 44 - (mb[2] - mb[0]), 42), mood_txt, font=f_sm, fill=(*accent1, 235))

                # Draw animated characters (1 centered, or 2 side-by-side conversation!)
                if len(show_chars) == 1:
                    is_spk = f_i < talk_end_frame
                    _draw_anime_character(draw, w // 2, char_base_y, char_scale * 1.15, show_chars[0], is_spk, tone, global_t, accent1)
                else:
                    left_x = int(w * 0.28)
                    right_x = int(w * 0.72)
                    c0_id = str(show_chars[0].get("id") or "c1")
                    c1_id = str(show_chars[1].get("id") or "c2")
                    spk0 = (speaker_id == c0_id) and (f_i < talk_end_frame)
                    spk1 = (speaker_id == c1_id) and (f_i < talk_end_frame)
                    _draw_anime_character(draw, left_x, char_base_y, char_scale, show_chars[0], spk0, tone if spk0 else "normal", global_t, accent1)
                    _draw_anime_character(draw, right_x, char_base_y, char_scale, show_chars[1], spk1, tone if spk1 else "normal", global_t, accent2)

                # Dialogue subtitle card at bottom
                box_x0, box_x1 = 28, w - 28
                box_y0 = int(h * (0.68 if is_portrait else 0.70))
                box_y1 = h - 54
                draw.rounded_rectangle([box_x0, box_y0, box_x1, box_y1], radius=24, fill=(10, 12, 22, 228), outline=(*accent1, 165), width=2)

                # Speaker name pill + tone badge
                draw.rounded_rectangle([box_x0 + 20, box_y0 - 18, box_x0 + 220, box_y0 + 18], radius=18, fill=(*accent1, 245))
                draw.text((box_x0 + 36, box_y0 - 12), f"{speaker_name} · {tone.upper()}", font=f_sm, fill=(255, 255, 255, 255))

                # Synced dialogue text (progressive highlight reveal)
                wrap_chars = max(20, int((box_x1 - box_x0 - 52) / max(12, f_sub.size * 0.54)))
                wrapped = textwrap.wrap(text, width=wrap_chars)[:4]
                ty = box_y0 + 34
                for ln in wrapped:
                    draw.text((box_x0 + 26, ty), ln, font=f_sub, fill=(*text_c, 255))
                    ty += int(f_sub.size * 1.28)

                # Progress bar
                draw.rounded_rectangle([28, h - 32, w - 28, h - 26], radius=3, fill=(255, 255, 255, 38))
                fill_x = 28 + int((w - 56) * global_prog)
                draw.rounded_rectangle([28, h - 32, max(34, fill_x), h - 26], radius=3, fill=(*accent1, 255))

                proc.stdin.write(frame.convert("RGB").tobytes())
                frame_idx += 1

        proc.stdin.close()
        if proc.wait() != 0:
            raise RuntimeError("FFmpeg video encode failed")

    return {
        "width": w,
        "height": h,
        "fps": fps,
        "duration": round(total_dur, 2),
        "scenes": len(segment_meta),
        "characters": [c.get("name") for c in show_chars],
        "musicMood": music_mood,
        "audio": has_mixed_audio,
        "theme": theme_key,
    }
