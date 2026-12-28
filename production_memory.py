"""FCC Studio — Persistent Character Memory, Asset Library & Production Job Queue."""

from __future__ import annotations

import json
import re
import threading
import time
import uuid
from pathlib import Path
from typing import Any

_LOCK = threading.Lock()


def _slug(val: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", (val or "").lower()).strip("-")[:48] or f"id-{uuid.uuid4().hex[:6]}"


class ProductionMemory:
    """Persists characters, production settings, job checkpoints, and render/cost metrics."""

    def __init__(self, base_dir: Path) -> None:
        self.root = base_dir / "production"
        self.chars_dir = self.root / "characters"
        self.jobs_dir = self.root / "jobs"
        self.stories_dir = self.root / "stories"
        for d in (self.chars_dir, self.jobs_dir, self.stories_dir):
            d.mkdir(parents=True, exist_ok=True)

    # ---------- Character Identity Memory ----------
    def save_character(self, char: dict[str, Any]) -> dict[str, Any]:
        cid = _slug(str(char.get("name") or char.get("id") or "character"))
        profile = {
            "id": str(char.get("id") or cid),
            "slug": cid,
            "name": str(char.get("name") or "Character").strip(),
            "role": str(char.get("role") or "protagonist"),
            "age": str(char.get("age") or "young"),
            "gender": str(char.get("gender") or "male"),
            "personality": str(char.get("personality") or "curious, expressive"),
            "voice": str(char.get("voice") or ""),
            "appearance": {
                "hair": str(char.get("hair") or "#1b2030"),
                "outfit": str(char.get("outfit") or "#2563eb"),
                "pants": str(char.get("pants") or "#1e293b"),
                "skin": str(char.get("skin") or "#e8be9e"),
                "eyes": str(char.get("eyes") or "#38bdf8"),
            },
            "hair": str(char.get("hair") or "#1b2030"),
            "outfit": str(char.get("outfit") or "#2563eb"),
            "pants": str(char.get("pants") or "#1e293b"),
            "skin": str(char.get("skin") or "#e8be9e"),
            "eyes": str(char.get("eyes") or "#38bdf8"),
            "animation_profile": str(char.get("animation_profile") or "expressive_natural"),
            "emotional_behavior": str(char.get("emotional_behavior") or "reactive"),
            "reference_image": str(char.get("reference_image") or ""),
            "updatedAt": int(time.time() * 1000),
        }
        with _LOCK:
            (self.chars_dir / f"{cid}.json").write_text(json.dumps(profile, ensure_ascii=False, indent=2), encoding="utf-8")
        return profile

    def list_characters(self) -> list[dict[str, Any]]:
        with _LOCK:
            out: list[dict[str, Any]] = []
            for fp in sorted(self.chars_dir.glob("*.json")):
                try:
                    out.append(json.loads(fp.read_text(encoding="utf-8")))
                except Exception:
                    continue
            return out

    def get_character_by_name(self, name: str) -> dict[str, Any] | None:
        fp = self.chars_dir / f"{_slug(name)}.json"
        if not fp.exists():
            return None
        try:
            return json.loads(fp.read_text(encoding="utf-8"))
        except Exception:
            return None

    def merge_persistent_characters(self, characters: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Keep visual/voice identity consistent across scenes & future episodes."""
        merged: list[dict[str, Any]] = []
        for ch in characters:
            existing = self.get_character_by_name(str(ch.get("name") or ""))
            if existing:
                # Preserve saved identity while keeping scene-local id
                prof = dict(existing)
                prof["id"] = ch.get("id") or existing.get("id")
                merged.append(prof)
            else:
                merged.append(self.save_character(ch))
        return merged

    # ---------- Story / Episode Memory ----------
    def save_story_bible(self, story_id: str, plan: dict[str, Any]) -> Path:
        sid = _slug(story_id or plan.get("title") or "story")
        fp = self.stories_dir / f"{sid}.json"
        payload = {
            "storyId": sid,
            "title": plan.get("title"),
            "summary": plan.get("summary"),
            "characters": plan.get("characters", []),
            "music_mood": plan.get("music_mood"),
            "lastSceneCount": len(plan.get("scenes") or []),
            "updatedAt": int(time.time() * 1000),
        }
        with _LOCK:
            fp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        return fp

    def list_stories(self) -> list[dict[str, Any]]:
        with _LOCK:
            out: list[dict[str, Any]] = []
            for fp in sorted(self.stories_dir.glob("*.json"), key=lambda x: x.stat().st_mtime, reverse=True):
                try:
                    out.append(json.loads(fp.read_text(encoding="utf-8")))
                except Exception:
                    continue
            return out[:25]

    # ---------- Job Queue & Checkpoint Recovery ----------
    def create_job(self, prompt: str, mode: str, duration: int, language: str) -> dict[str, Any]:
        jid = f"job_{int(time.time())}_{uuid.uuid4().hex[:5]}"
        job = {
            "id": jid,
            "prompt": prompt[:260],
            "mode": mode,
            "targetDuration": duration,
            "language": language,
            "status": "queued",
            "stage": "Initialized",
            "percent": 5,
            "startedAt": int(time.time() * 1000),
            "finishedAt": None,
            "renderTimeSec": 0.0,
            "estimatedCostUSD": 0.0,  # Free local TTS + SFX + FFmpeg + free tier LLM
            "retries": 0,
            "outputUrl": "",
            "subtitleUrl": "",
            "qc": None,
            "continuity": None,
            "logs": [f"[{time.strftime('%H:%M:%S')}] Job created ({mode}, {duration}s, {language})"],
        }
        self._write_job(job)
        return job

    def update_job(self, job: dict[str, Any], stage: str = "", percent: int | None = None, log: str = "", **extra: Any) -> dict[str, Any]:
        if stage:
            job["stage"] = stage
        if percent is not None:
            job["percent"] = percent
        if log:
            job.setdefault("logs", []).append(f"[{time.strftime('%H:%M:%S')}] {log}")
        job.update(extra)
        self._write_job(job)
        return job

    def _write_job(self, job: dict[str, Any]) -> None:
        with _LOCK:
            (self.jobs_dir / f"{job['id']}.json").write_text(json.dumps(job, ensure_ascii=False, indent=2), encoding="utf-8")

    def list_jobs(self, limit: int = 20) -> list[dict[str, Any]]:
        with _LOCK:
            items: list[dict[str, Any]] = []
            for fp in sorted(self.jobs_dir.glob("*.json"), key=lambda x: x.stat().st_mtime, reverse=True)[:limit]:
                try:
                    items.append(json.loads(fp.read_text(encoding="utf-8")))
                except Exception:
                    continue
            return items
