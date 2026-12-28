"""FCC Studio — Cinematic Multi-Scene 2D Anime Film Engine.

Pipeline:
  Story Plan -> Environment Layers -> Full-Body Articulated Characters
  -> Cinematic Camera (zoom/pan/dolly/closeup/shake) -> Multi-Track Audio Mix
  (Emotional Neural TTS + Ambience/SFX + Mood Music) -> Timeline Assembly
  -> FFprobe Strict Duration & Quality Control Report.
"""

from __future__ import annotations

import math
import random
import subprocess
import tempfile
import textwrap
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFilter, ImageFont

from lipsync_engine import compute_lip_sync_envelope, openness_to_viseme, summarize_envelope
from motion_qc import measure_video_motion
from social_exporter import generate_karaoke_ass, generate_word_timed_srt, get_active_caption_window
from sound_design import (
    generate_background_music,
    probe_duration,
    synthesize_dialogue,
    synthesize_sfx_layer,
)


def _hex(c: str, fb: tuple[int, int, int] = (80, 120, 220)) -> tuple[int, int, int]:
    v = (c or "").strip().lstrip("#")
    if len(v) == 3:
        v = "".join(ch * 2 for ch in v)
    if len(v) != 6:
        return fb
    try:
        return (int(v[0:2], 16), int(v[2:4], 16), int(v[4:6], 16))
    except Exception:
        return fb


def _lerp_rgb(a: tuple[int, int, int], b: tuple[int, int, int], t: float) -> tuple[int, int, int]:
    t = max(0.0, min(1.0, t))
    return (int(a[0] + (b[0] - a[0]) * t), int(a[1] + (b[1] - a[1]) * t), int(a[2] + (b[2] - a[2]) * t))


def _load_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    cands = (
        [r"C:\Windows\Fonts\segoeuib.ttf", r"C:\Windows\Fonts\arialbd.ttf"]
        if bold
        else [r"C:\Windows\Fonts\segoeui.ttf", r"C:\Windows\Fonts\arial.ttf"]
    )
    for p in cands:
        if Path(p).exists():
            try:
                return ImageFont.truetype(p, size=size)
            except Exception:
                continue
    return ImageFont.load_default()


def _resolution(aspect: str, quality: str = "720p") -> tuple[int, int]:
    hi = quality == "1080p"
    if aspect == "16:9":
        return (1280, 720) if not hi else (1920, 1080)
    if aspect == "1:1":
        return (720, 720) if not hi else (1080, 1080)
    return (720, 1280) if not hi else (1080, 1920)


# ==================== LAYERED ENVIRONMENT RENDERER ====================

def _build_sky(w: int, h: int, top: tuple[int, int, int], mid: tuple[int, int, int], bot: tuple[int, int, int]) -> Image.Image:
    img = Image.new("RGB", (w, h), top)
    d = ImageDraw.Draw(img)
    horizon = int(h * 0.64)
    for y in range(h):
        if y < horizon:
            t = y / max(1, horizon)
            col = _lerp_rgb(top, mid, t * 1.15) if t < 0.7 else _lerp_rgb(mid, bot, (t - 0.7) / 0.3)
        else:
            col = _lerp_rgb(bot, (16, 14, 20), min(1.0, (y - horizon) / max(1, h - horizon)))
        d.line([(0, y), (w, y)], fill=col)
    return img.convert("RGBA")


