"""FCC Studio Media Engine v2 — Multi-Theme, Multi-Layout Pillow + FFmpeg Storytelling Renderer."""

from __future__ import annotations

import math
import random
import subprocess
import textwrap
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFilter, ImageFont

THEME_PRESETS: dict[str, list[str]] = {
    "cyberpunk": ["#070414", "#18082e", "#00f5ff", "#ff2a85", "#f8fafc"],
    "neon": ["#060714", "#120d2b", "#22d3ee", "#e879f9", "#f8fafc"],
    "warm": ["#140806", "#2b100b", "#ff7b3b", "#ffd166", "#fff8f1"],
    "sunset": ["#160918", "#351226", "#ff5e62", "#ff9966", "#fff7ed"],
    "emerald": ["#04120e", "#09261e", "#10b981", "#34d399", "#ecfdf5"],
    "minimal": ["#050506", "#0d0d10", "#f4f4f5", "#71717a", "#ffffff"],
    "light_clean": ["#f4f6fb", "#e6ebf5", "#2563eb", "#7c3aed", "#0f172a"],
    "explainer": ["#091324", "#11223d", "#38bdf8", "#818cf8", "#f8fafc"],
    "cinematic": ["#080b14", "#141d33", "#4f8cff", "#a78bfa", "#f5f7ff"],
    "royal": ["#0c071a", "#1e1238", "#a855f7", "#f59e0b", "#faf5ff"],
}


def _hex_to_rgb(value: str, fallback: tuple[int, int, int] = (79, 140, 255)) -> tuple[int, int, int]:
    v = (value or "").strip().lstrip("#")
    if len(v) == 3:
        v = "".join(c * 2 for c in v)
    if len(v) != 6:
        return fallback
    try:
        return (int(v[0:2], 16), int(v[2:4], 16), int(v[4:6], 16))
    except Exception:
        return fallback


def _lerp_color(c1: tuple[int, int, int], c2: tuple[int, int, int], t: float) -> tuple[int, int, int]:
    t = max(0.0, min(1.0, t))
    return (
        int(c1[0] + (c2[0] - c1[0]) * t),
        int(c1[1] + (c2[1] - c1[1]) * t),
        int(c1[2] + (c2[2] - c1[2]) * t),
    )


