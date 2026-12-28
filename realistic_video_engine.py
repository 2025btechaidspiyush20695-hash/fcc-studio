"""FCC Studio — Independent Mode B: Realistic Human Video Pipeline.

Connects to real cloud Image-to-Video / Text-to-Video providers:
  - Fal.ai (queue.fal.run async polling + optional image_url I2V conditioning)
  - Replicate (api.replicate.com predictions API + async polling)

NEVER silently falls back to 2D Pillow animation — raises
RealisticProviderNotConfiguredError when no cloud API key is configured.
"""

from __future__ import annotations

import os
import subprocess
import tempfile
import time
from pathlib import Path
from typing import Any

import requests

from cinematic_engine import _resolution, run_quality_control
from social_exporter import generate_karaoke_ass, generate_word_timed_srt
from sound_design import generate_background_music, probe_duration, synthesize_dialogue, synthesize_sfx_layer

REALISTIC_PROVIDERS: dict[str, dict[str, Any]] = {
    "fal": {
        "name": "Fal.ai (Flux + Kling / Wan I2V)",
        "env_key": "FAL_KEY",
        "cost_per_sec_usd": 0.08,
        "docs": "https://fal.ai/dashboard/keys",
        "default_model": "fal-ai/kling-video/v1.6/standard/text-to-video",
        "i2v_model": "fal-ai/kling-video/v1.6/standard/image-to-video",
    },
    "replicate": {
        "name": "Replicate (Wan 2.1 / Minimax)",
        "env_key": "REPLICATE_API_TOKEN",
        "cost_per_sec_usd": 0.07,
        "docs": "https://replicate.com/account/api-tokens",
        "default_model": "wavespeedai/wan-2.1-t2v-480p",
    },
}


class RealisticProviderNotConfiguredError(RuntimeError):
    """Raised when Mode B (Realistic Human Video) is requested without a cloud video API key."""


def _get_provider_key(pid: str, cfg: dict[str, Any] | None) -> str:
    meta = REALISTIC_PROVIDERS.get(pid)
    if not meta:
        return ""
    env_val = os.environ.get(meta["env_key"], "").strip()
    if env_val:
        return env_val
    pdata = ((cfg or {}).get("providers") or {}).get(pid) or {}
    keys = [k.strip() for k in (pdata.get("api_keys") or []) if k and str(k).strip()]
    return keys[0] if keys else ""


def get_realistic_status(cfg: dict[str, Any] | None = None) -> dict[str, Any]:
    """Check whether any real cloud video generation provider is configured."""
    configured_id = ""
    for pid in REALISTIC_PROVIDERS:
        if _get_provider_key(pid, cfg):
            configured_id = pid
            break

    return {
        "configured": bool(configured_id),
        "activeProvider": configured_id or None,
        "localHardwareCapable": False,
        "reason": (
            f"Ready for cloud realistic human video generation via {REALISTIC_PROVIDERS[configured_id]['name']}."
            if configured_id
            else "No cloud video API key configured (FAL_KEY or REPLICATE_API_TOKEN). Local Intel Iris Xe (2GB shared) cannot run realistic video diffusion models locally."
        ),
        "providers": {
            pid: {
                "name": m["name"],
                "envKey": m["env_key"],
                "configured": bool(_get_provider_key(pid, cfg)),
                "estimatedCostPer60sUSD": round(m["cost_per_sec_usd"] * 60, 2),
                "docs": m["docs"],
                "defaultModel": m["default_model"],
            }
            for pid, m in REALISTIC_PROVIDERS.items()
        },
    }


def estimate_realistic_cost(duration_sec: int, provider_id: str = "fal") -> dict[str, Any]:
    meta = REALISTIC_PROVIDERS.get(provider_id, REALISTIC_PROVIDERS["fal"])
    cost = round(max(1, int(duration_sec)) * meta["cost_per_sec_usd"], 2)
    return {
        "provider": provider_id,
        "durationSec": int(duration_sec),
        "costPerSecUSD": meta["cost_per_sec_usd"],
        "estimatedTotalUSD": cost,
    }