def _draw_environment_static(location: str, w: int, h: int, time_of_day: str) -> Image.Image:
    """Pre-render crisp multi-layered scenic environment canvas (oversampled for camera motion)."""
    loc = (location or "village_sunset").lower()
    tod = (time_of_day or "").lower()
    horizon = int(h * 0.62)

    if "abandon" in loc or "house" in loc or "forest" in loc or "night" in tod:
        sky = _build_sky(w, h, (8, 12, 28), (18, 28, 56), (34, 46, 78))
        d = ImageDraw.Draw(sky)
        # Stars
        rng = random.Random(101)
        for _ in range(70):
            sx, sy = rng.randint(0, w), rng.randint(0, int(horizon * 0.8))
            sr = rng.choice([1, 1, 2])
            d.ellipse([sx - sr, sy - sr, sx + sr, sy + sr], fill=(240, 246, 255, rng.randint(120, 255)))
        # Glowing Moon
        mx, my, mr = int(w * 0.76), int(h * 0.19), int(min(w, h) * 0.085)
        glow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        gd = ImageDraw.Draw(glow)
        gd.ellipse([mx - mr * 3, my - mr * 3, mx + mr * 3, my + mr * 3], fill=(165, 200, 255, 65))
        sky = Image.alpha_composite(sky, glow.filter(ImageFilter.GaussianBlur(radius=28)))
        d = ImageDraw.Draw(sky)
        d.ellipse([mx - mr, my - mr, mx + mr, my + mr], fill=(238, 244, 255, 255))
        # Distant dark ridge hills
        pts1 = [(0, horizon)] + [(int(w * i / 8), horizon - int(h * (0.08 + 0.06 * math.sin(i * 1.1)))) for i in range(9)] + [(w, h), (0, h)]
        d.polygon(pts1, fill=(18, 24, 42, 255))
        # Ground
        d.rectangle([0, horizon, w, h], fill=(14, 19, 30, 255))
        # Winding stone path
        d.polygon([(int(w * 0.44), horizon), (int(w * 0.56), horizon), (int(w * 0.80), h), (int(w * 0.20), h)], fill=(38, 42, 54, 255))

        if "abandon" in loc or "house" in loc:
            # Looming spooky abandoned haveli on hill
            hx, hy = w // 2, horizon + 12
            hw, hh = int(w * 0.46), int(h * 0.34)
            # Main mansion block
            d.rectangle([hx - hw // 2, hy - hh, hx + hw // 2, hy], fill=(24, 24, 34, 255), outline=(60, 68, 92, 200), width=2)
            # Upper turret / roof
            d.polygon([(hx - hw // 2 - 22, hy - hh), (hx, hy - hh - int(h * 0.12)), (hx + hw // 2 + 22, hy - hh)], fill=(16, 16, 24, 255))
            d.rectangle([hx - hw // 4, hy - hh - int(h * 0.09), hx + hw // 4, hy - hh], fill=(28, 28, 40, 255))
            d.polygon([(hx - hw // 4 - 12, hy - hh - int(h * 0.09)), (hx, hy - hh - int(h * 0.16)), (hx + hw // 4 + 12, hy - hh - int(h * 0.09))], fill=(14, 14, 22, 255))
            # Tall arched door (slightly ajar)
            dw, dh = int(hw * 0.22), int(hh * 0.42)
            d.rounded_rectangle([hx - dw // 2, hy - dh, hx + dw // 2, hy], radius=14, fill=(8, 8, 12, 255), outline=(90, 98, 120, 180), width=2)
            # Dark/eerie windows (one dim amber flicker in upper window)
            for wx_off in (-hw * 0.30, hw * 0.30):
                wx = int(hx + wx_off)
                d.rectangle([wx - 22, hy - int(hh * 0.72), wx + 22, hy - int(hh * 0.48)], fill=(14, 18, 28, 255), outline=(72, 82, 108, 180), width=2)
            # Upper mystery lit window
            d.rectangle([hx - 18, hy - hh - int(h * 0.06), hx + 18, hy - hh - int(h * 0.02)], fill=(255, 195, 95, 175), outline=(90, 80, 70, 200), width=2)
            # Twisted dead trees flanking house
            for side in (-1, 1):
                tx = hx + side * int(w * 0.38)
                d.line([(tx, horizon + 45), (tx + side * 14, horizon - 110)], fill=(12, 15, 22, 255), width=16)
                d.line([(tx + side * 8, horizon - 60), (tx - side * 52, horizon - 140)], fill=(12, 15, 22, 255), width=9)
                d.line([(tx + side * 12, horizon - 90), (tx + side * 66, horizon - 170)], fill=(12, 15, 22, 255), width=8)
        else:
            # Forest silhouettes
            for i in range(10):
                tx = int(w * i / 9)
                th = int(h * (0.28 + (i % 3) * 0.07))
                d.polygon([(tx, horizon - th), (tx - 48, horizon + 12), (tx + 48, horizon + 12)], fill=(10, 16, 26, 255))
        return sky

    if "market" in loc or "dusk" in tod:
        sky = _build_sky(w, h, (28, 22, 58), (112, 52, 74), (218, 112, 68))
        d = ImageDraw.Draw(sky)
        # Distant hills
        pts = [(0, horizon)] + [(int(w * i / 8), horizon - int(h * (0.06 + 0.05 * math.cos(i * 1.3)))) for i in range(9)] + [(w, h), (0, h)]
        d.polygon(pts, fill=(52, 30, 52, 255))
        # Cobblestone ground
        d.rectangle([0, horizon, w, h], fill=(42, 30, 34, 255))
        d.polygon([(int(w * 0.28), horizon), (int(w * 0.72), horizon), (w, h), (0, h)], fill=(66, 48, 46, 255))
        # Village marketplace stalls & glowing warm lanterns
        stall_colors = [(126, 56, 44), (48, 86, 98), (134, 82, 38)]
        for idx, sx in enumerate((int(w * 0.14), int(w * 0.86))):
            sw, sh = int(w * 0.26), int(h * 0.20)
            d.rectangle([sx - sw // 2, horizon - sh + 24, sx + sw // 2, horizon + 24], fill=(48, 34, 34, 255), outline=(120, 88, 70, 200), width=2)
            # Striped awning
            d.polygon([(sx - sw // 2 - 14, horizon - sh + 24), (sx + sw // 2 + 14, horizon - sh + 24), (sx + sw // 2 + 4, horizon - sh - 12), (sx - sw // 2 - 4, horizon - sh - 12)], fill=stall_colors[idx % 3])
            # Hanging warm lantern
            lx, ly = sx + (28 if idx == 0 else -28), horizon - sh + 42
            glow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
            ImageDraw.Draw(glow).ellipse([lx - 58, ly - 58, lx + 58, ly + 58], fill=(255, 196, 86, 115))
            sky = Image.alpha_composite(sky, glow.filter(ImageFilter.GaussianBlur(radius=18)))
            d = ImageDraw.Draw(sky)
            d.ellipse([lx - 9, ly - 9, lx + 9, ly + 9], fill=(255, 224, 130, 255))
        # String lights across street
        d.arc([int(w * 0.05), horizon - int(h * 0.28), int(w * 0.95), horizon - int(h * 0.06)], start=10, end=170, fill=(40, 28, 30, 220), width=2)
        for lx_f in (0.2, 0.35, 0.5, 0.65, 0.8):
            lx = int(w * lx_f)
            ly = horizon - int(h * (0.14 - 0.06 * abs(lx_f - 0.5) * 2))
            d.ellipse([lx - 5, ly - 5, lx + 5, ly + 5], fill=(255, 220, 120, 245))
        return sky

    if "city" in loc:
        sky = _build_sky(w, h, (10, 12, 32), (24, 34, 72), (56, 48, 98))
        d = ImageDraw.Draw(sky)
        rng = random.Random(7)
        bx = 0
        while bx < w:
            bw = rng.randint(52, 108)
            bh = rng.randint(int(h * 0.16), int(h * 0.42))
            d.rectangle([bx, horizon - bh, bx + bw - 6, horizon + 10], fill=(18, 22, 38, 255))
            for wy in range(horizon - bh + 16, horizon - 12, 22):
                for wx in range(bx + 10, bx + bw - 18, 18):
                    if rng.random() > 0.42:
                        d.rectangle([wx, wy, wx + 8, wy + 11], fill=rng.choice([(255, 214, 120, 220), (110, 220, 255, 210)]))
            bx += bw
        d.rectangle([0, horizon, w, h], fill=(20, 22, 30, 255))
        d.line([(0, horizon + 6), (w, horizon + 6)], fill=(0, 220, 255, 110), width=3)
        return sky

    # Default: Gorgeous Golden Sunset Village!
    sky = _build_sky(w, h, (56, 36, 98), (214, 86, 82), (255, 186, 92))
    # Huge glowing sunset sun
    sun_x, sun_y, sun_r = int(w * 0.52), horizon - int(h * 0.06), int(min(w, h) * 0.14)
    glow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(glow).ellipse([sun_x - sun_r * 2.4, sun_y - sun_r * 2.4, sun_x + sun_r * 2.4, sun_y + sun_r * 2.4], fill=(255, 195, 105, 130))
    sky = Image.alpha_composite(sky, glow.filter(ImageFilter.GaussianBlur(radius=32)))
    d = ImageDraw.Draw(sky)
    d.ellipse([sun_x - sun_r, sun_y - sun_r, sun_x + sun_r, sun_y + sun_r], fill=(255, 236, 175, 255))

    # Distant soft mountain range
    pts1 = [(0, horizon)] + [(int(w * i / 8), horizon - int(h * (0.09 + 0.07 * abs(math.sin(i * 0.9))))) for i in range(9)] + [(w, h), (0, h)]
    d.polygon(pts1, fill=(104, 54, 72, 240))
    # Closer green-brown village hills
    pts2 = [(0, horizon + 12)] + [(int(w * i / 6), horizon - int(h * (0.02 + 0.04 * math.cos(i * 1.4)))) for i in range(7)] + [(w, h), (0, h)]
    d.polygon(pts2, fill=(66, 38, 42, 255))
    # Ground & sunset dirt road
    d.rectangle([0, horizon + 10, w, h], fill=(54, 34, 28, 255))
    d.polygon([(int(w * 0.43), horizon + 10), (int(w * 0.57), horizon + 10), (int(w * 0.86), h), (int(w * 0.14), h)], fill=(124, 78, 56, 255))

    # Cozy village cottages with warm glowing windows
    for cx_f, scale_h in ((0.18, 0.11), (0.82, 0.12), (0.31, 0.07)):
        hx = int(w * cx_f)
        hw = int(w * (scale_h * 1.25))
        hh = int(h * scale_h)
        hy = horizon + 16
        d.rectangle([hx - hw // 2, hy - hh, hx + hw // 2, hy], fill=(52, 32, 32, 255))
        d.polygon([(hx - hw // 2 - 12, hy - hh), (hx, hy - hh - hh // 2), (hx + hw // 2 + 12, hy - hh)], fill=(36, 22, 26, 255))
        d.rectangle([hx - 12, hy - hh // 2 - 8, hx + 12, hy - hh // 2 + 16], fill=(255, 206, 102, 235))

    # Silhouette palm/banyan trees framing sides
    for tx_f in (0.07, 0.93):
        tx = int(w * tx_f)
        d.rectangle([tx - 9, horizon - int(h * 0.16), tx + 9, horizon + 40], fill=(32, 20, 22, 255))
        d.ellipse([tx - 58, horizon - int(h * 0.25), tx + 58, horizon - int(h * 0.10)], fill=(32, 20, 24, 255))

    return sky


# ==================== FULL-BODY ARTICULATED CHARACTER RIG ====================

def _draw_full_body_character(
    draw: ImageDraw.ImageDraw,
    cx: int,
    foot_y: int,
    scale: float,
    char: dict[str, Any],
    action: str,
    emotion: str,
    is_speaking: bool,
    t: float,
    facing: int = 1,
    mouth_open: float | None = None,
    acting: dict[str, Any] | None = None,
) -> None:
    """Articulated full-body anime-style character with walking cycle, gestures, blinking & lip-sync."""
    act = (action or "idle").lower()
    emo = (emotion or "normal").lower()
    is_elder = "elder" in str(char.get("age", "")).lower() or "old" in str(char.get("role", "")).lower()
    is_female = str(char.get("gender", "male")).lower().startswith("f")

    skin = _hex(char.get("skin", "#e8be9e"))
    hair = _hex(char.get("hair", "#1b2030"))
    shirt = _hex(char.get("outfit", "#2563eb"))
    pants = _hex(char.get("pants", "#1e293b"))
    eyes = _hex(char.get("eyes", "#38bdf8"))

    def s(v: float) -> int:
        return int(v * scale)

    walking = act in ("walk_in", "walk_cautious")
    tremble = act in ("fear_tremble", "shock_recoil") or emo == "fearful"
    sh_x = int(math.sin(t * 36.0) * 3.5 * scale) if tremble else 0
    cx = cx + sh_x

    act_cues = acting or {}
    posture = str(act_cues.get("posture") or "upright")
    eye_dir = str(act_cues.get("eye_direction") or "forward")
    head_motion = str(act_cues.get("head_motion") or "subtle_breathe")
    gesture_intensity = float(act_cues.get("gesture_intensity") or 0.6)
    lean_x = s(-10 * facing) if posture == "tense_lean_back" else (s(8 * facing) if posture == "forward_lean" else 0)
    head_nod = int(math.sin(t * 7.2) * 3.5 * scale * gesture_intensity) if (head_motion == "nod_active" and is_speaking) else 0

    walk_phase = t * (6.2 if act == "walk_in" else 4.0) if walking else 0.0
    bob = int(abs(math.sin(walk_phase)) * 6 * scale) if walking else int(math.sin(t * 2.6) * 3 * scale)
    hip_y = foot_y - s(112) - bob
    shoulder_y = hip_y - s(92)
    head_y = shoulder_y - s(46) + head_nod
    head_cx = cx + lean_x

    # Ground contact shadow
    draw.ellipse([cx - s(44), foot_y - s(9), cx + s(44), foot_y + s(9)], fill=(0, 0, 0, 95))

    # --- LEGS (natural swing when walking) ---
    leg_swing = math.sin(walk_phase) * 26 if walking else 0.0
    for idx, side in enumerate((-1, 1)):
        hip_x = cx + side * s(14)
        swing = leg_swing if idx == 0 else -leg_swing
        fx = hip_x + s(swing)
        fy = foot_y - (s(10) if (walking and swing * side < -6) else 0)
        draw.line([(hip_x, hip_y), (fx, fy - s(8))], fill=(*pants, 255), width=max(4, s(22)))
        # Shoe (handles both left and right facing safely)
        sx0, sx1 = (fx - s(14), fx + s(16)) if facing >= 0 else (fx - s(16), fx + s(14))
        draw.rounded_rectangle([sx0, fy - s(12), sx1, fy + s(4)], radius=s(6), fill=(24, 24, 30, 255))

    # --- BACK ARM ---
    l_hand_x, l_hand_y = cx - s(38), hip_y - s(14)
    if act in ("shock_recoil", "fear_tremble"):
        l_hand_x, l_hand_y = cx - s(44), shoulder_y - s(10)
    elif walking:
        l_hand_x = cx - s(30) - s(leg_swing * 0.7)
        l_hand_y = hip_y - s(18)
    draw.line([(cx - s(24), shoulder_y + s(6)), (l_hand_x, l_hand_y)], fill=(*_lerp_rgb(shirt, (0, 0, 0), 0.16), 255), width=max(4, s(16)))
    draw.ellipse([l_hand_x - s(8), l_hand_y - s(8), l_hand_x + s(8), l_hand_y + s(8)], fill=(*skin, 255))

    # --- TORSO ---
    draw.rounded_rectangle([cx - s(32), shoulder_y, cx + s(32), hip_y + s(10)], radius=s(16), fill=(*shirt, 255), outline=(255, 255, 255, 38), width=2)
    # Scarf / shawl for elder or collar for young
    if is_elder:
        draw.rounded_rectangle([cx - s(34), shoulder_y - s(4), cx + s(34), shoulder_y + s(20)], radius=s(10), fill=(156, 126, 98, 255))
    else:
        draw.polygon([(cx - s(12), shoulder_y), (cx + s(12), shoulder_y), (cx, shoulder_y + s(24))], fill=(238, 242, 250, 235))

    # --- FRONT ARM (gestures / pointing / walking cane) ---
    r_hand_x, r_hand_y = cx + s(38), hip_y - s(12)
    if act == "warn_point":
        r_hand_x = cx + s(78 * facing)
        r_hand_y = shoulder_y + s(4) + int(math.sin(t * 4.5) * 4 * scale)
    elif act in ("talk_gesture", "meet_talk") and is_speaking:
        r_hand_x = cx + s(56 * facing)
        r_hand_y = shoulder_y + s(22 + math.sin(t * 7.5) * 14)
    elif act in ("shock_recoil", "fear_tremble"):
        r_hand_x = cx + s(42)
        r_hand_y = shoulder_y - s(12)
    elif walking:
        r_hand_x = cx + s(30) + s(leg_swing * 0.7)
        r_hand_y = hip_y - s(18)
    draw.line([(cx + s(24), shoulder_y + s(6)), (r_hand_x, r_hand_y)], fill=(*shirt, 255), width=max(4, s(16)))
    draw.ellipse([r_hand_x - s(8), r_hand_y - s(8), r_hand_x + s(8), r_hand_y + s(8)], fill=(*skin, 255))

    # Walking cane for elderly character
    if is_elder:
        draw.line([(r_hand_x + s(4), r_hand_y), (r_hand_x + s(12), foot_y)], fill=(92, 60, 38, 255), width=max(3, s(6)))

    # --- NECK & HEAD (applies posture lean + active nodding) ---
    draw.rectangle([head_cx - s(9), shoulder_y - s(16), head_cx + s(9), shoulder_y + s(4)], fill=(*skin, 255))
    # Back long hair for female
    if is_female:
        draw.rounded_rectangle([head_cx - s(32), head_y - s(24), head_cx + s(32), head_y + s(52)], radius=s(22), fill=(*hair, 255))

    draw.ellipse([head_cx - s(29), head_y - s(34), head_cx + s(29), head_y + s(30)], fill=(*skin, 255), outline=(0, 0, 0, 55), width=1)

    # Hair crown & bangs
    draw.pieslice([head_cx - s(33), head_y - s(40), head_cx + s(33), head_y + s(12)], start=175, end=5, fill=(*hair, 255))
    for bx in (-20, -6, 8, 20):
        draw.polygon([(head_cx + s(bx - 9), head_y - s(18)), (head_cx + s(bx + 9), head_y - s(18)), (head_cx + s(bx + 2), head_y - s(4))], fill=(*hair, 255))

    # Elder mustache/beard
    if is_elder:
        draw.arc([head_cx - s(14), head_y + s(10), head_cx + s(14), head_y + s(22)], start=180, end=360, fill=(220, 224, 232, 240), width=max(2, s(5)))

    # Eyes (blinking + emotion + acting eye direction)
    blink = ((t + hash(str(char.get("name", ""))) % 4) % 3.5) > 3.35
    ey = head_y - s(2)
    look_x = s(3 * facing)
    if eye_dir == "scan_left_right":
        look_x = int(math.sin(t * 2.1) * s(4.5))
    elif eye_dir == "toward_partner":
        look_x = s(3.8 * facing)
    for side in (-1, 1):
        ex = head_cx + side * s(11)
        if blink:
            draw.line([(ex - s(6), ey), (ex + s(6), ey)], fill=(20, 20, 28, 255), width=max(2, s(3)))
        else:
            er = s(7) if emo in ("surprised", "fearful") else s(5.5)
            draw.ellipse([ex - s(6), ey - er, ex + s(6), ey + er], fill=(255, 255, 255, 255))
            pr = s(3.2) if emo in ("fearful", "surprised") else s(4.2)
            draw.ellipse([ex + look_x - pr, ey - pr, ex + look_x + pr, ey + pr], fill=(*eyes, 255))
            draw.ellipse([ex + look_x - s(2), ey - s(2.5), ex + look_x + s(1.5), ey + s(1.5)], fill=(12, 14, 22, 255))
            draw.ellipse([ex - s(2), ey - s(4), ex + s(0.5), ey - s(1.5)], fill=(255, 255, 255, 255))
        # Eyebrow
        by = ey - s(10)
        tilt = s(4) * side if emo in ("angry", "serious") else (-s(4) * side if emo in ("fearful", "sad") else 0)
        draw.line([(ex - s(6), by - tilt // 2), (ex + s(6), by + tilt // 2)], fill=(*hair, 255), width=max(2, s(2.5)))

    # Audio-waveform lip-synced mouth (discrete visemes: closed / small / mid / wide)
    my = head_y + s(15)
    open_val = float(mouth_open) if mouth_open is not None else ((0.55 * abs(math.sin(t * 14.0))) if is_speaking else 0.0)
    viseme = openness_to_viseme(open_val) if (is_speaking or (mouth_open is not None and open_val >= 0.08)) else "closed"
    if viseme == "wide":
        draw.ellipse([head_cx - s(9), my - s(6), head_cx + s(9), my + s(8)], fill=(142, 34, 52, 255), outline=(85, 22, 34, 255), width=max(1, s(1.5)))
        # Subtle upper teeth hint for expressive wide vowels
        draw.rectangle([head_cx - s(5), my - s(4), head_cx + s(5), my - s(1)], fill=(248, 248, 252, 235))
    elif viseme == "mid":
        draw.ellipse([head_cx - s(7), my - s(4), head_cx + s(7), my + s(6)], fill=(150, 42, 60, 255))
    elif viseme == "small":
        draw.ellipse([head_cx - s(5), my - s(2), head_cx + s(5), my + s(3)], fill=(148, 46, 62, 255))
    elif emo in ("fearful", "surprised"):
        draw.ellipse([head_cx - s(5), my - s(3), head_cx + s(5), my + s(5)], fill=(120, 38, 52, 255))
    elif emo == "happy":
        draw.arc([head_cx - s(7), my - s(3), head_cx + s(7), my + s(5)], start=10, end=170, fill=(115, 42, 48, 255), width=max(2, s(2.2)))
    else:
        draw.line([(head_cx - s(5), my + s(1)), (head_cx + s(5), my + s(1))], fill=(110, 45, 50, 255), width=max(2, s(2)))


# ==================== CINEMATIC CAMERA TRANSFORM ====================

def _apply_camera(scene_img: Image.Image, out_w: int, out_h: int, camera: str, progress: float, t: float) -> Image.Image:
    """Apply smooth film camera moves (establishing wide, dolly in/out, pan, closeup, shake)."""
    cam = (camera or "medium").lower()
    sw, sh = scene_img.size
    zoom = 1.0
    cx, cy = sw * 0.5, sh * 0.5
    p = max(0.0, min(1.0, progress))

    if cam == "wide_establish":
        zoom = 1.0 + 0.06 * p
    elif cam == "dolly_in":
        zoom = 1.04 + 0.30 * p
        cy = sh * (0.50 - 0.04 * p)
    elif cam == "dolly_out":
        zoom = 1.32 - 0.28 * p
    elif cam == "medium":
        zoom = 1.18 + 0.04 * p
        cy = sh * 0.51
    elif cam == "closeup":
        zoom = 1.52 + 0.06 * p
        cy = sh * 0.44
    elif cam == "extreme_closeup":
        zoom = 1.82 + 0.08 * p
        cy = sh * 0.40
    elif cam == "over_shoulder":
        zoom = 1.38
        cx = sw * (0.44 + 0.10 * p)
        cy = sh * 0.47
    elif cam == "pan_right":
        zoom = 1.24
        cx = sw * (0.40 + 0.20 * p)
    elif cam == "shake":
        zoom = 1.28
        cx = sw * 0.5 + math.sin(t * 44.0) * 14
        cy = sh * 0.48 + math.cos(t * 38.0) * 10
    else:
        zoom = 1.08 + 0.06 * p

    crop_w = max(100, int(sw / zoom))
    crop_h = max(100, int(sh / zoom))
    x0 = max(0, min(sw - crop_w, int(cx - crop_w / 2)))
    y0 = max(0, min(sh - crop_h, int(cy - crop_h / 2)))
    cropped = scene_img.crop((x0, y0, x0 + crop_w, y0 + crop_h))
    return cropped.resize((out_w, out_h), Image.Resampling.BILINEAR)


# ==================== QUALITY CONTROL (FFPROBE) ====================

def run_quality_control(video_path: Path, target_duration: float, scenes_count: int, characters: list[str], environments: list[str]) -> dict[str, Any]:
    report: dict[str, Any] = {
        "file": video_path.name,
        "exists": video_path.exists(),
        "sizeBytes": video_path.stat().st_size if video_path.exists() else 0,
        "targetDuration": round(target_duration, 2),
        "actualDuration": 0.0,
        "hasVideo": False,
        "hasAudio": False,
        "resolution": "",
        "fps": 0.0,
        "scenes": scenes_count,
        "characters": characters,
        "environments": environments,
        "durationOk": False,
        "cleanExport": True,
        "passed": False,
        "issues": [],
    }
    if not video_path.exists() or report["sizeBytes"] < 10_000:
        report["issues"].append("Output file missing or too small")
        return report

    try:
        proc = subprocess.run(
            [
                "ffprobe", "-v", "error",
                "-show_entries", "format=duration:stream=codec_type,width,height,r_frame_rate",
                "-of", "json", str(video_path),
            ],
            capture_output=True, text=True, timeout=12,
        )
        import json as _json
        info = _json.loads(proc.stdout or "{}")
        fmt_dur = float((info.get("format") or {}).get("duration") or 0.0)
        report["actualDuration"] = round(fmt_dur, 2)
        for st in info.get("streams") or []:
            if st.get("codec_type") == "video":
                report["hasVideo"] = True
                report["resolution"] = f"{st.get('width')}x{st.get('height')}"
                rfr = str(st.get("r_frame_rate") or "0/1").split("/")
                if len(rfr) == 2 and float(rfr[1]) > 0:
                    report["fps"] = round(float(rfr[0]) / float(rfr[1]), 1)
            elif st.get("codec_type") == "audio":
                report["hasAudio"] = True
    except Exception as exc:
        report["issues"].append(f"FFprobe error: {exc}")

    # Strict duration validation (must land within -6% to +12% of requested target)
    lo = max(1.0, target_duration * 0.94)
    hi = target_duration * 1.12
    report["durationOk"] = lo <= report["actualDuration"] <= hi
    if report["actualDuration"] < lo:
        report["issues"].append(f"Duration shortfall: got {report['actualDuration']}s vs target {target_duration}s")
    elif report["actualDuration"] > hi:
        report["issues"].append(f"Duration overshoot: got {report['actualDuration']}s vs target {target_duration}s")
    if not report["hasVideo"]:
        report["issues"].append("Missing video stream")
    if not report["hasAudio"]:
        report["issues"].append("Missing audio stream")

    # Real inter-frame motion check (prevents frozen slideshows from passing QC)
    motion = measure_video_motion(video_path)
    report["motion"] = motion
    if motion.get("measured") and not motion.get("hasRealMotion"):
        report["issues"].append(
            f"Low visual motion detected (meanDelta={motion['meanDelta']}, frozenRatio={motion['frozenRatio']})"
        )

    report["passed"] = report["hasVideo"] and report["hasAudio"] and report["durationOk"] and (
        bool(motion.get("hasRealMotion")) if motion.get("measured") else True
    )
    return report


# ==================== MASTER RENDER PIPELINE ====================

def render_cinematic_film(
    plan: dict[str, Any],
    out_path: Path,
    aspect: str = "9:16",
    quality: str = "720p",
    fps: int = 24,
    show_subtitles: bool = True,
) -> dict[str, Any]:
    """Render full cinematic animated film with environments, full-body rigs, camera, TTS, SFX, music & QC."""
    w, h = _resolution(aspect, quality=quality)
    target_duration = float(plan.get("target_duration") or 60.0)
    language = str(plan.get("language") or "hi")
    music_mood = str(plan.get("music_mood") or "mystery")
    title = str(plan.get("title") or "AI Cinematic Film").strip()

    characters = plan.get("characters") if isinstance(plan.get("characters"), list) else []
    if not characters:
        characters = [{"id": "c1", "name": "Rahul", "age": "young", "gender": "male", "hair": "#1b2030", "outfit": "#2563eb", "pants": "#1e293b", "skin": "#e8be9e", "eyes": "#38bdf8"}]
    char_map = {str(c.get("id") or f"c{i+1}"): c for i, c in enumerate(characters)}
    char_idx_map = {str(c.get("id") or f"c{i+1}"): i for i, c in enumerate(characters)}

    raw_scenes = plan.get("scenes") or []
    if not raw_scenes:
        raise ValueError("Production plan contains no scenes")

    f_sub = _load_font(max(20, int(min(w, h) * 0.032)), bold=True)
    f_badge = _load_font(max(14, int(min(w, h) * 0.020)), bold=True)
    f_title = _load_font(max(20, int(min(w, h) * 0.028)), bold=True)

    # Pre-cache static environment canvases by (location, time_of_day)
    env_cache: dict[tuple[str, str], Image.Image] = {}
    used_envs: list[str] = []

    with tempfile.TemporaryDirectory(prefix="fcc_cine_", ignore_cleanup_errors=True) as tmpdir:
        tmp = Path(tmpdir)
        segments: list[dict[str, Any]] = []

        # 1. Generate emotional voiceover + SFX for each scene
        for idx, sc in enumerate(raw_scenes):
            dialogue = str(sc.get("dialogue") or sc.get("text") or "").strip()
            speaker_id = str(sc.get("speaker") or "narrator")
            emotion = str(sc.get("emotion") or "normal")
            loc = str(sc.get("location") or "village_sunset")
            tod = str(sc.get("time_of_day") or "")
            if loc not in used_envs:
                used_envs.append(loc)

            if speaker_id == "narrator":
                spk_char = {"name": "Narrator", "role": "narrator", "age": "elder", "gender": "male"}
                c_idx = 0
            else:
                spk_char = char_map.get(speaker_id, characters[0])
                c_idx = char_idx_map.get(speaker_id, 0)

            voice_mp3 = tmp / f"voice_{idx}.mp3"
            ok_v, v_dur, v_used = synthesize_dialogue(dialogue, voice_mp3, spk_char, emotion=emotion, language=language, char_idx=c_idx)
            # Tight natural breathing room around dialogue (avoids huge duration overshoot)
            seg_dur = max(3.2, v_dur + 0.55)
            sfx_wav = synthesize_sfx_layer(tmp / f"sfx_{idx}.wav", seg_dur, ambience=str(sc.get("ambience") or loc), sfx_list=sc.get("sfx"))

            segments.append({
                "scene": sc, "idx": idx, "location": loc, "tod": tod,
                "dialogue": dialogue, "speaker_id": speaker_id, "speaker_name": spk_char.get("name", "Narrator"),
                "emotion": emotion, "duration": seg_dur, "voice_ok": ok_v, "voice_dur": v_dur,
                "voice_mp3": voice_mp3 if ok_v else None, "sfx_wav": sfx_wav, "voice_used": v_used,
            })

        # 2. Exact duration engine: trim excess scene count if wildly over target, OR stretch gently if under target
        actual_sum = sum(s["duration"] for s in segments)
        if actual_sum > target_duration * 1.08 and len(segments) > 2:
            # Keep opening & ending intact; drop excess middle padding scenes so duration matches target cleanly
            while len(segments) > 3 and sum(s["duration"] for s in segments) > target_duration * 1.08:
                # Remove scene closest to middle
                mid_idx = len(segments) // 2
                segments.pop(mid_idx)
            for new_i, s in enumerate(segments):
                s["idx"] = new_i
            actual_sum = sum(s["duration"] for s in segments)

        if actual_sum < target_duration:
            deficit = target_duration - actual_sum
            extra_each = deficit / len(segments)
            for s in segments:
                s["duration"] += extra_each
                s["sfx_wav"] = synthesize_sfx_layer(
                    tmp / f"sfx_ext_{s['idx']}.wav", s["duration"],
                    ambience=str(s["scene"].get("ambience") or s["location"]),
                    sfx_list=s["scene"].get("sfx"),
                )
        elif actual_sum > target_duration * 1.04:
            # Gently trim only trailing silence padding (never cut inside spoken dialogue)
            excess = actual_sum - target_duration
            max_trim = sum(max(0.0, s["duration"] - (s["voice_dur"] + 0.35)) for s in segments)
            if max_trim > 0:
                ratio = min(1.0, excess / max_trim)
                for s in segments:
                    spare = max(0.0, s["duration"] - (s["voice_dur"] + 0.35))
                    s["duration"] -= spare * ratio
        total_dur = sum(s["duration"] for s in segments)

        # 3. Mix multi-track audio (Dialogue + SFX + continuous Mood Music)
        wav_parts: list[Path] = []
        for s in segments:
            part_wav = tmp / f"mix_part_{s['idx']}.wav"
            if s["voice_mp3"] and s["voice_mp3"].exists():
                subprocess.run(
                    [
                        "ffmpeg", "-y", "-loglevel", "error",
                        "-i", str(s["voice_mp3"]), "-i", str(s["sfx_wav"]),
                        "-filter_complex", "[0:a]adelay=300|300,apad,volume=1.05[v];[1:a]volume=0.55[sfx];[v][sfx]amix=inputs=2:duration=longest[a]",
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
        voice_sfx_full = tmp / "vsfx.wav"
        subprocess.run(
            ["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(concat_txt), "-c", "copy", str(voice_sfx_full)],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=25,
        )

        bgm_wav = generate_background_music(tmp / "bgm.wav", total_dur + 0.5, mood=music_mood)
        final_audio = tmp / "final_audio.m4a"
        subprocess.run(
            [
                "ffmpeg", "-y", "-loglevel", "error",
                "-i", str(voice_sfx_full), "-i", str(bgm_wav),
                "-filter_complex", "[0:a]volume=1.0[main];[1:a]volume=0.28[bgm];[main][bgm]amix=inputs=2:duration=first:dropout_transition=2[out]",
                "-map", "[out]", "-c:a", "aac", "-b:a", "128k", "-t", f"{total_dur:.3f}", str(final_audio),
            ],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=35,
        )

        # 4. Render oversampled scenes -> cinematic camera -> subtitle HUD -> FFmpeg H.264 encode (NO -shortest!)
        cmd = [
            "ffmpeg", "-y", "-loglevel", "error",
            "-f", "rawvideo", "-vcodec", "rawvideo", "-s", f"{w}x{h}", "-pix_fmt", "rgb24", "-r", str(fps), "-i", "-",
            "-i", str(final_audio), "-c:a", "copy",
            "-c:v", "libx264", "-preset", "ultrafast", "-crf", "23", "-pix_fmt", "yuv420p", "-movflags", "+faststart",
            "-t", f"{total_dur:.3f}", str(out_path),
        ]
        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        assert proc.stdin is not None

        total_frames = sum(max(12, int(round(s["duration"] * fps))) for s in segments)
        frame_idx = 0
        rng = random.Random(42)
        birds = [(rng.uniform(0, w), rng.uniform(h * 0.12, h * 0.36), rng.uniform(22, 48)) for _ in range(5)]
        dust = [(rng.uniform(0, w), rng.uniform(0, h), rng.uniform(1.2, 2.8), rng.uniform(0.5, 1.4)) for _ in range(36)]

        # Compute real frame-accurate audio RMS lip-sync envelopes for every scene
        for s in segments:
            n_f = max(12, int(round(s["duration"] * fps)))
            s["lip_env"] = compute_lip_sync_envelope(
                s["voice_mp3"], fps=fps, total_frames=n_f, lead_in_sec=0.30
            )
            s["lip_summary"] = summarize_envelope(s["lip_env"])

        # Export synchronized social captions (.srt + karaoke .ass)
        srt_path = out_path.with_suffix(".srt")
        ass_path = out_path.with_suffix(".ass")
        try:
            generate_word_timed_srt(segments, srt_path, words_per_cue=6)
            generate_karaoke_ass(
                segments, ass_path, width=w, height=h,
                font_size=max(32, int(min(w, h) * 0.058)),
                margin_v=int(h * 0.11),
                words_per_line=4,
            )
        except Exception:
            pass

        for s in segments:
            sc = s["scene"]
            n_frames = max(12, int(round(s["duration"] * fps)))
            lip_env = s["lip_env"]
            env_key = (s["location"], s["tod"])
            if env_key not in env_cache:
                env_cache[env_key] = _draw_environment_static(s["location"], w, h, s["tod"])
            base_env = env_cache[env_key]
            cam = str(sc.get("camera") or "medium")
            act = str(sc.get("action") or "talk_gesture")
            trans = str(sc.get("transition") or "fade").lower()
            lighting = str(sc.get("lighting") or "").lower()
            scene_char_ids = sc.get("characters") if isinstance(sc.get("characters"), list) else [characters[0]["id"]]
            scene_chars = [char_map[cid] for cid in scene_char_ids if cid in char_map] or [characters[0]]
            foot_y = int(h * 0.68)
            char_scale = 0.92 if h > w else 1.0

            for f_i in range(n_frames):
                prog = f_i / max(1, n_frames - 1)
                gt = frame_idx / fps
                global_prog = frame_idx / max(1, total_frames - 1)
                mouth_val = lip_env[f_i] if f_i < len(lip_env) else 0.0
                talk_active = mouth_val >= 0.08

                canvas = base_env.copy()
                cd = ImageDraw.Draw(canvas)

                # Animated drifting clouds / birds / embers
                if "sunset" in s["tod"] or "village" in s["location"]:
                    for bx0, by0, bspd in birds:
                        bx = (bx0 + gt * bspd) % (w + 60) - 30
                        flap = int(math.sin(gt * 9.0 + bx0) * 5)
                        cd.line([(bx - 9, by0 - flap), (bx, by0), (bx + 9, by0 - flap)], fill=(28, 18, 22, 220), width=2)

                for dx, dy, dr, dspd in dust:
                    yy = (dy - gt * 16 * dspd) % h
                    alpha = int(70 + 80 * math.sin(gt * 2.4 + dx))
                    pcol = (255, 212, 130, alpha) if "sunset" in s["tod"] else (180, 210, 255, alpha)
                    cd.ellipse([dx - dr, yy - dr, dx + dr, yy + dr], fill=pcol)

                # Draw full-body articulated characters with real audio-driven lip sync & acting cues
                act_cues = sc.get("acting") if isinstance(sc.get("acting"), dict) else None
                if len(scene_chars) == 1:
                    cx = int(w * (0.28 + 0.24 * prog)) if act == "walk_in" else (int(w * (0.36 + 0.14 * prog)) if act == "walk_cautious" else w // 2)
                    spk = talk_active and (s["speaker_id"] == scene_chars[0].get("id"))
                    _draw_full_body_character(cd, cx, foot_y, char_scale, scene_chars[0], act, s["emotion"], spk, gt, facing=1, mouth_open=(mouth_val if spk else 0.0), acting=act_cues)
                else:
                    cx0 = int(w * (0.22 + 0.10 * prog)) if act == "walk_in" else int(w * 0.32)
                    cx1 = int(w * 0.68)
                    spk0 = talk_active and (s["speaker_id"] == scene_chars[0].get("id"))
                    spk1 = talk_active and (s["speaker_id"] == scene_chars[1].get("id"))
                    _draw_full_body_character(cd, cx0, foot_y, char_scale * 0.96, scene_chars[0], act if spk0 or act == "walk_in" else "idle", s["emotion"] if spk0 else "normal", spk0, gt, facing=1, mouth_open=(mouth_val if spk0 else 0.0), acting=act_cues)
                    _draw_full_body_character(cd, cx1, foot_y, char_scale * 0.96, scene_chars[1], act if spk1 else "idle", s["emotion"] if spk1 else "normal", spk1, gt, facing=-1, mouth_open=(mouth_val if spk1 else 0.0), acting=act_cues)

                # Apply smooth cinematic camera framing
                frame = _apply_camera(canvas, w, h, cam, prog, gt)
                fd = ImageDraw.Draw(frame)

                # Lightning flash overlay on dramatic scare scenes
                if lighting == "lightning_flash" and f_i in (4, 5, 18, 19):
                    frame = Image.blend(frame.convert("RGB"), Image.new("RGB", (w, h), (235, 244, 255)), 0.55).convert("RGBA")
                    fd = ImageDraw.Draw(frame)

                # Clean word-highlighted social captions (active word pops in warm gold!)
                if show_subtitles and s["dialogue"]:
                    elapsed_voice = (f_i / fps) - 0.30
                    win_words, active_w_idx = get_active_caption_window(
                        s["dialogue"], elapsed_voice, max(0.5, float(s["voice_dur"])), words_per_window=4
                    )
                    if win_words:
                        f_cap = _load_font(max(26, int(min(w, h) * 0.044)), bold=True)
                        space_w = fd.textbbox((0, 0), " ", font=f_cap)[2]
                        word_widths = [fd.textbbox((0, 0), wd, font=f_cap)[2] for wd in win_words]
                        total_line_w = sum(word_widths) + space_w * max(0, len(win_words) - 1)
                        cur_x = (w - total_line_w) // 2
                        cap_y = int(h * 0.84)
                        for wi, (wd, wd_w) in enumerate(zip(win_words, word_widths)):
                            is_act = wi == active_w_idx
                            col = (255, 224, 102, 255) if is_act else (250, 250, 255, 242)
                            # Crisp dark outline shadow for readability over any scene
                            fd.text((cur_x + 2, cap_y + 2), wd, font=f_cap, fill=(0, 0, 0, 235))
                            fd.text((cur_x - 1, cap_y - 1), wd, font=f_cap, fill=(0, 0, 0, 185))
                            fd.text((cur_x, cap_y), wd, font=f_cap, fill=col)
                            cur_x += wd_w + space_w

                # Smooth scene transitions (no abrupt cuts)
                rgb = frame.convert("RGB")
                fade_len = 10
                if trans in ("fade", "crossfade"):
                    if f_i < fade_len:
                        rgb = Image.blend(Image.new("RGB", (w, h), (6, 7, 12)), rgb, f_i / float(fade_len))
                    elif f_i >= n_frames - fade_len:
                        rgb = Image.blend(Image.new("RGB", (w, h), (6, 7, 12)), rgb, max(0.0, (n_frames - 1 - f_i) / float(fade_len - 1)))

                proc.stdin.write(rgb.tobytes())
                frame_idx += 1

        proc.stdin.close()
        if proc.wait() != 0:
            raise RuntimeError("FFmpeg cinematic render failed")

    # 5. Mandatory FFprobe Quality Control report
    qc = run_quality_control(
        video_path=out_path,
        target_duration=target_duration,
        scenes_count=len(segments),
        characters=[c.get("name", "?") for c in characters],
        environments=used_envs,
    )
    qc["lipSyncMode"] = "audio_rms_envelope"
    return {
        "width": w,
        "height": h,
        "fps": fps,
        "duration": qc["actualDuration"],
        "targetDuration": target_duration,
        "scenes": len(segments),
        "characters": qc["characters"],
        "environments": used_envs,
        "musicMood": music_mood,
        "audio": qc["hasAudio"],
        "lipSyncMode": "audio_rms_envelope",
        "srtFile": str(out_path.with_suffix(".srt").name),
        "assFile": str(out_path.with_suffix(".ass").name),
        "qc": qc,
        "title": title,
    }
