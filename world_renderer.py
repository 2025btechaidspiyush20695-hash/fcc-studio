"""FCC Studio — Multi-Plane Parallax World Renderer (Mode A Animated Engine).

True depth-layered 2D/stylized-3D cinematography:
  Each world layer (sky, far skyline, mid buildings, street/shops/trees,
  moving vehicles, articulated full-body characters, foreground particles)
  moves at a distinct parallax speed under camera tracking, dolly, pan,
  tilt, and low/high-angle perspective — NOT flat-image zooming.
"""

from __future__ import annotations

import json
import math
import random
import subprocess
import tempfile
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFilter, ImageFont

from cinematic_engine import _draw_full_body_character, _lerp_rgb, _load_font, _resolution, run_quality_control
from lipsync_engine import compute_lip_sync_envelope, summarize_envelope
from social_exporter import generate_karaoke_ass, generate_word_timed_srt, get_active_caption_window
from sound_design import generate_background_music, synthesize_dialogue, synthesize_sfx_layer


def _make_sky_layer(w: int, h: int, tod: str) -> Image.Image:
    """Layer 0: Gradient sky + glowing sun/moon."""
    t = (tod or "sunset").lower()
    if "night" in t:
        top, mid, bot = (6, 10, 26), (16, 26, 56), (34, 44, 76)
        orb_col, orb_glow, orb_y = (238, 244, 255), (140, 185, 255, 70), int(h * 0.18)
    elif "dusk" in t:
        top, mid, bot = (22, 18, 52), (96, 48, 78), (210, 106, 72)
        orb_col, orb_glow, orb_y = (255, 200, 130), (255, 140, 80, 95), int(h * 0.36)
    elif "day" in t or "morning" in t:
        top, mid, bot = (48, 128, 224), (116, 184, 248), (218, 236, 252)
        orb_col, orb_glow, orb_y = (255, 248, 205), (255, 238, 160, 105), int(h * 0.18)
    else:  # golden sunset
        top, mid, bot = (46, 28, 86), (198, 76, 78), (255, 178, 86)
        orb_col, orb_glow, orb_y = (255, 236, 172), (255, 178, 92, 125), int(h * 0.42)

    img = Image.new("RGB", (w, h), top)
    d = ImageDraw.Draw(img)
    horizon = int(h * 0.62)
    for y in range(h):
        if y < horizon:
            u = y / max(1, horizon)
            col = _lerp_rgb(top, mid, u * 1.2) if u < 0.65 else _lerp_rgb(mid, bot, (u - 0.65) / 0.35)
        else:
            col = _lerp_rgb(bot, (20, 18, 26), min(1.0, (y - horizon) / max(1, h - horizon)))
        d.line([(0, y), (w, y)], fill=col)

    rgba = img.convert("RGBA")
    if "night" in t:
        rng = random.Random(19)
        sd = ImageDraw.Draw(rgba)
        for _ in range(90):
            sx, sy = rng.randint(0, w), rng.randint(0, horizon - 30)
            sr = rng.choice([1, 1, 2])
            sd.ellipse([sx - sr, sy - sr, sx + sr, sy + sr], fill=(242, 246, 255, rng.randint(120, 255)))

    sun_x = int(w * 0.52)
    sun_r = int(min(w, h) * 0.12)
    glow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(glow).ellipse([sun_x - sun_r * 2.5, orb_y - sun_r * 2.5, sun_x + sun_r * 2.5, orb_y + sun_r * 2.5], fill=orb_glow)
    rgba = Image.alpha_composite(rgba, glow.filter(ImageFilter.GaussianBlur(radius=34)))
    ImageDraw.Draw(rgba).ellipse([sun_x - sun_r, orb_y - sun_r, sun_x + sun_r, orb_y + sun_r], fill=(*orb_col, 255))
    return rgba