def _generate_fal_clip(
    prompt: str,
    key: str,
    out_mp4: Path,
    duration_sec: int = 5,
    aspect: str = "9:16",
    image_url: str = "",
    poll_timeout: int = 240,
) -> dict[str, Any]:
    model_id = REALISTIC_PROVIDERS["fal"]["i2v_model"] if image_url else REALISTIC_PROVIDERS["fal"]["default_model"]
    submit_url = f"https://queue.fal.run/{model_id}"
    headers = {"Authorization": f"Key {key}", "Content-Type": "application/json"}
    payload: dict[str, Any] = {
        "prompt": prompt,
        "duration": "10" if duration_sec >= 8 else "5",
        "aspect_ratio": aspect,
    }
    if image_url:
        payload["image_url"] = image_url

    r = requests.post(submit_url, headers=headers, json=payload, timeout=30)
    if r.status_code not in (200, 201, 202):
        raise RuntimeError(f"Fal.ai submit HTTP {r.status_code}: {r.text[:240]}")
    sub = r.json()

    # Handle immediate result OR async queue polling
    video_url = ((sub.get("video") or {}).get("url") if isinstance(sub, dict) else None)
    if not video_url:
        status_url = sub.get("status_url")
        response_url = sub.get("response_url")
        if not status_url or not response_url:
            raise RuntimeError("Fal.ai queue response missing status_url/response_url")
        deadline = time.time() + poll_timeout
        while time.time() < deadline:
            time.sleep(3.5)
            sr = requests.get(status_url, headers=headers, timeout=20)
            if sr.status_code != 200:
                continue
            st_data = sr.json()
            status = str(st_data.get("status") or "").upper()
            if status == "COMPLETED":
                rr = requests.get(response_url, headers=headers, timeout=30)
                if rr.status_code == 200:
                    video_url = (rr.json().get("video") or {}).get("url")
                break
            if status in ("FAILED", "CANCELLED"):
                raise RuntimeError(f"Fal.ai job {status}: {st_data.get('error') or st_data}")
        if not video_url:
            raise RuntimeError("Fal.ai job timed out waiting for video URL")

    vid = requests.get(video_url, timeout=120)
    if vid.status_code != 200 or len(vid.content) < 10_000:
        raise RuntimeError(f"Failed downloading Fal.ai video ({vid.status_code})")
    out_mp4.write_bytes(vid.content)
    return {"ok": True, "provider": "fal", "model": model_id, "path": str(out_mp4), "duration": probe_duration(out_mp4)}


def _generate_replicate_clip(
    prompt: str,
    token: str,
    out_mp4: Path,
    duration_sec: int = 5,
    aspect: str = "9:16",
    poll_timeout: int = 240,
) -> dict[str, Any]:
    headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
    model_slug = REALISTIC_PROVIDERS["replicate"]["default_model"]
    submit_url = f"https://api.replicate.com/v1/models/{model_slug}/predictions"
    payload = {"input": {"prompt": prompt, "aspect_ratio": aspect}}
    r = requests.post(submit_url, headers=headers, json=payload, timeout=30)
    if r.status_code not in (200, 201):
        raise RuntimeError(f"Replicate submit HTTP {r.status_code}: {r.text[:240]}")
    pred = r.json()
    get_url = (pred.get("urls") or {}).get("get")
    if not get_url:
        raise RuntimeError("Replicate response missing polling URL")

    deadline = time.time() + poll_timeout
    video_url = ""
    while time.time() < deadline:
        time.sleep(4.0)
        pr = requests.get(get_url, headers=headers, timeout=20)
        if pr.status_code != 200:
            continue
        pd = pr.json()
        status = str(pd.get("status") or "").lower()
        if status == "succeeded":
            out = pd.get("output")
            video_url = out[0] if isinstance(out, list) and out else (str(out) if out else "")
            break
        if status in ("failed", "canceled"):
            raise RuntimeError(f"Replicate job {status}: {pd.get('error')}")
    if not video_url:
        raise RuntimeError("Replicate job timed out waiting for video URL")

    vid = requests.get(video_url, timeout=120)
    if vid.status_code != 200 or len(vid.content) < 10_000:
        raise RuntimeError(f"Failed downloading Replicate video ({vid.status_code})")
    out_mp4.write_bytes(vid.content)
    return {"ok": True, "provider": "replicate", "model": model_slug, "path": str(out_mp4), "duration": probe_duration(out_mp4)}


