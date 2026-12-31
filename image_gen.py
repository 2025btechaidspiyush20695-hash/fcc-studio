"""FCC Studio — Real AI Image Generation Pipeline.

Tries configured cloud image providers first (Fal.ai FLUX), then automatically
falls back to free zero-key Pollinations.ai FLUX so prompts like "dog image"
produce REAL, relevant AI images instead of text-card poster templates.
"""

from __future__ import annotations

import io
import random
import time
from pathlib import Path
from typing import Any
from urllib.parse import quote

import requests
from PIL import Image

from providers import chat_completion

ASPECT_DIMS: dict[str, tuple[int, int]] = {
    "16:9": (1280, 720),
    "9:16": (720, 1280),
    "1:1": (1024, 1024),
    "4:3": (1024, 768),
    "3:4": (768, 1024),
}

STYLE_HINTS: dict[str, str] = {
    "auto": "",
    "cinematic": "cinematic lighting, film grain, shallow depth of field, ultra detailed, 35mm photography",
    "neon": "futuristic neon lighting, dark moody atmosphere, cybernetic details, ultra detailed",
    "minimal": "minimalist editorial composition, soft studio light, clean background, high resolution",
    "explainer": "clean modern isometric illustration, crisp vector-like clarity, balanced lighting",
}


def enhance_image_prompt(
    cfg: dict[str, Any],
    prompt: str,
    style: str = "auto",
    model: str = "",
) -> str:
    """Turn short user prompts (e.g. 'dog image') into vivid, subject-faithful image prompts."""
    raw = (prompt or "").strip()
    hint = STYLE_HINTS.get((style or "auto").lower(), "")

    # Fast deterministic enhancement for very simple 1-3 word prompts (instant & zero LLM delay)
    if len(raw.split()) <= 4:
        base = f"{raw}, realistic high-resolution photograph, sharp focus, natural lighting, vivid authentic details"
        return f"{base}, {hint}" if hint else base

    # For longer creative prompts, optionally ask the LLM to refine concisely
    if model:
        try:
            sys_p = (
                "Rewrite the user's request into a single vivid, subject-faithful AI image generation prompt (max 35 words). "
                "Keep the exact subject requested. No quotes, no intro text, no poster/title text unless asked."
            )
            r = chat_completion(
                cfg=cfg,
                requested_model=model,
                messages=[{"role": "user", "content": raw}],
                system=sys_p,
                max_tokens=120,
                reasoning_effort="low",
                timeout=12,
            )
            if r.get("ok") and (r.get("text") or "").strip():
                refined = r["text"].strip().strip('"').replace("\n", " ")[:320]
                return f"{refined}, {hint}" if hint else refined
        except Exception:
            pass
    return f"{raw}, {hint}" if hint else raw


def _try_fal_image(cfg: dict[str, Any], prompt: str, aspect: str) -> tuple[bytes | None, str]:
    fal = (cfg.get("providers") or {}).get("fal") or {}
    keys = [k for k in (fal.get("api_keys") or []) if k]
    if not (fal.get("enabled") and keys):
        return None, "Fal.ai not configured"

    size_map = {
        "16:9": "landscape_16_9",
        "9:16": "portrait_16_9",
        "1:1": "square_hd",
        "4:3": "landscape_4_3",
        "3:4": "portrait_4_3",
    }
    try:
        r = requests.post(
            "https://fal.run/fal-ai/flux/schnell",
            headers={"Authorization": f"Key {keys[0]}", "Content-Type": "application/json"},
            json={
                "prompt": prompt,
                "image_size": size_map.get(aspect, "landscape_16_9"),
                "num_images": 1,
                "enable_safety_checker": False,
            },
            timeout=30,
        )
        if r.status_code != 200:
            return None, f"Fal.ai HTTP {r.status_code}"
        data = r.json()
        url = ((data.get("images") or [{}])[0]).get("url")
        if not url:
            return None, "Fal.ai returned no image URL"
        img_r = requests.get(url, timeout=30)
        if img_r.status_code == 200 and len(img_r.content) > 5000:
            return img_r.content, ""
        return None, f"Fal.ai image fetch HTTP {img_r.status_code}"
    except Exception as exc:
        return None, f"Fal.ai error: {str(exc)[:100]}"


def _try_pollinations_image(prompt: str, width: int, height: int) -> tuple[bytes | None, str]:
    seed = random.randint(1, 9999999)
    encoded = quote(prompt, safe="")
    urls = [
        f"https://image.pollinations.ai/prompt/{encoded}?width={width}&height={height}&nologo=true&seed={seed}&model=flux",
        f"https://image.pollinations.ai/prompt/{encoded}?width={width}&height={height}&nologo=true&seed={seed}",
    ]
    last_err = "Pollinations unavailable"
    for url in urls:
        try:
            r = requests.get(url, timeout=45, headers={"User-Agent": "FCCStudio/2.0"})
            ctype = (r.headers.get("Content-Type") or "").lower()
            if r.status_code == 200 and ctype.startswith("image/") and len(r.content) > 4000:
                return r.content, ""
            last_err = f"Pollinations HTTP {r.status_code} ({ctype or 'unknown'})"
        except Exception as exc:
            last_err = f"Pollinations error: {str(exc)[:100]}"
    return None, last_err


def generate_real_image(
    cfg: dict[str, Any],
    prompt: str,
    out_path: Path,
    aspect: str = "16:9",
    style: str = "auto",
    model: str = "",
) -> dict[str, Any]:
    """Generate a real AI image matching the prompt and save it as PNG at out_path."""
    t0 = time.perf_counter()
    width, height = ASPECT_DIMS.get(aspect, (1280, 720))
    enhanced = enhance_image_prompt(cfg, prompt, style=style, model=model)
    errors: list[str] = []

    # 1. Try Fal.ai if user has an active funded key
    img_bytes, err_fal = _try_fal_image(cfg, enhanced, aspect)
    provider = "fal-ai/flux-schnell"
    if not img_bytes:
        errors.append(err_fal)
        # 2. Free zero-key real AI image generation (Pollinations.ai FLUX)
        img_bytes, err_poll = _try_pollinations_image(enhanced, width, height)
        provider = "pollinations/flux"
        if not img_bytes:
            errors.append(err_poll)

    if not img_bytes:
        return {
            "ok": False,
            "error": "Could not generate real AI image: " + " | ".join(errors),
            "promptUsed": enhanced,
        }

    # Normalize & save cleanly as PNG
    out_path.parent.mkdir(parents=True, exist_ok=True)
    im = Image.open(io.BytesIO(img_bytes)).convert("RGB")
    im.save(out_path, format="PNG", optimize=True)
    latency_ms = round((time.perf_counter() - t0) * 1000, 1)

    return {
        "ok": True,
        "provider": provider,
        "width": im.width,
        "height": im.height,
        "promptUsed": enhanced,
        "latencyMs": latency_ms,
    }