def _make_wide_city_layers(w: int, h: int, tod: str) -> dict[str, Image.Image]:
    """Build oversampled parallax layers (1.7x wide) for smooth tracking/panning city worlds."""
    lw = int(w * 1.75)
    horizon = int(h * 0.62)
    is_night = "night" in (tod or "").lower()

    # Layer 1: Far skyline silhouettes (0.2x parallax)
    far = Image.new("RGBA", (lw, h), (0, 0, 0, 0))
    fd = ImageDraw.Draw(far)
    rng = random.Random(101)
    bx = 0
    far_col = (16, 22, 42, 255) if is_night else (78, 42, 68, 225)
    while bx < lw:
        bw = rng.randint(58, 125)
        bh = rng.randint(int(h * 0.18), int(h * 0.42))
        fd.rectangle([bx, horizon - bh, bx + bw - 8, horizon + 20], fill=far_col)
        # Rooftop spire/antenna
        if rng.random() > 0.55:
            ax = bx + bw // 2 - 4
            fd.line([(ax, horizon - bh), (ax, horizon - bh - 34)], fill=far_col, width=3)
            fd.ellipse([ax - 3, horizon - bh - 37, ax + 3, horizon - bh - 31], fill=(255, 80, 90, 230))
        bx += bw

    # Layer 2: Mid-ground detailed buildings with glowing windows (0.45x parallax)
    mid = Image.new("RGBA", (lw, h), (0, 0, 0, 0))
    md = ImageDraw.Draw(mid)
    rng2 = random.Random(202)
    bx = 0
    while bx < lw:
        bw = rng2.randint(105, 190)
        bh = rng2.randint(int(h * 0.22), int(h * 0.48))
        bcol = (24, 28, 44, 255) if is_night else rng2.choice([(48, 34, 52, 255), (56, 38, 50, 255), (42, 34, 48, 255)])
        edge_col = (110, 140, 195, 75) if is_night else (255, 178, 108, 95)
        md.rectangle([bx, horizon - bh, bx + bw - 10, horizon + 24], fill=bcol, outline=edge_col, width=2)
        # Rooftop ledge
        md.rectangle([bx - 4, horizon - bh - 8, bx + bw - 6, horizon - bh], fill=_lerp_rgb(bcol[:3], (20, 18, 26), 0.35))
        # Lit windows grid
        win_cols = max(2, (bw - 28) // 24)
        for wy in range(horizon - bh + 18, horizon - 54, 28):
            for ci in range(win_cols):
                wx = bx + 16 + ci * 24
                if rng2.random() > 0.36:
                    wc = rng2.choice([(255, 222, 132, 235), (255, 196, 102, 215), (140, 220, 255, 195)]) if is_night else rng2.choice([(255, 218, 138, 225), (255, 168, 96, 200), (190, 210, 240, 120)])
                    md.rectangle([wx, wy, wx + 13, wy + 16], fill=wc)
                else:
                    md.rectangle([wx, wy, wx + 13, wy + 16], fill=(16, 18, 28, 190))
        bx += bw

    # Layer 3: Street-level shops, awnings, streetlights & sidewalk trees (0.78x parallax)
    street = Image.new("RGBA", (lw, h), (0, 0, 0, 0))
    sd = ImageDraw.Draw(street)
    # Footpath / sidewalk
    sd.rectangle([0, horizon + 12, lw, horizon + 98], fill=(64, 58, 66, 255))
    sd.line([(0, horizon + 98), (lw, horizon + 98)], fill=(120, 110, 118, 220), width=4)
    # Asphalt road
    sd.rectangle([0, horizon + 98, lw, h], fill=(32, 32, 40, 255))
    # Road lane dashed markings
    lane_y = horizon + int((h - (horizon + 98)) * 0.45)
    for lx in range(0, lw, 92):
        sd.rectangle([lx, lane_y - 4, lx + 48, lane_y + 4], fill=(245, 210, 108, 210))

    # Shop fronts with colorful awnings along sidewalk
    shop_cols = [(186, 62, 68), (52, 126, 178), (208, 126, 44), (62, 148, 108)]
    sx = 30
    idx = 0
    while sx < lw - 120:
        sw = 155
        sh = 86
        sy_bot = horizon + 20
        sd.rectangle([sx, sy_bot - sh, sx + sw, sy_bot], fill=(36, 30, 38, 255), outline=(90, 80, 94, 210), width=2)
        # Glowing shop display window
        sd.rectangle([sx + 14, sy_bot - 52, sx + sw - 14, sy_bot - 8], fill=(255, 216, 140, 215))
        # Striped awning
        acol = shop_cols[idx % len(shop_cols)]
        sd.polygon([(sx - 8, sy_bot - sh + 22), (sx + sw + 8, sy_bot - sh + 22), (sx + sw, sy_bot - sh - 6), (sx, sy_bot - sh - 6)], fill=(*acol, 255))
        sx += 265
        idx += 1

    # Streetlight poles + warm light cones
    glow_layer = Image.new("RGBA", (lw, h), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow_layer)
    for px in range(110, lw, 300):
        top_y = horizon - 115
        sd.line([(px, horizon + 82), (px, top_y)], fill=(40, 44, 54, 255), width=7)
        sd.line([(px, top_y), (px + 28, top_y)], fill=(40, 44, 54, 255), width=6)
        sd.ellipse([px + 22, top_y - 4, px + 38, top_y + 10], fill=(255, 232, 165, 255))
        # Soft volumetric cone glow
        gd.polygon([(px + 30, top_y + 8), (px - 42, horizon + 120), (px + 108, horizon + 120)], fill=(255, 215, 130, 38))
        gd.ellipse([px - 10, top_y - 36, px + 70, top_y + 44], fill=(255, 218, 135, 95))
    street = Image.alpha_composite(street, glow_layer.filter(ImageFilter.GaussianBlur(radius=14)))

    return {"far": far, "mid": mid, "street": street}


def _draw_moving_car(draw: ImageDraw.ImageDraw, x: int, y: int, scale: float, color: tuple[int, int, int], dir_sign: int) -> None:
    def s(v: float) -> int:
        return int(v * scale)
    # Shadow
    draw.ellipse([x - s(58), y + s(12), x + s(58), y + s(28)], fill=(0, 0, 0, 110))
    # Body
    draw.rounded_rectangle([x - s(56), y - s(16), x + s(56), y + s(18)], radius=s(10), fill=(*color, 255))
    # Cabin
    draw.polygon([(x - s(36), y - s(14)), (x - s(18), y - s(42)), (x + s(22), y - s(42)), (x + s(38), y - s(14))], fill=(*color, 255))
    # Glass windows
    draw.polygon([(x - s(28), y - s(16)), (x - s(14), y - s(36)), (x + s(18), y - s(36)), (x + s(30), y - s(16))], fill=(180, 220, 255, 210))
    # Wheels
    for wx in (-34, 34):
        draw.ellipse([x + s(wx - 13), y + s(6), x + s(wx + 13), y + s(30)], fill=(18, 18, 22, 255), outline=(120, 125, 135, 200), width=2)
    # Headlight beam / taillight
    front_x = x + s(56 * dir_sign)
    back_x = x - s(56 * dir_sign)
    draw.polygon([(front_x, y - s(4)), (front_x + s(140 * dir_sign), y - s(24)), (front_x + s(140 * dir_sign), y + s(28))], fill=(255, 240, 180, 58))
    draw.ellipse([front_x - s(5), y - s(6), front_x + s(5), y + s(4)], fill=(255, 248, 205, 255))
    draw.ellipse([back_x - s(4), y - s(6), back_x + s(4), y + s(4)], fill=(255, 68, 72, 255))


def _camera_params(camera: str, progress: float, t: float) -> tuple[float, float, float]:
    """Return (pan_ratio_0_to_1, zoom_factor, y_offset_ratio)."""
    cam = (camera or "tracking").lower()
    p = max(0.0, min(1.0, progress))
    if cam == "wide_establish":
        return 0.15 + 0.35 * p, 1.0 + 0.06 * p, 0.0
    if cam == "tracking":
        return 0.05 + 0.85 * p, 1.08, 0.02
    if cam == "dolly_in":
        return 0.45 + 0.08 * p, 1.04 + 0.30 * p, -0.04 * p
    if cam == "dolly_out":
        return 0.52 - 0.12 * p, 1.32 - 0.28 * p, 0.0
    if cam == "pan_right":
        return 0.10 + 0.80 * p, 1.12, 0.0
    if cam == "closeup":
        return 0.48 + 0.05 * p, 1.48 + 0.06 * p, -0.06
    if cam == "extreme_closeup":
        return 0.50, 1.78 + 0.06 * p, -0.10
    if cam == "low_angle":
        return 0.35 + 0.25 * p, 1.18, 0.06
    if cam == "high_angle":
        return 0.30 + 0.30 * p, 1.10, -0.08
    if cam == "over_shoulder":
        return 0.40 + 0.14 * p, 1.32, -0.03
    if cam == "shake":
        return 0.48 + 0.03 * math.sin(t * 36.0), 1.24, 0.02 * math.cos(t * 32.0)
    return 0.25 + 0.50 * p, 1.06, 0.0


def _blit_parallax(dest: Image.Image, layer: Image.Image, pan_ratio: float, parallax: float) -> None:
    lw, lh = layer.size
    dw, dh = dest.size
    slack = max(0, lw - dw)
    offset_x = int(slack * max(0.0, min(1.0, pan_ratio)) * parallax)
    crop = layer.crop((offset_x, 0, offset_x + dw, min(lh, dh)))
    dest.alpha_composite(crop, (0, 0))


def render_parallax_city_film(
    plan: dict[str, Any],
    out_path: Path,
    aspect: str = "9:16",
    quality: str = "720p",
    fps: int = 24,
    show_subtitles: bool = True,
) -> dict[str, Any]:
    """Render a true multi-plane parallax animated film (city sunset / dynamic world)."""
    w, h = _resolution(aspect, quality=quality)
    target_duration = float(plan.get("target_duration") or 60.0)
    language = str(plan.get("language") or "hi")
    music_mood = str(plan.get("music_mood") or "dramatic")
    title = str(plan.get("title") or "Sunset City Story").strip()

    characters = plan.get("characters") if isinstance(plan.get("characters"), list) else []
    if not characters:
        characters = [
            {"id": "c1", "name": "Aarav", "age": "young", "gender": "male", "hair": "#1b2030", "outfit": "#2563eb", "pants": "#1e293b", "skin": "#e8be9e", "eyes": "#38bdf8"},
            {"id": "c2", "name": "Maya", "age": "young", "gender": "female", "hair": "#3f1d38", "outfit": "#e11d48", "pants": "#1f2937", "skin": "#f0c8ac", "eyes": "#fb7185"},
        ]
    char_map = {str(c.get("id") or f"c{i+1}"): c for i, c in enumerate(characters)}
    char_idx_map = {str(c.get("id") or f"c{i+1}"): i for i, c in enumerate(characters)}
    raw_scenes = plan.get("scenes") or []
    if not raw_scenes:
        raise ValueError("No scenes in production plan")

    # Pre-render parallax layers cached by time_of_day
    sky_cache: dict[str, Image.Image] = {}
    city_cache: dict[str, dict[str, Image.Image]] = {}

    with tempfile.TemporaryDirectory(prefix="fcc_world_", ignore_cleanup_errors=True) as tmpdir:
        tmp = Path(tmpdir)
        segments: list[dict[str, Any]] = []

        # 1. Synthesize TTS dialogue + SFX
        for idx, sc in enumerate(raw_scenes):
            dialogue = str(sc.get("dialogue") or sc.get("text") or "").strip()
            speaker_id = str(sc.get("speaker") or "narrator")
            emotion = str(sc.get("emotion") or "normal")
            tod = str(sc.get("time_of_day") or "sunset")
            if speaker_id == "narrator":
                spk_char = {"name": "Narrator", "role": "narrator", "age": "elder", "gender": "male"}
                c_idx = 0
            else:
                spk_char = char_map.get(speaker_id, characters[0])
                c_idx = char_idx_map.get(speaker_id, 0)

            voice_mp3 = tmp / f"voice_{idx}.mp3"
            ok_v, v_dur, v_used = synthesize_dialogue(dialogue, voice_mp3, spk_char, emotion=emotion, language=language, char_idx=c_idx)
            seg_dur = max(3.2, v_dur + 0.55)
            sfx_wav = synthesize_sfx_layer(tmp / f"sfx_{idx}.wav", seg_dur, ambience=str(sc.get("ambience") or "city wind"), sfx_list=sc.get("sfx"))
            segments.append({
                "scene": sc, "idx": idx, "tod": tod, "location": str(sc.get("location") or "city_street"),
                "dialogue": dialogue, "speaker_id": speaker_id, "speaker_name": spk_char.get("name", "Narrator"),
                "emotion": emotion, "duration": seg_dur, "voice_ok": ok_v, "voice_dur": v_dur,
                "voice_mp3": voice_mp3 if ok_v else None, "sfx_wav": sfx_wav, "voice_used": v_used,
            })

        # 2. Exact duration balancing
        actual_sum = sum(s["duration"] for s in segments)
        if actual_sum > target_duration * 1.08 and len(segments) > 3:
            while len(segments) > 3 and sum(s["duration"] for s in segments) > target_duration * 1.08:
                segments.pop(len(segments) // 2)
            for ni, s in enumerate(segments):
                s["idx"] = ni
            actual_sum = sum(s["duration"] for s in segments)
        if actual_sum < target_duration:
            extra = (target_duration - actual_sum) / len(segments)
            for s in segments:
                s["duration"] += extra
                s["sfx_wav"] = synthesize_sfx_layer(tmp / f"sfx_e_{s['idx']}.wav", s["duration"], ambience="city wind", sfx_list=s["scene"].get("sfx"))
        elif actual_sum > target_duration * 1.04:
            excess = actual_sum - target_duration
            max_trim = sum(max(0.0, s["duration"] - (s["voice_dur"] + 0.35)) for s in segments)
            if max_trim > 0:
                ratio = min(1.0, excess / max_trim)
                for s in segments:
                    s["duration"] -= max(0.0, s["duration"] - (s["voice_dur"] + 0.35)) * ratio
        total_dur = sum(s["duration"] for s in segments)

        # 3. Audio-driven RMS lip-sync envelopes + sidecar captions (.srt + .ass)
        for s in segments:
            nf = max(12, int(round(s["duration"] * fps)))
            s["lip_env"] = compute_lip_sync_envelope(s["voice_mp3"], fps=fps, total_frames=nf, lead_in_sec=0.30)
            s["lip_summary"] = summarize_envelope(s["lip_env"])
        try:
            generate_word_timed_srt(segments, out_path.with_suffix(".srt"), words_per_cue=6)
            generate_karaoke_ass(segments, out_path.with_suffix(".ass"), width=w, height=h, font_size=max(32, int(min(w, h) * 0.056)), margin_v=int(h * 0.11))
        except Exception:
            pass

        # 4. Mix audio tracks (Dialogue + SFX + Mood Music)
        wav_parts: list[Path] = []
        for s in segments:
            part_wav = tmp / f"mp_{s['idx']}.wav"
            if s["voice_mp3"] and s["voice_mp3"].exists():
                subprocess.run(
                    [
                        "ffmpeg", "-y", "-loglevel", "error", "-i", str(s["voice_mp3"]), "-i", str(s["sfx_wav"]),
                        "-filter_complex", "[0:a]adelay=300|300,apad,volume=1.05[v];[1:a]volume=0.52[sfx];[v][sfx]amix=inputs=2:duration=longest[a]",
                        "-map", "[a]", "-t", f"{s['duration']:.3f}", "-ar", "44100", "-ac", "1", str(part_wav),
                    ],
                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=20,
                )
            else:
                subprocess.run(
                    ["ffmpeg", "-y", "-loglevel", "error", "-i", str(s["sfx_wav"]), "-t", f"{s['duration']:.3f}", "-ar", "44100", "-ac", "1", str(part_wav)],
                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=15,
                )
            wav_parts.append(part_wav)

        concat_txt = tmp / "concat.txt"
        concat_txt.write_text("\n".join(f"file '{p.as_posix()}'" for p in wav_parts), encoding="utf-8")
        vsfx = tmp / "vsfx.wav"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(concat_txt), "-c", "copy", str(vsfx)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=25)
        bgm = generate_background_music(tmp / "bgm.wav", total_dur + 0.5, mood=music_mood)
        final_audio = tmp / "final_audio.m4a"
        subprocess.run(
            [
                "ffmpeg", "-y", "-loglevel", "error", "-i", str(vsfx), "-i", str(bgm),
                "-filter_complex", "[0:a]volume=1.0[m];[1:a]volume=0.28[b];[m][b]amix=inputs=2:duration=first:dropout_transition=2[o]",
                "-map", "[o]", "-c:a", "aac", "-b:a", "128k", "-t", f"{total_dur:.3f}", str(final_audio),
            ],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=35,
        )

        # 5. Render true multi-plane parallax video frames
        cmd = [
            "ffmpeg", "-y", "-loglevel", "error",
            "-f", "rawvideo", "-vcodec", "rawvideo", "-s", f"{w}x{h}", "-pix_fmt", "rgb24", "-r", str(fps), "-i", "-",
            "-i", str(final_audio), "-c:a", "copy",
            "-c:v", "libx264", "-preset", "ultrafast", "-crf", "23", "-pix_fmt", "yuv420p", "-movflags", "+faststart",
            "-t", f"{total_dur:.3f}", str(out_path),
        ]
        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        assert proc.stdin is not None

        f_cap = _load_font(max(26, int(min(w, h) * 0.044)), bold=True)
        rng_p = random.Random(77)
        clouds = [(rng_p.uniform(0, w * 1.4), rng_p.uniform(h * 0.08, h * 0.30), rng_p.uniform(55, 110), rng_p.uniform(8, 18)) for _ in range(5)]
        dust = [(rng_p.uniform(0, w), rng_p.uniform(0, h), rng_p.uniform(1.2, 2.8), rng_p.uniform(10, 26)) for _ in range(38)]
        cars = [
            {"x": -120.0, "y": int(h * 0.77), "speed": 155.0, "dir": 1, "col": (212, 58, 68), "scale": 0.92},
            {"x": float(w + 180), "y": int(h * 0.88), "speed": -190.0, "dir": -1, "col": (52, 132, 224), "scale": 1.05},
        ]

        frame_idx = 0
        for s in segments:
            sc = s["scene"]
            tod = s["tod"]
            if tod not in sky_cache:
                sky_cache[tod] = _make_sky_layer(w, h, tod)
            if tod not in city_cache:
                city_cache[tod] = _make_wide_city_layers(w, h, tod)
            sky_img = sky_cache[tod]
            layers = city_cache[tod]

            n_frames = max(12, int(round(s["duration"] * fps)))
            lip_env = s["lip_env"]
            cam = str(sc.get("camera") or "tracking")
            act = str(sc.get("action") or "walk_in")
            scene_char_ids = sc.get("characters") if isinstance(sc.get("characters"), list) else [characters[0]["id"]]
            scene_chars = [char_map[cid] for cid in scene_char_ids if cid in char_map] or [characters[0]]
            foot_y = int(h * 0.70)
            char_scale = 0.88 if h > w else 0.96

            for f_i in range(n_frames):
                prog = f_i / max(1, n_frames - 1)
                gt = frame_idx / fps
                pan_ratio, zoom, y_off = _camera_params(cam, prog, gt)
                mouth_val = lip_env[f_i] if f_i < len(lip_env) else 0.0
                talk_active = mouth_val >= 0.08

                frame = sky_img.copy()
                # Drifting clouds
                cld = ImageDraw.Draw(frame)
                for cx0, cy0, cw0, cspd in clouds:
                    cx_c = (cx0 + gt * cspd) % (w + cw0 * 2) - cw0
                    cld.ellipse([cx_c, cy0, cx_c + cw0 * 1.6, cy0 + cw0 * 0.42], fill=(255, 224, 198, 46))

                # True multi-plane parallax composition
                _blit_parallax(frame, layers["far"], pan_ratio, 0.22)
                _blit_parallax(frame, layers["mid"], pan_ratio, 0.50)
                _blit_parallax(frame, layers["street"], pan_ratio, 0.95)

                fd = ImageDraw.Draw(frame)

                # Moving background vehicles on road
                for car in cars:
                    car_x = (car["x"] + gt * car["speed"]) % (w + 360) - 180
                    _draw_moving_car(fd, int(car_x), car["y"], car["scale"], car["col"], car["dir"])

                # Swaying atmospheric dust / embers
                for dx, dy, dr, dspd in dust:
                    yy = (dy - gt * dspd) % h
                    xx = (dx + math.sin(gt * 0.9 + dy) * 14) % w
                    alpha = int(65 + 75 * math.sin(gt * 2.2 + dx))
                    fd.ellipse([xx - dr, yy - dr, xx + dr, yy + dr], fill=(255, 218, 148, alpha))

                # Full-body articulated characters standing on sidewalk (with acting cues)
                act_cues = sc.get("acting") if isinstance(sc.get("acting"), dict) else None
                if len(scene_chars) == 1:
                    cx = int(w * (0.28 + 0.28 * prog)) if act in ("walk_in", "walk_cautious") else w // 2
                    spk = talk_active and (s["speaker_id"] == scene_chars[0].get("id"))
                    _draw_full_body_character(fd, cx, foot_y, char_scale, scene_chars[0], act, s["emotion"], spk, gt, facing=1, mouth_open=(mouth_val if spk else 0.0), acting=act_cues)
                else:
                    cx0 = int(w * (0.24 + 0.10 * prog)) if act == "walk_in" else int(w * 0.34)
                    cx1 = int(w * 0.66)
                    spk0 = talk_active and (s["speaker_id"] == scene_chars[0].get("id"))
                    spk1 = talk_active and (s["speaker_id"] == scene_chars[1].get("id"))
                    _draw_full_body_character(fd, cx0, foot_y, char_scale * 0.95, scene_chars[0], act if spk0 or act == "walk_in" else "idle", s["emotion"] if spk0 else "normal", spk0, gt, facing=1, mouth_open=(mouth_val if spk0 else 0.0), acting=act_cues)
                    _draw_full_body_character(fd, cx1, foot_y, char_scale * 0.95, scene_chars[1], act if spk1 else "idle", s["emotion"] if spk1 else "normal", spk1, gt, facing=-1, mouth_open=(mouth_val if spk1 else 0.0), acting=act_cues)

                # Apply camera zoom/tilt on top of genuine parallax layers
                if zoom > 1.01 or abs(y_off) > 0.005:
                    cw = max(120, int(w / zoom))
                    ch = max(120, int(h / zoom))
                    x0 = max(0, min(w - cw, (w - cw) // 2))
                    y0 = max(0, min(h - ch, int((h - ch) * (0.5 + y_off))))
                    frame = frame.crop((x0, y0, x0 + cw, y0 + ch)).resize((w, h), Image.Resampling.BILINEAR)
                    fd = ImageDraw.Draw(frame)

                # Clean word-highlighted social captions (zero dev HUD)
                if show_subtitles and s["dialogue"]:
                    elapsed_voice = (f_i / fps) - 0.30
                    win_words, active_w_idx = get_active_caption_window(s["dialogue"], elapsed_voice, max(0.5, float(s["voice_dur"])), words_per_window=4)
                    if win_words:
                        space_w = fd.textbbox((0, 0), " ", font=f_cap)[2]
                        word_widths = [fd.textbbox((0, 0), wd, font=f_cap)[2] for wd in win_words]
                        total_lw = sum(word_widths) + space_w * max(0, len(win_words) - 1)
                        cur_x = (w - total_lw) // 2
                        cap_y = int(h * 0.84)
                        for wi, (wd, wdw) in enumerate(zip(win_words, word_widths)):
                            col = (255, 224, 102, 255) if wi == active_w_idx else (250, 250, 255, 242)
                            fd.text((cur_x + 2, cap_y + 2), wd, font=f_cap, fill=(0, 0, 0, 235))
                            fd.text((cur_x, cap_y), wd, font=f_cap, fill=col)
                            cur_x += wdw + space_w

                rgb = frame.convert("RGB")
                fade_len = 8
                if f_i < fade_len:
                    rgb = Image.blend(Image.new("RGB", (w, h), (8, 8, 14)), rgb, f_i / float(fade_len))
                elif f_i >= n_frames - fade_len:
                    rgb = Image.blend(Image.new("RGB", (w, h), (8, 8, 14)), rgb, max(0.0, (n_frames - 1 - f_i) / float(fade_len - 1)))

                proc.stdin.write(rgb.tobytes())
                frame_idx += 1

        proc.stdin.close()
        if proc.wait() != 0:
            raise RuntimeError("FFmpeg parallax city render failed")

    qc = run_quality_control(out_path, target_duration, len(segments), [c.get("name", "?") for c in characters], list({s["location"] for s in segments}))
    qc["lipSyncMode"] = "audio_rms_envelope"
    qc["parallaxEngine"] = True
    return {
        "width": w,
        "height": h,
        "fps": fps,
        "duration": qc["actualDuration"],
        "targetDuration": target_duration,
        "scenes": len(segments),
        "characters": qc["characters"],
        "environments": qc["environments"],
        "musicMood": music_mood,
        "audio": qc["hasAudio"],
        "lipSyncMode": "audio_rms_envelope",
        "parallaxEngine": True,
        "qc": qc,
        "title": title,
    }