def generate_realistic_shot(
    prompt: str,
    out_mp4: Path,
    duration_sec: int = 5,
    aspect: str = "9:16",
    cfg: dict[str, Any] | None = None,
    image_url: str = "",
    retries: int = 2,
) -> dict[str, Any]:
    """Generate a single realistic human video clip using a configured cloud provider with retries."""
    st = get_realistic_status(cfg)
    if not st["configured"]:
        raise RealisticProviderNotConfiguredError(st["reason"])

    pid = st["activeProvider"]
    key = _get_provider_key(pid, cfg)
    last_err = ""
    for attempt in range(max(1, retries)):
        try:
            if pid == "fal":
                return _generate_fal_clip(prompt, key, out_mp4, duration_sec=duration_sec, aspect=aspect, image_url=image_url)
            if pid == "replicate":
                return _generate_replicate_clip(prompt, key, out_mp4, duration_sec=duration_sec, aspect=aspect)
            raise RealisticProviderNotConfiguredError(f"Unsupported provider: {pid}")
        except RealisticProviderNotConfiguredError:
            raise
        except Exception as exc:
            last_err = str(exc)
            if attempt + 1 < retries:
                time.sleep(2.0)
    raise RuntimeError(f"Realistic shot failed after {retries} attempts: {last_err}")


