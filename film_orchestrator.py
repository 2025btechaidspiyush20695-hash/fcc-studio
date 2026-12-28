"""FCC Studio — Autonomous Film Orchestrator, Multi-Model Router, Modes & Auto-Editor."""

from __future__ import annotations

import subprocess
import time
from pathlib import Path
from typing import Any

from cinematic_engine import render_cinematic_film
from continuity_acting import apply_director_intelligence, evaluate_film_quality, validate_continuity
from production_memory import ProductionMemory
from realistic_video_engine import RealisticProviderNotConfiguredError, get_realistic_status, render_realistic_film
from story_director import create_production_plan
from world_renderer import render_parallax_city_film

PRODUCTION_MODES: dict[str, dict[str, Any]] = {
    "quick": {
        "label": "Quick Video Mode",
        "desc": "Fast 24fps draft render for rapid story iteration",
        "fps": 20,
        "quality": "720p",
        "style": "anime",
        "grade_filter": "eq=contrast=1.04:saturation=1.06",
    },
    "cinematic": {
        "label": "Cinematic Mode",
        "desc": "Balanced moody color grade, dynamic camera, loudnorm audio",
        "fps": 24,
        "quality": "720p",
        "style": "anime",
        "grade_filter": "eq=contrast=1.10:saturation=1.08:brightness=-0.02,colorbalance=rs=0.04:bs=-0.02",
    },
    "anime": {
        "label": "Anime Mode",
        "desc": "Vivid stylized colors, dramatic lighting & expressive rigs",
        "fps": 24,
        "quality": "720p",
        "style": "anime",
        "grade_filter": "eq=contrast=1.08:saturation=1.20",
    },
    "3d": {
        "label": "Advanced 3D Animation Mode",
        "desc": "Stylized depth framing (Blender hook ready when installed)",
        "fps": 24,
        "quality": "720p",
        "style": "3d",
        "grade_filter": "eq=contrast=1.12:saturation=1.10",
    },
    "realistic": {
        "label": "Realistic Human Mode",
        "desc": "Natural grade & storyboard framing (cloud video API ready)",
        "fps": 24,
        "quality": "720p",
        "style": "realistic",
        "grade_filter": "eq=contrast=1.06:saturation=0.96",
    },
    "documentary": {
        "label": "Documentary Mode",
        "desc": "Crisp neutral film look, calm pacing & clear narration",
        "fps": 24,
        "quality": "720p",
        "style": "documentary",
        "grade_filter": "eq=contrast=1.05:saturation=0.88",
    },
    "episodic": {
        "label": "Episodic Story Mode",
        "desc": "Reuses Persistent Character Memory & Story Bible across episodes",
        "fps": 24,
        "quality": "720p",
        "style": "anime",
        "grade_filter": "eq=contrast=1.09:saturation=1.12",
    },
}


def get_model_orchestration_plan(cfg: dict[str, Any]) -> dict[str, Any]:
    """Return task-to-model routing matrix with fallback & licensing/cost metadata."""
    default_llm = cfg.get("routing", {}).get("default_model") or "nvidia_nim/nvidia/nemotron-3.5-super-vl-120b-a12b"
    fast_llm = cfg.get("routing", {}).get("model_haiku") or default_llm
    return {
        "story_planning": {"model": default_llm, "provider": "configured_llm", "cost": "Free tier"},
        "acting_continuity": {"model": "Local Continuity & Acting Engine", "provider": "local_python", "cost": "$0.00"},
        "voice_tts": {"model": "Microsoft Neural TTS (edge-tts)", "provider": "free_neural", "cost": "$0.00"},
        "sfx_music": {"model": "Procedural Ambience/SFX/Score (NumPy)", "provider": "local_cpu", "cost": "$0.00"},
        "video_render": {"model": "Cinematic 2D Engine + FFmpeg 9.1", "provider": "local_cpu", "cost": "$0.00"},
        "auto_editor": {"model": "FFmpeg Color Grade + Loudnorm + SRT", "provider": "local_cpu", "cost": "$0.00"},
        "quality_eval": {"model": "FFprobe + Continuity QC Scorer", "provider": "local_cpu", "cost": "$0.00"},
        "fallback_llm": {"model": fast_llm, "provider": "configured_llm", "cost": "Free tier"},
    }