def _ease_out_cubic(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 1.0 - (1.0 - t) ** 3


def _luminance(rgb: tuple[int, int, int]) -> float:
    return (0.299 * rgb[0] + 0.587 * rgb[1] + 0.114 * rgb[2]) / 255.0


def _load_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = (
        [r"C:\Windows\Fonts\segoeuib.ttf", r"C:\Windows\Fonts\arialbd.ttf", r"C:\Windows\Fonts\calibrib.ttf"]
        if bold
        else [r"C:\Windows\Fonts\segoeui.ttf", r"C:\Windows\Fonts\arial.ttf", r"C:\Windows\Fonts\calibri.ttf"]
    )
    for fp in candidates:
        if Path(fp).exists():
            try:
                return ImageFont.truetype(fp, size=size)
            except Exception:
                continue
    return ImageFont.load_default()


def _aspect_size(aspect: str, for_video: bool = False) -> tuple[int, int]:
    if for_video:
        if aspect == "16:9":
            return (1280, 720)
        if aspect == "1:1":
            return (720, 720)
        return (720, 1280)
    if aspect == "9:16":
        return (1080, 1920)
    if aspect == "1:1":
        return (1080, 1080)
    return (1280, 720)


def _pick_theme_key(brief: dict[str, Any], style: str) -> str:
    t = str(brief.get("theme") or style or "").lower().strip()
    if t in THEME_PRESETS:
        return t
    blob = f"{brief.get('title', '')} {brief.get('headline', '')} {brief.get('mood', '')}".lower()
    if any(k in blob for k in ("cyber", "hack", "matrix", "crypto", "neon", "future")):
        return "cyberpunk"
    if any(k in blob for k in ("money", "finance", "growth", "health", "fitness", "nature", "green", "profit")):
        return "emerald"
    if any(k in blob for k in ("love", "sunset", "fire", "motivat", "energy", "food", "india", "warm", "story")):
        return "warm"
    if any(k in blob for k in ("minimal", "habit", "calm", "dan koe", "black", "simple", "focus")):
        return "minimal"
    if any(k in blob for k in ("luxury", "gold", "brand", "royal", "magic", "ai")):
        return "royal"
    return "cinematic"


def _parse_palette(brief: dict[str, Any], style: str) -> tuple[list[tuple[int, int, int]], str]:
    key = _pick_theme_key(brief, style)
    preset = THEME_PRESETS.get(key, THEME_PRESETS["cinematic"])
    raw = brief.get("palette") if isinstance(brief.get("palette"), list) else []
    use = raw if len(raw) >= 5 else preset
    colors = [_hex_to_rgb(str(use[i]), _hex_to_rgb(preset[i])) for i in range(5)]
    return colors, key


def _make_theme_bg(
    width: int,
    height: int,
    top_rgb: tuple[int, int, int],
    bottom_rgb: tuple[int, int, int],
    accent_rgb: tuple[int, int, int],
    accent2_rgb: tuple[int, int, int],
    theme_key: str,
) -> Image.Image:
    base = Image.new("RGB", (width, height), top_rgb)
    draw = ImageDraw.Draw(base)
    for y in range(height):
        t = y / max(1, height - 1)
        draw.line([(0, y), (width, y)], fill=_lerp_color(top_rgb, bottom_rgb, t))

    overlay = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)

    if theme_key == "minimal":
        # Pure architectural grid
        gd = ImageDraw.Draw(base.convert("RGBA"))
        step = max(60, min(width, height) // 10)
        for x in range(0, width, step):
            gd.line([(x, 0), (x, height)], fill=(255, 255, 255, 10), width=1)
        for y in range(0, height, step):
            gd.line([(0, y), (width, y)], fill=(255, 255, 255, 10), width=1)
        return gd._image

    if theme_key in ("cyberpunk", "neon"):
        # Perspective grid floor at bottom
        r1 = int(min(width, height) * 0.48)
        od.ellipse([width * 0.5 - r1, height * 0.28 - r1, width * 0.5 + r1, height * 0.28 + r1], fill=(*accent_rgb, 68))
        od.ellipse([width * 0.8 - r1 // 2, height * 0.78 - r1 // 2, width * 0.8 + r1 // 2, height * 0.78 + r1 // 2], fill=(*accent2_rgb, 60))
        overlay = overlay.filter(ImageFilter.GaussianBlur(radius=int(min(width, height) * 0.13)))
        combined = Image.alpha_composite(base.convert("RGBA"), overlay)
        gd = ImageDraw.Draw(combined)
        horizon = int(height * 0.72)
        for i in range(1, 7):
            yy = horizon + int(((i / 6.0) ** 1.7) * (height - horizon))
            gd.line([(0, yy), (width, yy)], fill=(*accent_rgb, 48), width=1)
        for k in range(-5, 6):
            gd.line([(width // 2 + k * 28, horizon), (width // 2 + k * 190, height)], fill=(*accent2_rgb, 36), width=1)
        return combined

    if theme_key in ("warm", "sunset"):
        r1 = int(min(width, height) * 0.52)
        od.ellipse([width * 0.5 - r1, height * 0.22 - r1, width * 0.5 + r1, height * 0.22 + r1], fill=(*accent_rgb, 88))
        od.ellipse([width * 0.25 - r1 // 2, height * 0.85 - r1 // 2, width * 0.25 + r1 // 2, height * 0.85 + r1 // 2], fill=(*accent2_rgb, 56))
        overlay = overlay.filter(ImageFilter.GaussianBlur(radius=int(min(width, height) * 0.14)))
        return Image.alpha_composite(base.convert("RGBA"), overlay)

    # Default cinematic / emerald / royal / explainer orbs + subtle dot matrix
    r1 = int(min(width, height) * 0.44)
    od.ellipse([width * 0.72 - r1, height * 0.18 - r1, width * 0.72 + r1, height * 0.18 + r1], fill=(*accent_rgb, 66))
    r2 = int(min(width, height) * 0.38)
    od.ellipse([width * 0.2 - r2, height * 0.82 - r2, width * 0.2 + r2, height * 0.82 + r2], fill=(*accent2_rgb, 52))
    overlay = overlay.filter(ImageFilter.GaussianBlur(radius=int(min(width, height) * 0.12)))
    combined = Image.alpha_composite(base.convert("RGBA"), overlay)
    gd = ImageDraw.Draw(combined)
    step = max(46, min(width, height) // 16)
    for x in range(step // 2, width, step):
        for y in range(step // 2, height, step):
            gd.point((x, y), fill=(255, 255, 255, 22))
    return combined


def _fit_cover(img: Image.Image, target_w: int, target_h: int, zoom: float = 1.0) -> Image.Image:
    img = img.convert("RGBA")
    sw, sh = img.size
    scale = max(target_w / sw, target_h / sh) * zoom
    nw, nh = max(1, int(sw * scale)), max(1, int(sh * scale))
    resized = img.resize((nw, nh), Image.Resampling.LANCZOS)
    left = max(0, (nw - target_w) // 2)
    top = max(0, (nh - target_h) // 2)
    return resized.crop((left, top, left + target_w, top + target_h))


def _rounded_mask(w: int, h: int, radius: int) -> Image.Image:
    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, w - 1, h - 1], radius=radius, fill=255)
    return mask


def _draw_pill(
    draw: ImageDraw.ImageDraw,
    x: int,
    y: int,
    text: str,
    font: ImageFont.ImageFont,
    bg_rgba: tuple[int, int, int, int],
    fg_rgba: tuple[int, int, int, int],
    border_rgba: tuple[int, int, int, int] | None = None,
    pad_x: int = 18,
    pad_y: int = 8,
    center_x: bool = False,
) -> tuple[int, int]:
    bbox = draw.textbbox((0, 0), text, font=font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    w, h = tw + pad_x * 2, th + pad_y * 2
    rx = x - w // 2 if center_x else x
    draw.rounded_rectangle([rx, y, rx + w, y + h], radius=h // 2, fill=bg_rgba, outline=border_rgba, width=1 if border_rgba else 0)
    draw.text((rx + pad_x, y + pad_y - bbox[1]), text, font=font, fill=fg_rgba)
    return w, h


def _draw_wrapped_text(
    draw: ImageDraw.ImageDraw,
    x: int,
    y: int,
    text: str,
    font: ImageFont.ImageFont,
    fill: tuple[int, int, int, int],
    max_w: int,
    line_mult: float = 1.18,
    max_lines: int = 3,
    center: bool = False,
) -> int:
    fsize = getattr(font, "size", 24)
    wrap_chars = max(10, int(max_w / max(10, fsize * 0.54)))
    cur_y = y
    for line in textwrap.wrap(text, width=wrap_chars)[:max_lines]:
        bbox = draw.textbbox((0, 0), line, font=font)
        lw = bbox[2] - bbox[0]
        lx = x - lw // 2 if center else x
        draw.text((lx, cur_y), line, font=font, fill=fill)
        cur_y += int(fsize * line_mult)
    return cur_y


def generate_photo_png(
    brief: dict[str, Any],
    out_path: Path,
    aspect: str = "16:9",
    style: str = "auto",
    ref_image: Path | None = None,
    model_label: str = "AI Model",
) -> None:
    w, h = _aspect_size(aspect, for_video=False)
    colors, theme_key = _parse_palette(brief, style)
    c0, c1, accent1, accent2, text_c = colors
    canvas = _make_theme_bg(w, h, c0, c1, accent1, accent2, theme_key)
    draw = ImageDraw.Draw(canvas)

    margin = int(min(w, h) * 0.055)
    draw.rounded_rectangle([margin, margin, w - margin, h - margin], radius=32, fill=(12, 15, 24, 170), outline=(*accent1, 64), width=2)

    inner_x = margin + int(w * 0.055)
    inner_y = margin + int(h * 0.07)
    is_portrait = h > w

    if ref_image and ref_image.exists():
        try:
            src = Image.open(ref_image)
            if is_portrait:
                pw, ph = w - inner_x * 2, int(h * 0.34)
                px, py = inner_x, inner_y
                inner_y = py + ph + int(h * 0.05)
            else:
                pw, ph = int(w * 0.36), h - margin * 2 - int(h * 0.14)
                px, py = w - margin - pw - int(w * 0.045), margin + int(h * 0.07)
            cropped = _fit_cover(src, pw, ph, zoom=1.02)
            canvas.paste(cropped, (px, py), _rounded_mask(pw, ph, 24))
            draw.rounded_rectangle([px, py, px + pw, py + ph], radius=24, outline=(*accent1, 160), width=2)
        except Exception:
            pass
    else:
        cx = w // 2 if is_portrait else int(w * 0.74)
        cy = int(h * 0.33) if is_portrait else h // 2
        for idx, mult in enumerate((0.23, 0.16, 0.10)):
            rad = int(min(w, h) * mult)
            col = (*accent1, 130 - idx * 25) if idx % 2 == 0 else (*accent2, 130 - idx * 25)
            draw.ellipse([cx - rad, cy - rad, cx + rad, cy + rad], outline=col, width=3)
        cr = int(min(w, h) * 0.045)
        draw.ellipse([cx - cr, cy - cr, cx + cr, cy + cr], fill=(*accent1, 230))
        if is_portrait:
            inner_y = int(h * 0.54)

    text_w = (w - inner_x * 2) if is_portrait else int(w * 0.48)
    badge = str(brief.get("badge") or theme_key).upper()[:22]
    headline = str(brief.get("headline") or "Visual Concept").strip()
    subtitle = str(brief.get("subtitle") or "").strip()
    highlights = brief.get("highlights") if isinstance(brief.get("highlights"), list) else []

    f_badge = _load_font(max(18, int(min(w, h) * 0.022)), bold=True)
    f_head = _load_font(max(40, int(min(w, h) * 0.072)), bold=True)
    f_sub = _load_font(max(22, int(min(w, h) * 0.030)), bold=False)
    f_tag = _load_font(max(16, int(min(w, h) * 0.020)), bold=True)

    _draw_pill(draw, inner_x, inner_y, badge, f_badge, (*accent1, 48), (*text_c, 255), (*accent1, 160))
    cur_y = _draw_wrapped_text(draw, inner_x, inner_y + int(min(w, h) * 0.075), headline, f_head, (*text_c, 255), text_w, 1.15, 3)
    cur_y = _draw_wrapped_text(draw, inner_x, cur_y + 18, subtitle, f_sub, (220, 228, 246, 225), text_w, 1.32, 3)

    cur_y += 26
    px = inner_x
    for item in highlights[:3]:
        label = str(item).strip()[:24]
        if not label:
            continue
        pw, ph = _draw_pill(draw, px, cur_y, label, f_tag, (255, 255, 255, 24), (240, 244, 255, 240), (255, 255, 255, 48), 16, 7)
        px += pw + 12
        if px > inner_x + text_w - 80:
            px = inner_x
            cur_y += ph + 10

    f_foot = _load_font(16, bold=False)
    draw.text((inner_x, h - margin - 40), f"FCC Studio · {theme_key.title()} · {model_label}", font=f_foot, fill=(175, 185, 212, 175))
    canvas.convert("RGB").save(out_path, format="PNG", optimize=True)


def _render_scene_frame(
    bg_base: Image.Image,
    w: int,
    h: int,
    scene: dict[str, Any],
    s_idx: int,
    total_scenes: int,
    progress: float,
    global_t: float,
    global_prog: float,
    colors: list[tuple[int, int, int]],
    theme_key: str,
    ref_img: Image.Image | None,
    stars: list[tuple[float, float, float, float]],
    fonts: dict[str, Any],
    model_label: str,
) -> Image.Image:
    c0, c1, accent1, accent2, text_c = colors
    frame = bg_base.copy()
    draw = ImageDraw.Draw(frame)
    is_portrait = h > w

    # Drifting ambient particles
    for sx, sy, sr, spd in stars:
        yy = (sy - global_t * 16 * spd) % h
        alpha = int(75 + 80 * math.sin(global_t * 2.2 + sx))
        dot_c = accent1 if theme_key == "warm" else (255, 255, 255)
        draw.ellipse([sx - sr, yy - sr, sx + sr, yy + sr], fill=(*dot_c, alpha))

    badge = str(scene.get("badge") or f"0{s_idx + 1} · SCENE").upper()[:24]
    headline = str(scene.get("headline") or "Scene").strip()
    body_txt = str(scene.get("body") or "").strip()
    stat = str(scene.get("stat") or "").strip()[:12]
    left_label = str(scene.get("left") or "Before").strip()[:28]
    right_label = str(scene.get("right") or "After").strip()[:28]
    points = scene.get("points") if isinstance(scene.get("points"), list) else []

    # Cycle distinct layouts so every scene feels completely fresh!
    default_cycle = ["hero_center", "compare", "chart_focus", "timeline", "split_top"]
    layout = str(scene.get("layout") or default_cycle[s_idx % len(default_cycle)]).lower()
    if ref_img is not None and s_idx == 0:
        layout = "spotlight_photo"

    enter = _ease_out_cubic(min(1.0, progress / 0.30))
    slide_y = int((1.0 - enter) * 32)
    f_badge, f_head, f_body, f_stat, f_foot, f_sm = (
        fonts["badge"], fonts["head"], fonts["body"], fonts["stat"], fonts["foot"], fonts["sm"]
    )
    pad_x = int(w * 0.08)
    content_w = w - pad_x * 2

    if layout == "spotlight_photo" and ref_img is not None:
        zoom = 1.0 + 0.09 * progress
        photo_full = _fit_cover(ref_img, w, h, zoom=zoom)
        # Bottom dark vignette for crisp readability
        vig = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        vd = ImageDraw.Draw(vig)
        for y in range(int(h * 0.42), h):
            a = int(((y - h * 0.42) / (h * 0.58)) * 225)
            vd.line([(0, y), (w, y)], fill=(c0[0], c0[1], c0[2], a))
        frame = Image.alpha_composite(photo_full, vig)
        draw = ImageDraw.Draw(frame)
        base_y = int(h * 0.62) + slide_y
        _draw_pill(draw, pad_x, base_y, badge, f_badge, (*accent1, 180), (255, 255, 255, 255))
        cy = _draw_wrapped_text(draw, pad_x, base_y + int(f_badge.size * 2.4), headline, f_head, (*text_c, 255), content_w, 1.15, 2)
        _draw_wrapped_text(draw, pad_x, cy + 12, body_txt, f_body, (235, 240, 255, 235), content_w, 1.32, 3)

    elif layout == "hero_center":
        cx, cy = w // 2, int(h * (0.42 if is_portrait else 0.44))
        # Animated pulsing halo rings behind centered typography
        for i in range(3):
            rr = int(min(w, h) * (0.19 + i * 0.09) * (0.92 + 0.12 * math.sin(global_t * 2.0 - i)))
            draw.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], outline=(*accent1, max(28, 120 - i * 32)), width=2)
        # Orbiting dot
        ang = global_t * 1.4
        rr0 = int(min(w, h) * 0.28)
        ox, oy = cx + int(math.cos(ang) * rr0), cy + int(math.sin(ang) * rr0)
        draw.ellipse([ox - 8, oy - 8, ox + 8, oy + 8], fill=(*accent2, 245))

        ty = int(h * 0.28) + slide_y
        _draw_pill(draw, cx, ty, badge, f_badge, (*accent1, 56), (*text_c, 255), (*accent1, 175), center_x=True)
        cy_t = _draw_wrapped_text(draw, cx, ty + int(f_badge.size * 2.7), headline, f_head, (*text_c, 255), content_w, 1.16, 3, center=True)
        if stat:
            bbox = draw.textbbox((0, 0), stat, font=f_stat)
            draw.text((cx - (bbox[2] - bbox[0]) // 2, cy_t + 14), stat, font=f_stat, fill=(*accent1, 255))
            cy_t += int(f_stat.size * 1.25)
        _draw_wrapped_text(draw, cx, cy_t + 18, body_txt, f_body, (222, 230, 248, 228), int(content_w * 0.9), 1.35, 3, center=True)

    elif layout == "compare":
        ty = int(h * (0.16 if is_portrait else 0.14)) + slide_y
        _draw_pill(draw, w // 2, ty, badge, f_badge, (*accent1, 52), (*text_c, 255), (*accent1, 170), center_x=True)
        cy_t = _draw_wrapped_text(draw, w // 2, ty + int(f_badge.size * 2.5), headline, f_head, (*text_c, 255), content_w, 1.14, 2, center=True)

        # Two crisp cards: BEFORE -> AFTER
        card_gap = 28
        cw = (content_w - card_gap) // 2
        ch = int(h * (0.28 if is_portrait else 0.38))
        cy_box = cy_t + int(h * 0.05)
        # Left (Before)
        draw.rounded_rectangle([pad_x, cy_box, pad_x + cw, cy_box + ch], radius=22, fill=(255, 255, 255, 16), outline=(255, 255, 255, 48), width=2)
        draw.text((pad_x + 22, cy_box + 22), "BEFORE", font=f_sm, fill=(248, 113, 113, 240))
        _draw_wrapped_text(draw, pad_x + 22, cy_box + 60, left_label, f_body, (235, 238, 245, 220), cw - 44, 1.28, 3)

        # Right (After — glowing accent)
        rx = pad_x + cw + card_gap
        draw.rounded_rectangle([rx, cy_box, rx + cw, cy_box + ch], radius=22, fill=(*accent1, 34), outline=(*accent1, 195), width=3)
        draw.text((rx + 22, cy_box + 22), "AFTER", font=f_sm, fill=(*accent1, 255))
        _draw_wrapped_text(draw, rx + 22, cy_box + 60, right_label, f_body, (*text_c, 255), cw - 44, 1.28, 3)

        # Animated arrow badge in center
        ax, ay = w // 2, cy_box + ch // 2
        draw.ellipse([ax - 24, ay - 24, ax + 24, ay + 24], fill=(*accent1, 245))
        draw.text((ax - 9, ay - 15), "→", font=f_body, fill=(255, 255, 255, 255))

        _draw_wrapped_text(draw, w // 2, cy_box + ch + 34, body_txt, f_body, (220, 228, 248, 228), content_w, 1.34, 3, center=True)

    elif layout == "chart_focus":
        ty = int(h * (0.14 if is_portrait else 0.12)) + slide_y
        _draw_pill(draw, pad_x, ty, badge, f_badge, (*accent1, 52), (*text_c, 255), (*accent1, 175))
        big_val = stat or "10X"
        # Animate counting number if numeric
        import re as _re
        m_num = _re.match(r"^(\d+)(.*)$", big_val)
        if m_num:
            target_n, suf = int(m_num.group(1)), m_num.group(2)
            cur_n = int(target_n * _ease_out_cubic(min(1.0, progress * 1.25)))
            big_val = f"{cur_n}{suf}"
        cy_t = ty + int(f_badge.size * 2.4)
        draw.text((pad_x, cy_t), big_val, font=f_stat, fill=(*accent1, 255))
        cy_t = _draw_wrapped_text(draw, pad_x, cy_t + int(f_stat.size * 1.15), headline, f_head, (*text_c, 255), content_w, 1.14, 2)

        # Smooth animated line graph inside sleek card
        gx0, gx1 = pad_x, w - pad_x
        gy0 = cy_t + 28
        gy1 = gy0 + int(h * (0.28 if is_portrait else 0.34))
        draw.rounded_rectangle([gx0, gy0, gx1, gy1], radius=22, fill=(255, 255, 255, 14), outline=(255, 255, 255, 36), width=1)
        curve_vals = [0.12, 0.18, 0.24, 0.21, 0.38, 0.48, 0.56, 0.72, 0.88, 0.96]
        draw_prog = _ease_out_cubic(min(1.0, progress * 1.35))
        n_pts = max(2, int(len(curve_vals) * draw_prog))
        pts: list[tuple[float, float]] = []
        for i in range(n_pts):
            nx = i / (len(curve_vals) - 1)
            px_i = gx0 + 30 + nx * (gx1 - gx0 - 60)
            py_i = gy1 - 30 - curve_vals[i] * (gy1 - gy0 - 64)
            pts.append((px_i, py_i))
        if len(pts) > 1:
            draw.line(pts, fill=(*accent1, 255), width=6)
        tx_dot, ty_dot = pts[-1]
        draw.ellipse([tx_dot - 10, ty_dot - 10, tx_dot + 10, ty_dot + 10], fill=(255, 255, 255, 255), outline=(*accent1, 255), width=3)

        _draw_wrapped_text(draw, pad_x, gy1 + 28, body_txt, f_body, (220, 228, 248, 225), content_w, 1.34, 3)

    elif layout == "timeline":
        ty = int(h * (0.14 if is_portrait else 0.12)) + slide_y
        _draw_pill(draw, pad_x, ty, badge, f_badge, (*accent1, 52), (*text_c, 255), (*accent1, 175))
        cy_t = _draw_wrapped_text(draw, pad_x, ty + int(f_badge.size * 2.5), headline, f_head, (*text_c, 255), content_w, 1.14, 2)
        items = points[:3] if points else [body_txt or "Step one starts here", "Build momentum daily", "Ship & scale results"]
        sy = cy_t + 36
        step_h = int(h * (0.12 if is_portrait else 0.15))
        line_x = pad_x + 22
        draw.line([(line_x, sy + 18), (line_x, sy + step_h * (len(items) - 1) + 18)], fill=(255, 255, 255, 42), width=3)
        for i, txt in enumerate(items):
            active = progress >= (i / max(1, len(items))) * 0.8
            col = accent1 if active else (100, 110, 130)
            yy = sy + i * step_h
            draw.ellipse([line_x - 16, yy + 2, line_x + 16, yy + 34], fill=(*col, 245))
            draw.text((line_x - 6, yy + 6), str(i + 1), font=f_sm, fill=(255, 255, 255, 255))
            _draw_wrapped_text(draw, line_x + 36, yy + 2, str(txt), f_body, (*text_c, 250) if active else (170, 180, 200, 180), content_w - 60, 1.25, 2)

    else:
        # split_top: kinetic visual window on top + crisp editorial card below
        win_y = int(h * 0.10)
        win_h = int(h * (0.40 if is_portrait else 0.44))
        draw.rounded_rectangle([pad_x, win_y, w - pad_x, win_y + win_h], radius=26, fill=(10, 13, 22, 195), outline=(*accent1, 110), width=2)
        # Animated equalizer / momentum bars inside top window
        n_bars = 7
        gap = 16
        bw = min(56, (content_w - 80 - gap * (n_bars - 1)) // n_bars)
        bx0 = w // 2 - (n_bars * bw + (n_bars - 1) * gap) // 2
        by_base = win_y + win_h - 36
        for i in range(n_bars):
            bh = int((win_h - 90) * (0.35 + 0.55 * abs(math.sin(global_t * 2.8 + i * 0.75))) * enter)
            col = _lerp_color(accent1, accent2, i / max(1, n_bars - 1))
            draw.rounded_rectangle([bx0 + i * (bw + gap), by_base - bh, bx0 + i * (bw + gap) + bw, by_base], radius=10, fill=(*col, 240))

        ty = win_y + win_h + 44 + slide_y
        _draw_pill(draw, pad_x, ty, badge, f_badge, (*accent1, 52), (*text_c, 255), (*accent1, 175))
        cy_t = _draw_wrapped_text(draw, pad_x, ty + int(f_badge.size * 2.5), headline, f_head, (*text_c, 255), content_w, 1.15, 2)
        _draw_wrapped_text(draw, pad_x, cy_t + 14, body_txt, f_body, (220, 228, 248, 228), content_w, 1.32, 3)

    # Bottom progress bar & scene indicator
    bar_y = h - 54
    draw.rounded_rectangle([pad_x, bar_y, w - pad_x, bar_y + 5], radius=3, fill=(255, 255, 255, 36))
    fill_x = pad_x + int((w - pad_x * 2) * global_prog)
    draw.rounded_rectangle([pad_x, bar_y, max(pad_x + 6, fill_x), bar_y + 5], radius=3, fill=(*accent1, 255))
    draw.text((pad_x, h - 38), f"{s_idx + 1}/{total_scenes} · {theme_key.title()} · {model_label}", font=f_foot, fill=(175, 185, 212, 175))
    return frame


def generate_video_mp4(
    storyboard: dict[str, Any],
    out_path: Path,
    aspect: str = "9:16",
    style: str = "auto",
    ref_images: list[Path] | None = None,
    model_label: str = "AI Model",
    fps: int = 24,
) -> dict[str, Any]:
    w, h = _aspect_size(aspect, for_video=True)
    colors, theme_key = _parse_palette(storyboard, style)
    c0, c1, accent1, accent2, _ = colors
    bg_base = _make_theme_bg(w, h, c0, c1, accent1, accent2, theme_key)

    loaded_refs: list[Image.Image] = []
    for rp in (ref_images or []):
        try:
            loaded_refs.append(Image.open(rp).convert("RGBA"))
        except Exception:
            continue

    rng = random.Random(hash(str(storyboard.get("title", "fcc"))) & 0xFFFF)
    stars = [(rng.uniform(0, w), rng.uniform(0, h), rng.uniform(1.0, 2.8), rng.uniform(0.35, 1.1)) for _ in range(46)]

    scenes = storyboard.get("scenes") or []
    if not scenes:
        scenes = [{"badge": "01 · STORY", "headline": storyboard.get("title", "FCC Studio"), "body": "AI-directed storytelling.", "layout": "hero_center", "duration": 3.2}]

    fonts = {
        "badge": _load_font(max(16, int(min(w, h) * 0.023)), bold=True),
        "head": _load_font(max(34, int(min(w, h) * 0.068)), bold=True),
        "body": _load_font(max(20, int(min(w, h) * 0.032)), bold=False),
        "stat": _load_font(max(50, int(min(w, h) * 0.095)), bold=True),
        "sm": _load_font(max(16, int(min(w, h) * 0.022)), bold=True),
        "foot": _load_font(15, bold=False),
    }

    total_frames = sum(max(24, int(float(s.get("duration", 3.0)) * fps)) for s in scenes)
    total_dur = total_frames / fps

    cmd = [
        "ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-vcodec", "rawvideo",
        "-s", f"{w}x{h}", "-pix_fmt", "rgb24", "-r", str(fps), "-i", "-",
        "-an", "-vcodec", "libx264", "-preset", "ultrafast", "-crf", "23",
        "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(out_path),
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    assert proc.stdin is not None

    frame_idx = 0
    for s_idx, scene in enumerate(scenes):
        n_frames = max(24, int(float(scene.get("duration", 3.0)) * fps))
        ref_img = loaded_refs[s_idx % len(loaded_refs)] if loaded_refs else None
        for f_i in range(n_frames):
            progress = f_i / max(1, n_frames - 1)
            global_t = frame_idx / fps
            global_prog = frame_idx / max(1, total_frames - 1)
            frame = _render_scene_frame(
                bg_base=bg_base, w=w, h=h, scene=scene, s_idx=s_idx, total_scenes=len(scenes),
                progress=progress, global_t=global_t, global_prog=global_prog,
                colors=colors, theme_key=theme_key, ref_img=ref_img, stars=stars,
                fonts=fonts, model_label=model_label,
            )
            fade = 1.0
            if f_i < 6:
                fade = f_i / 6.0
            elif f_i > n_frames - 6:
                fade = max(0.0, (n_frames - 1 - f_i) / 5.0)
            rgb = frame.convert("RGB")
            if fade < 0.99:
                rgb = Image.blend(Image.new("RGB", (w, h), c0), rgb, fade)
            proc.stdin.write(rgb.tobytes())
            frame_idx += 1

    proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError("FFmpeg failed")

    return {"width": w, "height": h, "fps": fps, "duration": round(total_dur, 2), "scenes": len(scenes), "theme": theme_key}