def render_realistic_film(
    plan: dict[str, Any],
    out_path: Path,
    cfg: dict[str, Any] | None = None,
    aspect: str = "9:16",
    quality: str = "720p",
    fps: int = 24,
) -> dict[str, Any]:
    """End-to-end Mode B assembler: Cloud I2V/T2V clips + neural TTS + SFX + music + captions + QC."""
    st = get_realistic_status(cfg)
    if not st["configured"]:
        raise RealisticProviderNotConfiguredError(st["reason"])

    w, h = _resolution(aspect, quality=quality)
    scenes = plan.get("scenes") or []
    if not scenes:
        raise ValueError("Production plan contains no scenes")

    characters = plan.get("characters") or []
    char_map = {str(c.get("id")): c for c in characters}
    language = str(plan.get("language") or "hi")
    music_mood = str(plan.get("music_mood") or "dramatic")
    target_duration = float(plan.get("target_duration") or 60.0)

    with tempfile.TemporaryDirectory(prefix="fcc_real_", ignore_cleanup_errors=True) as tmpdir:
        tmp = Path(tmpdir)
        clip_paths: list[Path] = []
        audio_parts: list[Path] = []
        segments_meta: list[dict[str, Any]] = []

        for idx, sc in enumerate(scenes):
            dialogue = str(sc.get("dialogue") or sc.get("text") or "").strip()
            speaker_id = str(sc.get("speaker") or "narrator")
            emotion = str(sc.get("emotion") or "normal")
            loc = str(sc.get("location") or "cinematic city street").replace("_", " ")
            cam = str(sc.get("camera") or "tracking shot").replace("_", " ")
            tod = str(sc.get("time_of_day") or "golden hour sunset")
            spk_char = {"name": "Narrator", "role": "narrator", "age": "elder", "gender": "male"} if speaker_id == "narrator" else char_map.get(speaker_id, {"name": "Character"})

            # 1. Generate realistic human video clip via Fal.ai / Replicate
            shot_prompt = (
                f"Photorealistic cinematic film shot, {cam}, {loc} at {tod}. "
                f"Action: {sc.get('action', 'walking and talking naturally')}. "
                f"Consistent characters: {', '.join(c.get('name', '') for c in characters)}. "
                f"Emotion: {emotion}. Natural lighting, shallow depth of field, 35mm cinema lens."
            )
            raw_clip = tmp / f"clip_raw_{idx}.mp4"
            clip_dur_req = 10 if float(sc.get("duration") or 6.0) >= 8.0 else 5
            generate_realistic_shot(shot_prompt, raw_clip, duration_sec=clip_dur_req, aspect=aspect, cfg=cfg)

            # 2. Synthesize dialogue + SFX
            voice_mp3 = tmp / f"voice_{idx}.mp3"
            ok_v, v_dur, _ = synthesize_dialogue(dialogue, voice_mp3, spk_char, emotion=emotion, language=language, char_idx=idx)
            seg_dur = max(float(clip_dur_req), v_dur + 0.5)
            sfx_wav = synthesize_sfx_layer(tmp / f"sfx_{idx}.wav", seg_dur, ambience=str(sc.get("ambience") or loc), sfx_list=sc.get("sfx"))

            # 3. Normalize clip to exact resolution, FPS & duration
            norm_clip = tmp / f"clip_norm_{idx}.mp4"
            subprocess.run(
                [
                    "ffmpeg", "-y", "-loglevel", "error", "-i", str(raw_clip),
                    "-vf", f"scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},fps={fps}",
                    "-t", f"{seg_dur:.3f}", "-an", "-c:v", "libx264", "-preset", "veryfast", "-pix_fmt", "yuv420p",
                    str(norm_clip),
                ],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=90,
            )
            clip_paths.append(norm_clip)

            # 4. Per-scene voice + SFX audio track
            ap = tmp / f"aud_{idx}.wav"
            if ok_v and voice_mp3.exists():
                subprocess.run(
                    [
                        "ffmpeg", "-y", "-loglevel", "error", "-i", str(voice_mp3), "-i", str(sfx_wav),
                        "-filter_complex", "[0:a]adelay=250|250,apad,volume=1.05[v];[1:a]volume=0.5[s];[v][s]amix=inputs=2:duration=longest[a]",
                        "-map", "[a]", "-t", f"{seg_dur:.3f}", "-ar", "44100", "-ac", "1", str(ap),
                    ],
                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=20,
                )
            else:
                subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(sfx_wav), "-t", f"{seg_dur:.3f}", "-ar", "44100", "-ac", "1", str(ap)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=15)
            audio_parts.append(ap)
            segments_meta.append({"dialogue": dialogue, "duration": seg_dur, "voice_dur": v_dur, "voice_ok": ok_v, "location": loc})

        total_dur = sum(s["duration"] for s in segments_meta)

        # Export sidecar captions
        generate_word_timed_srt(segments_meta, out_path.with_suffix(".srt"))
        generate_karaoke_ass(segments_meta, out_path.with_suffix(".ass"), width=w, height=h)

        # Concat video clips
        v_list = tmp / "v_concat.txt"
        v_list.write_text("\n".join(f"file '{p.as_posix()}'" for p in clip_paths), encoding="utf-8")
        v_full = tmp / "v_full.mp4"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(v_list), "-c", "copy", str(v_full)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=60)

        # Concat + mix music
        a_list = tmp / "a_concat.txt"
        a_list.write_text("\n".join(f"file '{p.as_posix()}'" for p in audio_parts), encoding="utf-8")
        a_full = tmp / "a_full.wav"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(a_list), "-c", "copy", str(a_full)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=30)
        bgm = generate_background_music(tmp / "bgm.wav", total_dur + 0.5, mood=music_mood)

        subprocess.run(
            [
                "ffmpeg", "-y", "-loglevel", "error",
                "-i", str(v_full), "-i", str(a_full), "-i", str(bgm),
                "-filter_complex", "[1:a]volume=1.0[main];[2:a]volume=0.25[b];[main][b]amix=inputs=2:duration=first[aout]",
                "-map", "0:v", "-map", "[aout]",
                "-c:v", "copy", "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart",
                "-t", f"{total_dur:.3f}", str(out_path),
            ],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=90,
        )

    qc = run_quality_control(out_path, target_duration, len(segments_meta), [c.get("name", "?") for c in characters], list({s["location"] for s in segments_meta}))
    return {
        "width": w,
        "height": h,
        "fps": fps,
        "duration": qc["actualDuration"],
        "targetDuration": target_duration,
        "scenes": len(segments_meta),
        "characters": qc["characters"],
        "environments": qc["environments"],
        "musicMood": music_mood,
        "audio": qc["hasAudio"],
        "mode": "realistic",
        "provider": st["activeProvider"],
        "qc": qc,
    }