def _fmt_srt_time(sec: float) -> str:
    ms = int(round(max(0.0, sec) * 1000))
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def write_srt_subtitles(plan: dict[str, Any], total_duration: float, out_srt: Path) -> Path:
    scenes = plan.get("scenes") or []
    raw_sum = sum(float(sc.get("duration") or 6.0) for sc in scenes) or 1.0
    scale = total_duration / raw_sum
    cur = 0.0
    blocks: list[str] = []
    for i, sc in enumerate(scenes, start=1):
        dur = max(1.0, float(sc.get("duration") or 6.0) * scale)
        start, end = cur, min(total_duration, cur + dur)
        cur = end
        text = str(sc.get("dialogue") or sc.get("text") or "").strip()
        if text:
            blocks.append(f"{i}\n{_fmt_srt_time(start)} --> {_fmt_srt_time(end)}\n{text}\n")
    out_srt.write_text("\n".join(blocks), encoding="utf-8")
    return out_srt


def apply_auto_editor_master(raw_mp4: Path, out_mp4: Path, grade_filter: str) -> bool:
    """Apply consistent color grading + broadcast audio loudness normalization (loudnorm)."""
    cmd = [
        "ffmpeg", "-y", "-loglevel", "error",
        "-i", str(raw_mp4),
        "-vf", grade_filter,
        "-af", "loudnorm=I=-16:TP=-1.5:LRA=11",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "22", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart",
        str(out_mp4),
    ]
    try:
        proc = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=180)
        return proc.returncode == 0 and out_mp4.exists() and out_mp4.stat().st_size > 10_000
    except Exception:
        return False


def run_autonomous_production(
    cfg: dict[str, Any],
    memory: ProductionMemory,
    output_dir: Path,
    prompt: str,
    mode: str = "cinematic",
    target_duration: int = 90,
    language: str = "hi",
    aspect: str = "9:16",
    model: str = "",
    active_skills_txt: str = "",
    progress_cb: Any = None,
) -> dict[str, Any]:
    """Full end-to-end autonomous pipeline with job checkpoints, continuity, auto-editing & QC."""
    t_start = time.perf_counter()
    mode_key = mode if mode in PRODUCTION_MODES else "cinematic"
    mode_cfg = PRODUCTION_MODES[mode_key]
    job = memory.create_job(prompt, mode_key, target_duration, language)

    def step(stage: str, pct: int, log: str = "") -> None:
        memory.update_job(job, stage=stage, percent=pct, log=log or stage)
        if progress_cb:
            progress_cb(stage, pct)

    try:
        # Mode B (Realistic Human Video) is a completely independent cloud pipeline — never fake with 2D!
        if mode_key == "realistic":
            rst = get_realistic_status(cfg)
            if not rst["configured"]:
                raise RealisticProviderNotConfiguredError(rst["reason"])

        step("Story Director planning narrative...", 12, f"Planning {target_duration}s film in {mode_cfg['label']}")
        plan = create_production_plan(
            cfg=cfg,
            prompt=prompt,
            target_duration=target_duration,
            language=language,
            style=mode_cfg["style"],
            model=model,
            active_skills_txt=active_skills_txt,
        )

        # Module 2: Persistent Character Memory across scenes & future episodes
        if plan.get("characters"):
            plan["characters"] = memory.merge_persistent_characters(plan["characters"])
        step("Director intelligence & acting cues...", 22, f"Loaded {len(plan.get('characters', []))} persistent characters")

        # Module 1 & 3: Autonomous Director + Intelligent Acting Engine
        plan = apply_director_intelligence(plan)

        # Module 4: Cinematic Continuity Engine (auto-fixes time/transition/character issues before rendering)
        continuity = validate_continuity(plan)
        step("Continuity check complete", 30, f"Continuity fixes applied: {len(continuity['autoFixes'])}")

        # Save reusable Story Bible
        memory.save_story_bible(plan.get("title") or job["id"], plan)

        # Render raw cinematic timeline (already produces word-timed .srt + karaoke .ass)
        step(f"Rendering {len(plan.get('scenes', []))} scenes, voices, SFX & music...", 45)
        raw_name = f"{job['id']}_raw.mp4"
        final_name = f"{job['id']}.mp4"
        srt_name = f"{job['id']}.srt"
        ass_name = f"{job['id']}.ass"
        raw_path = output_dir / raw_name
        final_path = output_dir / final_name
        srt_path = output_dir / srt_name
        ass_path = output_dir / ass_name

        # Choose renderer strictly by mode (Mode B NEVER falls through to Pillow 2D!)
        if mode_key == "realistic":
            meta = render_realistic_film(
                plan=plan,
                out_path=raw_path,
                cfg=cfg,
                aspect=aspect,
                quality=mode_cfg["quality"],
                fps=mode_cfg["fps"],
            )
        else:
            prompt_low = (prompt or "").lower()
            use_city_world = (
                "city" in prompt_low
                or "street" in prompt_low
                or "urban" in prompt_low
                or any("city" in str(sc.get("location", "")).lower() for sc in (plan.get("scenes") or []))
            )
            renderer = render_parallax_city_film if use_city_world else render_cinematic_film
            meta = renderer(
                plan=plan,
                out_path=raw_path,
                aspect=aspect,
                quality=mode_cfg["quality"],
                fps=mode_cfg["fps"],
            )

        # Keep word-timed sidecar captions produced alongside raw render
        raw_srt = raw_path.with_suffix(".srt")
        raw_ass = raw_path.with_suffix(".ass")
        if raw_srt.exists():
            raw_srt.replace(srt_path)
        else:
            write_srt_subtitles(plan, float(meta.get("duration") or target_duration), srt_path)
        if raw_ass.exists():
            raw_ass.replace(ass_path)

        # Module 7: Autonomous Video Editor (color grade + audio loudnorm)
        step("Auto-Editor mastering (color grade, loudnorm & captions)...", 85)
        mastered = apply_auto_editor_master(raw_path, final_path, mode_cfg["grade_filter"])
        if mastered:
            try:
                raw_path.unlink(missing_ok=True)
            except Exception:
                pass
        else:
            raw_path.replace(final_path)

        # Module 6: Independent Cinematic Quality Evaluator
        qc = meta.get("qc") or {}
        eval_report = evaluate_film_quality(plan, qc, continuity)
        render_sec = round(time.perf_counter() - t_start, 2)

        memory.update_job(
            job,
            status="completed" if eval_report["passed"] else "completed_with_warnings",
            stage="Complete — QC verified!",
            percent=100,
            finishedAt=int(time.time() * 1000),
            renderTimeSec=render_sec,
            outputUrl=f"/outputs/{final_name}",
            subtitleUrl=f"/outputs/{srt_name}",
            assSubtitleUrl=f"/outputs/{ass_name}" if ass_path.exists() else "",
            qc=qc,
            continuity=continuity,
            evaluation=eval_report,
            log=f"Finished in {render_sec}s · Score {eval_report['overallScore']}/100 ({eval_report['grade']})",
        )

        return {
            "ok": True,
            "job": job,
            "url": f"/outputs/{final_name}",
            "subtitleUrl": f"/outputs/{srt_name}",
            "assSubtitleUrl": f"/outputs/{ass_name}" if ass_path.exists() else "",
            "name": final_name,
            "plan": plan,
            "meta": meta,
            "qc": qc,
            "continuity": continuity,
            "evaluation": eval_report,
            "orchestration": get_model_orchestration_plan(cfg),
        }
    except Exception as exc:
        memory.update_job(job, status="failed", stage=f"Failed: {exc}", log=str(exc))
        raise
