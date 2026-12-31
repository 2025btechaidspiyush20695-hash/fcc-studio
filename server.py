"""FCC Studio v2 — Standalone AI Chat, Multi-Provider Gateway, Universal API & Media Studio.

Runs completely WITHOUT Free Claude Code installed!
Exposes:
  - Web UI:           http://127.0.0.1:8090
  - OpenAI API:       http://127.0.0.1:8090/v1/chat/completions
  - Anthropic API:    http://127.0.0.1:8090/v1/messages
  - Models endpoint:  http://127.0.0.1:8090/v1/models
"""

from __future__ import annotations

import base64
import json
import mimetypes
import os
import re
import shutil
import threading
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

from apps_manager import (
    find_blender_exe,
    get_enabled_apps_prompt,
    load_apps,
    masked_apps_list,
    save_apps,
    send_discord_message,
    send_telegram_message,
    test_app,
)
from agent_engine import execute_agent_task, execute_blender_task
from media_engine import generate_photo_png, generate_video_mp4
from image_gen import generate_real_image
from cinematic_engine import render_cinematic_film
from film_orchestrator import PRODUCTION_MODES, get_model_orchestration_plan, run_autonomous_production
from production_memory import ProductionMemory
from realistic_video_engine import estimate_realistic_cost, get_realistic_status
from story_director import create_production_plan
from story_video_engine import generate_story_video_with_audio

STUDIO_PROGRESS: dict[str, Any] = {"running": False, "stage": "Idle", "percent": 0, "error": ""}
from pc_control import (
    AGENT_SYSTEM_PROMPT,
    execute_action,
    extract_python_code,
    get_system_status,
    run_blender_script,
    validate_python_syntax,
)
from providers import (
    PROVIDER_MAP,
    chat_completion,
    discover_all_models,
    fetch_provider_models,
    get_stats_snapshot,
    load_config,
    masked_config,
    save_config,
)
from skills_manager import (
    delete_skill,
    detect_create_skill_intent,
    detect_github_skill_url,
    ensure_builtin_skills,
    generate_skill_with_llm,
    get_active_skills_prompt,
    import_skill_from_github,
    list_skills,
    toggle_skill,
)

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"
UPLOAD_DIR = BASE_DIR / "uploads"
OUTPUT_DIR = BASE_DIR / "outputs"
DATA_DIR = BASE_DIR / "data"
CONV_FILE = DATA_DIR / "conversations.json"
CONFIG_FILE = DATA_DIR / "config.json"
APPS_FILE = DATA_DIR / "apps.json"
SKILLS_DIR = DATA_DIR / "skills"

for d in (STATIC_DIR, UPLOAD_DIR, OUTPUT_DIR, DATA_DIR, SKILLS_DIR):
    d.mkdir(parents=True, exist_ok=True)
ensure_builtin_skills(SKILLS_DIR)
PROD_MEMORY = ProductionMemory(DATA_DIR)

STUDIO_PORT = int(os.environ.get("FCC_STUDIO_PORT", "8090"))
_DATA_LOCK = threading.Lock()


def load_conversations() -> list[dict[str, Any]]:
    with _DATA_LOCK:
        if not CONV_FILE.exists():
            return []
        try:
            data = json.loads(CONV_FILE.read_text(encoding="utf-8"))
            return data if isinstance(data, list) else []
        except Exception:
            return []


def save_conversations(convs: list[dict[str, Any]]) -> None:
    with _DATA_LOCK:
        CONV_FILE.write_text(json.dumps(convs, ensure_ascii=False, indent=2), encoding="utf-8")


def extract_json_object(raw: str) -> dict[str, Any] | None:
    raw = (raw or "").strip()
    fence = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", raw, re.DOTALL)
    if fence:
        try:
            return json.loads(fence.group(1))
        except Exception:
            pass
    start = raw.find("{")
    end = raw.rfind("}")
    if start != -1 and end != -1 and end > start:
        try:
            return json.loads(raw[start : end + 1])
        except Exception:
            pass
    return None


def is_blender_build_intent(text: str, history: list[dict[str, Any]] | None = None) -> bool:
    """Detect when the user wants Blender to actually build/create/model/render a 3D scene (including follow-ups)."""
    low = (text or "").lower().strip()
    if not low:
        return False
    action_words = (
        "create", "make", "build", "generate", "design", "model", "render",
        "map", "city", "character", "world", "scene", "house", "temple",
        "castle", "sword", "forest", "mountain", "village", "animate",
        "animation", "banao", "bana", "karo", "banado", "script", "3d",
    )
    has_action = any(re.search(rf"\b{re.escape(w)}\b", low) for w in action_words)
    if "blender" in low and has_action:
        return True
    # Also route obvious 3D architecture/scene follow-ups when Blender was mentioned recently in chat
    if has_action and history:
        recent = " ".join(str(m.get("content") or "").lower() for m in history[-4:])
        if "blender" in recent and any(k in low for k in ("3d", "house", "village", "city", "castle", "temple", "character", "map", "scene", "model", "render", "forest", "room")):
            return True
    return False


def _blender_script_name(prompt: str) -> str:
    words = [w for w in re.findall(r"[a-zA-Z0-9]+", (prompt or "").lower()) if w not in {"use", "blender", "and", "to", "a", "an", "the", "of", "in", "for", "make", "create", "build", "me", "please", "with", "my"}]
    slug = "_".join(words[:4]) if words else "scene"
    return f"{slug}_{int(time.time()) % 10000}"


def handle_blender_order(
    cfg: dict[str, Any],
    order: str,
    model: str,
    effort: str | None,
) -> dict[str, Any]:
    """Delegate Blender orders to the self-healing autonomous verification engine."""
    return execute_blender_task(
        cfg=cfg,
        order=order,
        model=model,
        effort=effort,
        get_blender_exe=lambda: find_blender_exe(APPS_FILE),
        max_attempts=3,
    )


def sanitize_agent_reply(raw_text: str) -> str:
    """Never leak raw/truncated JSON objects into the chat UI."""
    txt = (raw_text or "").strip()
    if txt.startswith("{") and ('"reply"' in txt or '"actions"' in txt):
        m = re.search(r'"reply"\s*:\s*"((?:\\.|[^"\\])*)"', txt)
        if m:
            try:
                return json.loads(f'"{m.group(1)}"')
            except Exception:
                return m.group(1)
        return "Action response truncate ho gaya tha. Please dubara try karo (ya Higher Thinking Effort choose karo)."
    return txt


def is_pc_order_intent(text: str) -> bool:
    """Detect natural English/Hinglish PC/browser/website/install orders right inside normal Chat."""
    low = (text or "").lower().strip()
    if not low or len(low) > 360:
        return False
    # Action words (Hinglish + English)
    patterns = [
        r"\b(kholo|khol do|open|launch|start)\b.{0,40}\b(browser|chrome|edge|youtube|google|website|site|notepad|vscode|vs code|explorer|folder|calculator|calc|spotify|discord|telegram|powershell|cmd|task manager|settings|blender)\b",
        r"\b(blender|3d)\b.{0,60}\b(use|banao|create|make|build|model|map|city|character|scene|render|script|animate|animation|kholo|open)\b",
        r"\b(use|using)\s+(blender|vscode|vs code|powershell|chrome|edge|notepad)\b",
        r"\b(website|site|url|link)\b.{0,30}\b(test|check|verify|ping|kholo|open)\b",
        r"\b(test|check|verify)\b.{0,30}\b(website|site|https?://|\.com|\.in|\.org|\.io)\b",
        r"\b(download|install)\b.{0,40}\b(software|app|program|package|vlc|7zip|git|python|node|chrome|vscode|notepad\+\+|discord|telegram|spotify|blender)\b",
        r"\b(screenshot|screen shot)\b.{0,20}\b(lo|le lo|take|capture|banao)?\b",
        r"\b(cpu|ram|disk|battery)\b.{0,25}\b(status|usage|check|batao|kitna)\b",
        r"\b(create|banao|write|likho)\b.{0,30}\b(file|note\.txt|folder|script)\b",
        r"\b(list|dikhao|show)\b.{0,25}\b(desktop|downloads|documents|files|folder)\b",
        r"\b(send|bhejo)\b.{0,30}\b(telegram|discord)\b",
    ]
    return any(re.search(p, low) for p in patterns)


def safe_filename(name: str) -> str:
    stem = re.sub(r"[^a-zA-Z0-9._-]+", "_", Path(name).name).strip("_.")
    return stem or "file"


def build_image_brief_with_llm(cfg: dict[str, Any], prompt: str, model: str, style: str) -> dict[str, Any]:
    system = (
        "You are a senior visual art director. Given a user's image prompt, return ONLY a valid JSON object "
        "describing a striking poster/graphic composition. No markdown, no extra text.\n"
        '{"headline":"2-6 words","subtitle":"6-14 words","badge":"1-2 words",'
        '"palette":["#0b1020","#1a2a6c","#4f8cff","#a78bfa","#ffffff"],'
        '"mood":"cinematic|minimal|neon|warm|editorial","highlights":["3 short tags"],"composition":"orbit|cards|split|spotlight"}'
    )
    res = chat_completion(
        cfg=cfg,
        requested_model=model,
        messages=[{"role": "user", "content": f"Style: {style}\nPrompt: {prompt}"}],
        system=system,
        max_tokens=700,
        timeout=45,
    )
    parsed = extract_json_object(res.get("text", "")) if res.get("ok") else None
    if parsed:
        return parsed
    return {
        "headline": prompt[:42].strip() or "FCC Studio Visual",
        "subtitle": prompt if len(prompt) <= 90 else prompt[:87] + "...",
        "badge": style.upper() if style != "auto" else "AI VISUAL",
        "palette": ["#090c14", "#172038", "#4f8cff", "#9d7cff", "#f5f7ff"],
        "mood": "cinematic",
        "highlights": ["High-Res PNG", "FCC Studio", "AI Directed"],
        "composition": "orbit",
    }


def build_video_storyboard_with_llm(
    cfg: dict[str, Any],
    prompt: str,
    model: str,
    style: str,
    aspect: str,
    has_images: bool,
) -> dict[str, Any]:
    active_skills_txt = get_active_skills_prompt(SKILLS_DIR)
    system = (
        "You are an anime/storytelling film director and scriptwriter. Given the user's prompt, decide dynamically:\n"
        "- How many speaking characters are needed (1 narrator or 2 characters in conversation)\n"
        "- Each character's name, gender, hair/outfit/eye hex colors, and voice tone\n"
        "- A natural, engaging dialogue script (4 to 6 lines so it feels like a real story, NOT 1-2 words!) in the user's language (Hinglish/English/Hindi)\n"
        "- Each line's emotion/tone: excited | serious | angry | sad | calm | normal\n"
        "- The background music_mood: epic | cyber | dark | happy | calm\n"
        "- A matching visual theme: cyberpunk | neon | warm | sunset | emerald | minimal | explainer | cinematic | royal\n"
        + (f"\nApply these ACTIVE USER SKILLS strictly:\n{active_skills_txt}\n" if active_skills_txt else "")
        + "\nReturn ONLY a valid JSON object (no markdown, no prose):\n"
        '{"title":"Story title","theme":"cyberpunk","music_mood":"cyber","palette":["#070414","#18082e","#00f5ff","#ff2a85","#f8fafc"],'
        '"characters":[{"id":"c1","name":"Aarav","gender":"male","hair":"#1b243b","outfit":"#2563eb","eyes":"#38bdf8","skin":"#ecc2a4"},'
        '{"id":"c2","name":"Maya","gender":"female","hair":"#4a1c3f","outfit":"#a855f7","eyes":"#f472b6","skin":"#f2cdb4"}],'
        '"scenes":[{"speaker":"c1","tone":"excited","text":"Full natural spoken dialogue line here."},'
        '{"speaker":"c2","tone":"serious","text":"Character 2 responds naturally here."}]}'
    )
    res = chat_completion(
        cfg=cfg,
        requested_model=model,
        messages=[{"role": "user", "content": f"Style: {style}\nAspect: {aspect}\nVideo Prompt: {prompt}"}],
        system=system,
        max_tokens=1800,
        timeout=60,
    )
    parsed = extract_json_object(res.get("text", "")) if res.get("ok") else None
    if parsed and isinstance(parsed.get("scenes"), list) and len(parsed["scenes"]) >= 2:
        return parsed

    topic = prompt.strip() or "An AI Story"
    short_topic = " ".join(topic.split()[:5]).title()
    return {
        "title": short_topic,
        "theme": style if style != "auto" else "cyberpunk",
        "music_mood": "epic",
        "palette": ["#070414", "#18082e", "#00f5ff", "#ff2a85", "#f8fafc"],
        "characters": [
            {"id": "c1", "name": "Aarav", "gender": "male", "hair": "#1b243b", "outfit": "#2563eb", "eyes": "#38bdf8", "skin": "#ecc2a4"},
            {"id": "c2", "name": "Maya", "gender": "female", "hair": "#4a1c3f", "outfit": "#a855f7", "eyes": "#f472b6", "skin": "#f2cdb4"},
        ],
        "scenes": [
            {"speaker": "c1", "tone": "excited", "text": f"Yaar suno, aaj hum {short_topic} ke baare mein ek zabardast kahani dekhte hain!"},
            {"speaker": "c2", "tone": "serious", "text": f"Haan bilkul! {topic if len(topic) <= 100 else topic[:97] + '...'} — yeh sochne layak baat hai."},
            {"speaker": "c1", "tone": "calm", "text": "Jab sahi strategy aur consistency mil jaati hai, toh results apne aap badal jaate hain."},
            {"speaker": "c2", "tone": "happy", "text": "Chalo phir aaj se hi shuru karte hain aur is kahani ko sach banate hain!"},
        ],
    }


def list_gallery_assets() -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    for folder, source in ((OUTPUT_DIR, "generated"), (UPLOAD_DIR, "uploaded")):
        for p in sorted(folder.iterdir(), key=lambda x: x.stat().st_mtime, reverse=True):
            if not p.is_file():
                continue
            ext = p.suffix.lower()
            kind = "video" if ext in {".mp4", ".webm", ".mov"} else "image" if ext in {".png", ".jpg", ".jpeg", ".webp", ".gif"} else "file"
            if kind == "file":
                continue
            items.append(
                {
                    "name": p.name,
                    "url": f"/{'outputs' if source == 'generated' else 'uploads'}/{p.name}",
                    "kind": kind,
                    "source": source,
                    "size": p.stat().st_size,
                    "createdAt": int(p.stat().st_mtime * 1000),
                }
            )
    items.sort(key=lambda x: x["createdAt"], reverse=True)
    return items[:80]


def parse_multipart_form(content_type: str, body: bytes) -> list[dict[str, Any]]:
    m = re.search(r"boundary=([^\s;]+)", content_type)
    if not m:
        return []
    boundary = m.group(1).strip('"').encode("utf-8")
    parts = body.split(b"--" + boundary)
    files: list[dict[str, Any]] = []
    for part in parts[1:]:
        if part.startswith(b"--") or len(part) < 4:
            continue
        if part.startswith(b"\r\n"):
            part = part[2:]
        if part.endswith(b"\r\n"):
            part = part[:-2]
        header_end = part.find(b"\r\n\r\n")
        if header_end == -1:
            continue
        headers = part[:header_end].decode("utf-8", errors="ignore")
        payload = part[header_end + 4 :]
        fn_match = re.search(r'filename="([^"]+)"', headers)
        if not fn_match:
            continue
        ct_match = re.search(r"Content-Type:\s*([^\r\n]+)", headers, re.IGNORECASE)
        files.append(
            {
                "filename": fn_match.group(1),
                "content_type": ct_match.group(1).strip() if ct_match else "application/octet-stream",
                "data": payload,
            }
        )
    return files


def run_standalone_auto_setup(provider_id: str, api_key: str, base_url: str = "") -> dict[str, Any]:
    """One-click setup for ANY provider — NO Free Claude Code required!"""
    steps: list[dict[str, str]] = []
    meta = PROVIDER_MAP.get(provider_id)
    if not meta:
        return {"ok": False, "error": f"Unknown provider: {provider_id}", "steps": steps}

    cfg = load_config(CONFIG_FILE)
    api_key = (api_key or "").strip()
    target_url = (base_url or meta["base_url"] or "").strip().rstrip("/")

    if meta["requires_key"] and not api_key:
        return {"ok": False, "error": f"Please enter your {meta['name']} API key.", "steps": steps}
    if not target_url:
        return {"ok": False, "error": "Please enter a valid Base URL.", "steps": steps}

    # Update config temporarily to test
    pdata = cfg["providers"].setdefault(provider_id, {})
    pdata["enabled"] = True
    pdata["base_url"] = target_url
    if api_key:
        # Put new key at front while keeping existing unique keys for multi-key fallback
        existing = [k for k in (pdata.get("api_keys") or []) if k and k != api_key]
        pdata["api_keys"] = [api_key, *existing]

    ok, ids, latency, err = fetch_provider_models(provider_id, cfg, force=True)
    if not ok:
        return {"ok": False, "error": f"Could not verify {meta['name']}: {err}", "steps": steps}

    steps.append({"label": f"{meta['name']} connected ({latency}ms, {len(ids)} models found)", "status": "ok"})

    # Choose best working model (prioritize known good defaults)
    candidates = [m for m in meta["default_models"] if not ids or m in ids]
    if not candidates and ids:
        candidates = ids[:3]

    best_model = f"{provider_id}/{candidates[0]}" if candidates else ""
    if best_model:
        # Quick ping test on first candidate
        test_res = chat_completion(
            cfg=cfg,
            requested_model=best_model,
            messages=[{"role": "user", "content": "Say OK"}],
            max_tokens=16,
            timeout=15,
        )
        if test_res.get("ok"):
            steps.append({"label": f"Verified model: {candidates[0]} ({test_res.get('latencyMs', 0)}ms)", "status": "ok"})
        else:
            steps.append({"label": f"Selected {candidates[0]} (ping timed out, fallback enabled)", "status": "warn"})

        cfg["routing"]["default_model"] = best_model
        if len(candidates) >= 2:
            cfg["routing"]["model_haiku"] = f"{provider_id}/{candidates[1]}"
        # Add to fallback chain if not already present
        fbs = list(cfg["routing"].get("fallbacks") or [])
        for cand in candidates[:2]:
            full = f"{provider_id}/{cand}"
            if full != best_model and full not in fbs:
                fbs.append(full)
        cfg["routing"]["fallbacks"] = fbs[:8]

    save_config(CONFIG_FILE, cfg)
    steps.append({"label": "Saved to standalone config (data/config.json) — ready to use!", "status": "ok"})

    # Optional: sync NVIDIA key to ~/.fcc/.env if FCC is installed (bonus compatibility)
    if provider_id == "nvidia_nim" and api_key:
        fcc_env = Path.home() / ".fcc" / ".env"
        if fcc_env.parent.exists() and fcc_env.exists():
            try:
                lines = [
                    ln for ln in fcc_env.read_text(encoding="utf-8", errors="ignore").splitlines()
                    if not any(ln.startswith(k) for k in ("NVIDIA_NIM_API_KEY=", "MODEL=", "FCC_CONFIG_SCHEMA="))
                ]
                lines.insert(0, "FCC_CONFIG_SCHEMA=2")
                lines.append(f"NVIDIA_NIM_API_KEY={api_key}")
                if best_model:
                    lines.append(f"MODEL={best_model}")
                fcc_env.write_text("\n".join(lines).strip() + "\n", encoding="utf-8")
                steps.append({"label": "Bonus: synced with installed Free Claude Code (.fcc/.env)", "status": "ok"})
            except Exception:
                pass

    return {
        "ok": True,
        "provider": provider_id,
        "defaultModel": best_model,
        "modelsCount": len(ids),
        "steps": steps,
    }


class FCCStudioHandler(BaseHTTPRequestHandler):
    server_version = "FCCStudio/2.0"

    def log_message(self, format: str, *args: Any) -> None:
        pass

    def _send_json(self, code: int, payload: Any) -> None:
        raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(raw)

    def _send_file(self, file_path: Path, download: bool = False) -> None:
        if not file_path.exists() or not file_path.is_file():
            self._send_json(404, {"error": "File not found"})
            return
        mime, _ = mimetypes.guess_type(str(file_path))
        mime = mime or "application/octet-stream"
        size = file_path.stat().st_size

        range_header = self.headers.get("Range")
        if range_header and mime.startswith("video/"):
            m = re.match(r"bytes=(\d+)-(\d*)", range_header)
            if m:
                start = int(m.group(1))
                end = min(int(m.group(2)) if m.group(2) else size - 1, size - 1)
                if start <= end and start < size:
                    length = end - start + 1
                    self.send_response(206)
                    self.send_header("Content-Type", mime)
                    self.send_header("Accept-Ranges", "bytes")
                    self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
                    self.send_header("Content-Length", str(length))
                    self.end_headers()
                    with file_path.open("rb") as f:
                        f.seek(start)
                        self.wfile.write(f.read(length))
                    return

        self.send_response(200)
        self.send_header("Content-Type", mime)
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(size))
        if download:
            self.send_header("Content-Disposition", f'attachment; filename="{file_path.name}"')
        self.end_headers()
        with file_path.open("rb") as f:
            shutil.copyfileobj(f, self.wfile)

    def _read_json(self) -> dict[str, Any]:
        length = int(self.headers.get("Content-Length", "0") or "0")
        raw = self.rfile.read(length) if length > 0 else b"{}"
        return json.loads(raw.decode("utf-8"))

    def do_OPTIONS(self) -> None:
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, Authorization, x-api-key, anthropic-version")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.end_headers()

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path

        # Universal Models Endpoint (OpenAI + Anthropic compatible)
        if path == "/v1/models":
            cfg = load_config(CONFIG_FILE)
            models = discover_all_models(cfg)
            self._send_json(
                200,
                {
                    "object": "list",
                    "data": [
                        {
                            "id": m["id"],
                            "object": "model",
                            "created": 0,
                            "owned_by": m["provider"],
                            "display_name": m["display_name"],
                        }
                        for m in models
                    ],
                },
            )
            return

        if path == "/api/status":
            cfg = load_config(CONFIG_FILE)
            models = discover_all_models(cfg)
            configured_count = sum(1 for p in masked_config(cfg)["providers"].values() if p["configured"])
            self._send_json(
                200,
                {
                    "connected": configured_count > 0 and len(models) > 0,
                    "standalone": True,
                    "studioUrl": f"http://127.0.0.1:{STUDIO_PORT}",
                    "defaultModel": cfg.get("routing", {}).get("default_model", ""),
                    "models": models,
                    "configuredProviders": configured_count,
                    "ffmpeg": shutil.which("ffmpeg") is not None,
                    "stats": get_stats_snapshot(),
                },
            )
            return

        if path == "/api/config":
            cfg = load_config(CONFIG_FILE)
            self._send_json(200, masked_config(cfg))
            return

        if path == "/api/stats":
            self._send_json(200, get_stats_snapshot())
            return

        if path == "/api/pc/status":
            self._send_json(200, get_system_status())
            return

        if path == "/api/apps":
            self._send_json(200, {"apps": masked_apps_list(APPS_FILE)})
            return

        if path == "/api/skills":
            self._send_json(200, {"skills": list_skills(SKILLS_DIR)})
            return

        if path == "/api/studio/progress":
            self._send_json(200, STUDIO_PROGRESS)
            return

        if path == "/api/studio/modes":
            cfg = load_config(CONFIG_FILE)
            self._send_json(
                200,
                {
                    "modes": PRODUCTION_MODES,
                    "orchestration": get_model_orchestration_plan(cfg),
                    "realistic": get_realistic_status(cfg),
                },
            )
            return

        if path == "/api/studio/realistic-status":
            cfg = load_config(CONFIG_FILE)
            st = get_realistic_status(cfg)
            st["estimate60s"] = estimate_realistic_cost(60, st.get("activeProvider") or "fal")
            self._send_json(200, st)
            return

        if path == "/api/studio/characters":
            self._send_json(200, {"characters": PROD_MEMORY.list_characters()})
            return

        if path == "/api/studio/jobs":
            self._send_json(200, {"jobs": PROD_MEMORY.list_jobs(), "stories": PROD_MEMORY.list_stories()})
            return

        if path == "/api/conversations":
            self._send_json(200, {"conversations": load_conversations()})
            return

        if path == "/api/assets":
            self._send_json(200, {"assets": list_gallery_assets()})
            return

        if path.startswith("/uploads/"):
            fname = safe_filename(path[len("/uploads/") :])
            qs = parse_qs(parsed.query)
            self._send_file(UPLOAD_DIR / fname, download=qs.get("dl") == ["1"])
            return

        if path.startswith("/outputs/"):
            fname = safe_filename(path[len("/outputs/") :])
            qs = parse_qs(parsed.query)
            self._send_file(OUTPUT_DIR / fname, download=qs.get("dl") == ["1"])
            return

        rel = "index.html" if path in ("/", "") else path.lstrip("/")
        target = (STATIC_DIR / rel).resolve()
        if not str(target).startswith(str(STATIC_DIR.resolve())) or not target.exists():
            target = STATIC_DIR / "index.html"
        self._send_file(target)

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path

        # Universal OpenAI-compatible Chat Completions endpoint
        if path == "/v1/chat/completions":
            try:
                body = self._read_json()
                cfg = load_config(CONFIG_FILE)
                res = chat_completion(
                    cfg=cfg,
                    requested_model=body.get("model") or "",
                    messages=body.get("messages") or [],
                    max_tokens=int(body.get("max_tokens") or 2048),
                    is_anthropic_input=False,
                )
                if not res.get("ok"):
                    self._send_json(502, {"error": {"message": res.get("error", "Upstream error"), "type": "api_error"}})
                    return
                self._send_json(
                    200,
                    {
                        "id": f"chatcmpl-{uuid.uuid4().hex[:12]}",
                        "object": "chat.completion",
                        "created": int(time.time()),
                        "model": res["model"],
                        "choices": [
                            {
                                "index": 0,
                                "message": {"role": "assistant", "content": res["text"]},
                                "finish_reason": "stop",
                            }
                        ],
                        "usage": res.get("usage") or {},
                    },
                )
            except Exception as exc:
                self._send_json(500, {"error": {"message": str(exc)}})
            return

        # Universal Anthropic-compatible Messages endpoint (works with Claude Code!)
        if path == "/v1/messages":
            try:
                body = self._read_json()
                cfg = load_config(CONFIG_FILE)
                sys_prompt = body.get("system")
                if isinstance(sys_prompt, list):
                    sys_prompt = "\n".join(b.get("text", "") for b in sys_prompt if isinstance(b, dict))
                res = chat_completion(
                    cfg=cfg,
                    requested_model=body.get("model") or "",
                    messages=body.get("messages") or [],
                    system=sys_prompt if isinstance(sys_prompt, str) else None,
                    max_tokens=int(body.get("max_tokens") or 2048),
                    is_anthropic_input=True,
                )
                if not res.get("ok"):
                    self._send_json(502, {"type": "error", "error": {"type": "api_error", "message": res.get("error", "Upstream error")}})
                    return
                self._send_json(
                    200,
                    {
                        "id": f"msg_{uuid.uuid4().hex[:12]}",
                        "type": "message",
                        "role": "assistant",
                        "model": body.get("model") or res["model"],
                        "content": [{"type": "text", "text": res["text"]}],
                        "stop_reason": "end_turn",
                        "usage": {"input_tokens": 0, "output_tokens": 0},
                    },
                )
            except Exception as exc:
                self._send_json(500, {"type": "error", "error": {"type": "api_error", "message": str(exc)}})
            return

        if path == "/api/config":
            try:
                body = self._read_json()
                cfg = load_config(CONFIG_FILE)
                if isinstance(body.get("providerUpdate"), dict):
                    pu = body["providerUpdate"]
                    pid = pu.get("id")
                    if pid in PROVIDER_MAP:
                        pdata = cfg["providers"].setdefault(pid, {})
                        if "enabled" in pu:
                            pdata["enabled"] = bool(pu["enabled"])
                        if "base_url" in pu:
                            pdata["base_url"] = str(pu["base_url"]).strip()
                        if "api_keys_text" in pu:
                            # Parse newline or comma separated keys; empty leaves untouched unless clear=True
                            raw_keys = [k.strip() for k in re.split(r"[\r\n,]+", str(pu["api_keys_text"])) if k.strip()]
                            if raw_keys or pu.get("clearKeys"):
                                pdata["api_keys"] = raw_keys
                        if pu.get("addKey"):
                            k = str(pu["addKey"]).strip()
                            if k:
                                keys = [x for x in (pdata.get("api_keys") or []) if x and x != k]
                                pdata["api_keys"] = [k, *keys]
                                pdata["enabled"] = True
                if isinstance(body.get("routing"), dict):
                    for k in ("default_model", "model_opus", "model_sonnet", "model_haiku", "reasoning_effort", "fallbacks"):
                        if k in body["routing"]:
                            cfg["routing"][k] = body["routing"][k]
                if isinstance(body.get("server"), dict):
                    sv = body["server"]
                    if "auth_enabled" in sv:
                        cfg["server"]["auth_enabled"] = bool(sv["auth_enabled"])
                    if "auth_token" in sv and sv["auth_token"]:
                        cfg["server"]["auth_token"] = str(sv["auth_token"]).strip()
                    if "host" in sv:
                        cfg["server"]["host"] = str(sv["host"]).strip()
                save_config(CONFIG_FILE, cfg)
                self._send_json(200, {"ok": True, "config": masked_config(cfg)})
            except Exception as exc:
                self._send_json(400, {"ok": False, "error": str(exc)})
            return

        if path == "/api/provider/test":
            try:
                body = self._read_json()
                pid = body.get("id", "")
                cfg = load_config(CONFIG_FILE)
                ok, ids, latency, err = fetch_provider_models(pid, cfg, force=True)
                self._send_json(200, {"ok": ok, "modelsCount": len(ids), "latencyMs": latency, "error": err, "sampleModels": ids[:8]})
            except Exception as exc:
                self._send_json(500, {"ok": False, "error": str(exc)})
            return

        if path == "/api/setup":
            try:
                body = self._read_json()
                pid = body.get("provider") or "nvidia_nim"
                api_key = body.get("apiKey") or ""
                base_url = body.get("baseUrl") or ""
                result = run_standalone_auto_setup(pid, api_key, base_url)
                self._send_json(200 if result.get("ok") else 400, result)
            except Exception as exc:
                self._send_json(500, {"ok": False, "error": str(exc)})
            return

        if path == "/api/pc/action":
            try:
                body = self._read_json()
                apps_ctx = {
                    "send_telegram": lambda m: send_telegram_message(APPS_FILE, m),
                    "send_discord": lambda m: send_discord_message(APPS_FILE, m),
                    "get_blender_exe": lambda: find_blender_exe(APPS_FILE),
                }
                result = execute_action(body, OUTPUT_DIR, apps_ctx=apps_ctx)
                self._send_json(200, result)
            except Exception as exc:
                self._send_json(500, {"ok": False, "summary": str(exc)})
            return

        if path == "/api/agent":
            try:
                body = self._read_json()
                cfg = load_config(CONFIG_FILE)
                order = (body.get("prompt") or "").strip()
                model = body.get("model") or cfg.get("routing", {}).get("default_model") or ""
                effort = body.get("effort") or cfg.get("routing", {}).get("reasoning_effort") or None
                auto_exec = bool(body.get("autoExecute", True))
                if not order:
                    self._send_json(400, {"error": "Order is required"})
                    return

                sk_intent = detect_create_skill_intent(order)
                if sk_intent:
                    sname, sdesc = sk_intent
                    sk = generate_skill_with_llm(cfg, SKILLS_DIR, sname, sdesc, model=model)
                    self._send_json(
                        200,
                        {
                            "ok": True,
                            "reply": f"Nayi skill ready hai: {sk['icon']} {sk['name']} — ab yeh active hai aur Skills tab mein save ho gayi!",
                            "actions": [{"ok": True, "action": "create_skill", "summary": f"Created skill: {sk['name']}"}],
                            "createdSkill": sk,
                            "model": model,
                        },
                    )
                    return

                # Fast-path zero-truncation Blender 3D pipeline
                if is_blender_build_intent(order):
                    b_out = handle_blender_order(cfg=cfg, order=order, model=model, effort=effort)
                    self._send_json(200, b_out)
                    return

                apps_ctx = {
                    "send_telegram": lambda m: send_telegram_message(APPS_FILE, m),
                    "send_discord": lambda m: send_discord_message(APPS_FILE, m),
                    "get_blender_exe": lambda: find_blender_exe(APPS_FILE),
                }
                ag_out = execute_agent_task(
                    cfg=cfg,
                    messages=[{"role": "user", "content": order}],
                    system_extra=get_enabled_apps_prompt(APPS_FILE) + "\n\n" + get_active_skills_prompt(SKILLS_DIR),
                    output_dir=OUTPUT_DIR,
                    apps_ctx=apps_ctx,
                    model=model,
                    effort=effort,
                    auto_exec=auto_exec,
                )
                if not ag_out.get("ok") and ag_out.get("error"):
                    self._send_json(502, {"error": ag_out["error"]})
                    return
                self._send_json(200, ag_out)
            except Exception as exc:
                self._send_json(500, {"error": str(exc)})
            return

        if path == "/api/apps":
            try:
                body = self._read_json()
                app_id = body.get("id", "")
                state = load_apps(APPS_FILE)
                if app_id not in state:
                    self._send_json(400, {"ok": False, "error": "Unknown app"})
                    return
                if "enabled" in body:
                    state[app_id]["enabled"] = bool(body["enabled"])
                if isinstance(body.get("config"), dict):
                    cur_cfg = state[app_id].setdefault("config", {})
                    for k, v in body["config"].items():
                        val = str(v or "").strip()
                        if val and "…" not in val and val != "****":
                            cur_cfg[k] = val
                save_apps(APPS_FILE, state)
                self._send_json(200, {"ok": True, "apps": masked_apps_list(APPS_FILE)})
            except Exception as exc:
                self._send_json(400, {"ok": False, "error": str(exc)})
            return

        if path == "/api/apps/test":
            try:
                body = self._read_json()
                result = test_app(APPS_FILE, str(body.get("id") or ""))
                self._send_json(200, result)
            except Exception as exc:
                self._send_json(500, {"ok": False, "summary": str(exc)})
            return

        if path == "/api/skills/create":
            try:
                body = self._read_json()
                cfg = load_config(CONFIG_FILE)
                name = (body.get("name") or "").strip()
                desc = (body.get("description") or "").strip()
                model = body.get("model") or cfg.get("routing", {}).get("default_model") or ""
                if not name or not desc:
                    self._send_json(400, {"ok": False, "error": "Skill name and description are required"})
                    return
                sk = generate_skill_with_llm(cfg, SKILLS_DIR, name, desc, model=model)
                self._send_json(200, {"ok": True, "skill": sk, "skills": list_skills(SKILLS_DIR)})
            except Exception as exc:
                self._send_json(500, {"ok": False, "error": str(exc)})
            return

        if path == "/api/skills/import-github":
            try:
                body = self._read_json()
                cfg = load_config(CONFIG_FILE)
                github_url = (body.get("url") or "").strip()
                model = body.get("model") or cfg.get("routing", {}).get("default_model") or ""
                ok, sk, err = import_skill_from_github(cfg, SKILLS_DIR, github_url, model=model)
                if not ok or not sk:
                    self._send_json(400, {"ok": False, "error": err or "Could not import GitHub repo"})
                    return
                self._send_json(200, {"ok": True, "skill": sk, "skills": list_skills(SKILLS_DIR)})
            except Exception as exc:
                self._send_json(500, {"ok": False, "error": str(exc)})
            return

        if path == "/api/skills/toggle":
            try:
                body = self._read_json()
                sk = toggle_skill(SKILLS_DIR, str(body.get("slug") or ""), bool(body.get("enabled")))
                if not sk:
                    self._send_json(404, {"ok": False, "error": "Skill not found"})
                    return
                self._send_json(200, {"ok": True, "skill": sk, "skills": list_skills(SKILLS_DIR)})
            except Exception as exc:
                self._send_json(400, {"ok": False, "error": str(exc)})
            return

        if path == "/api/skills/delete":
            try:
                body = self._read_json()
                ok = delete_skill(SKILLS_DIR, str(body.get("slug") or ""))
                self._send_json(200, {"ok": ok, "skills": list_skills(SKILLS_DIR)})
            except Exception as exc:
                self._send_json(400, {"ok": False, "error": str(exc)})
            return

        if path == "/api/conversations":
            try:
                body = self._read_json()
                convs = body.get("conversations", [])
                if not isinstance(convs, list):
                    self._send_json(400, {"error": "conversations must be a list"})
                    return
                save_conversations(convs)
                self._send_json(200, {"ok": True})
            except Exception as exc:
                self._send_json(400, {"error": str(exc)})
            return

        if path == "/api/upload":
            try:
                length = int(self.headers.get("Content-Length", "0") or "0")
                if length > 80 * 1024 * 1024:
                    self._send_json(413, {"error": "Upload exceeds 80 MB limit"})
                    return
                raw = self.rfile.read(length)
                parts = parse_multipart_form(self.headers.get("Content-Type", ""), raw)
                if not parts:
                    self._send_json(400, {"error": "No files received"})
                    return
                saved: list[dict[str, Any]] = []
                for p in parts:
                    clean = safe_filename(p["filename"])
                    unique_name = f"{int(time.time())}_{uuid.uuid4().hex[:6]}_{clean}"
                    dest = UPLOAD_DIR / unique_name
                    dest.write_bytes(p["data"])
                    ext = dest.suffix.lower()
                    kind = "video" if ext in {".mp4", ".webm", ".mov", ".mkv"} else "image" if ext in {".png", ".jpg", ".jpeg", ".webp", ".gif"} else "file"
                    saved.append(
                        {
                            "name": clean,
                            "storedName": unique_name,
                            "url": f"/uploads/{unique_name}",
                            "kind": kind,
                            "mime": p["content_type"],
                            "size": len(p["data"]),
                        }
                    )
                self._send_json(200, {"files": saved})
            except Exception as exc:
                self._send_json(500, {"error": str(exc)})
            return

        if path == "/api/chat":
            try:
                body = self._read_json()
                cfg = load_config(CONFIG_FILE)
                model = body.get("model") or cfg.get("routing", {}).get("default_model") or ""
                effort = body.get("effort") or None
                history = body.get("messages") or []
                attachments = body.get("attachments") or []

                api_msgs: list[dict[str, Any]] = []
                for m in history[-12:]:
                    role = m.get("role", "user")
                    if role in ("user", "assistant"):
                        api_msgs.append({"role": role, "content": m.get("content", "")})

                last_user_text = api_msgs[-1]["content"] if api_msgs and api_msgs[-1]["role"] == "user" else ""
                if isinstance(last_user_text, str):
                    gh_skill_url = detect_github_skill_url(last_user_text)
                    if gh_skill_url:
                        ok_gh, sk_gh, err_gh = import_skill_from_github(cfg, SKILLS_DIR, gh_skill_url, model=model)
                        if ok_gh and sk_gh:
                            reply_txt = (
                                f"GitHub repo ko skill ke roop mein save kar diya!\n\n"
                                f"{sk_gh['icon']} {sk_gh['name']}\n"
                                f"{sk_gh['description']}\n"
                                f"Source: {gh_skill_url}\n\n"
                                f"Status: Active (Skills tab mein dekh sakte ho)."
                            )
                            self._send_json(200, {"ok": True, "text": reply_txt, "model": model, "createdSkill": sk_gh})
                            return
                        self._send_json(200, {"ok": True, "text": f"GitHub skill import fail hua: {err_gh}", "model": model})
                        return

                    sk_intent = detect_create_skill_intent(last_user_text)
                    if sk_intent:
                        sname, sdesc = sk_intent
                        sk = generate_skill_with_llm(cfg, SKILLS_DIR, sname, sdesc, model=model)
                        reply_txt = (
                            f"Nayi skill auto-generate hokar save ho gayi hai!\n\n"
                            f"{sk['icon']} {sk['name']}\n"
                            f"{sk['description']}\n\n"
                            f"Status: Active (Skills tab mein dekh ya manage kar sakte ho)."
                        )
                        self._send_json(200, {"ok": True, "text": reply_txt, "model": model, "createdSkill": sk})
                        return

                    # Seamless Antigravity-style execution when Computer switch is ON (or order intent detected)
                    computer_access = bool(body.get("computerAccess", False))
                    if not attachments and is_blender_build_intent(last_user_text, api_msgs):
                        b_out = handle_blender_order(cfg=cfg, order=last_user_text, model=model, effort=effort)
                        self._send_json(
                            200,
                            {
                                "ok": True,
                                "text": b_out.get("reply", "Done!"),
                                "actions": b_out.get("actions", []),
                                "model": b_out.get("model", model),
                                "effort": b_out.get("effort", effort),
                                "thinking": b_out.get("thinking", ""),
                                "latencyMs": b_out.get("latencyMs"),
                            },
                        )
                        return

                    if not attachments and (computer_access or is_pc_order_intent(last_user_text)):
                        apps_ctx = {
                            "send_telegram": lambda m: send_telegram_message(APPS_FILE, m),
                            "send_discord": lambda m: send_discord_message(APPS_FILE, m),
                            "get_blender_exe": lambda: find_blender_exe(APPS_FILE),
                        }
                        ag_out = execute_agent_task(
                            cfg=cfg,
                            messages=api_msgs,
                            system_extra=get_enabled_apps_prompt(APPS_FILE) + "\n\n" + get_active_skills_prompt(SKILLS_DIR),
                            output_dir=OUTPUT_DIR,
                            apps_ctx=apps_ctx,
                            model=model,
                            effort=effort,
                            auto_exec=True,
                        )
                        if ag_out.get("ok") and (ag_out.get("actions") or computer_access):
                            self._send_json(
                                200,
                                {
                                    "ok": True,
                                    "text": ag_out.get("reply", "Done!"),
                                    "actions": ag_out.get("actions", []),
                                    "model": ag_out.get("model", model),
                                    "effort": ag_out.get("effort", effort),
                                    "thinking": ag_out.get("thinking", ""),
                                    "latencyMs": ag_out.get("latencyMs"),
                                },
                            )
                            return

                if api_msgs and api_msgs[-1]["role"] == "user" and attachments:
                    blocks: list[dict[str, Any]] = []
                    notes: list[str] = []
                    for att in attachments:
                        url = att.get("url", "")
                        if att.get("kind") == "image" and url.startswith("/uploads/"):
                            fpath = UPLOAD_DIR / safe_filename(url[len("/uploads/") :])
                            if fpath.exists() and fpath.stat().st_size < 6 * 1024 * 1024:
                                mime, _ = mimetypes.guess_type(str(fpath))
                                b64 = base64.b64encode(fpath.read_bytes()).decode("ascii")
                                blocks.append({"type": "image", "source": {"type": "base64", "media_type": mime or "image/png", "data": b64}})
                            notes.append(f"[Attached image: {att.get('name', fpath.name)}]")
                        elif att.get("kind") == "video":
                            notes.append(f"[Attached video: {att.get('name', 'video')}]")
                    user_text = ("\n".join(notes) + "\n\n" if notes else "") + api_msgs[-1]["content"]
                    blocks.append({"type": "text", "text": user_text})
                    api_msgs[-1]["content"] = blocks

                skills_ctx = get_active_skills_prompt(SKILLS_DIR)
                apps_ctx_txt = get_enabled_apps_prompt(APPS_FILE)
                sys_prompt = (
                    "You are FCC Studio, a standalone all-in-one AI assistant & creative studio. "
                    "Answer clearly, concisely, and helpfully. If the user asks you to control files/folders/software on their PC "
                    "and Computer access is OFF, tell them to turn ON the 'Computer' switch in the bottom chat bar (never mention 'Agent mode'). "
                    "Users can also say 'new skill banao <name> - <description>' to build a new skill.\n\n"
                    + skills_ctx
                    + "\n\n"
                    + apps_ctx_txt
                )

                res = chat_completion(
                    cfg=cfg,
                    requested_model=model,
                    messages=api_msgs,
                    system=sys_prompt,
                    max_tokens=2048,
                    reasoning_effort=effort,
                    is_anthropic_input=True,
                )
                if not res.get("ok"):
                    self._send_json(502, {"error": res.get("error", "All configured providers failed.")})
                    return
                self._send_json(200, res)
            except Exception as exc:
                self._send_json(500, {"error": str(exc)})
            return

        if path == "/api/generate/image":
            try:
                body = self._read_json()
                cfg = load_config(CONFIG_FILE)
                prompt = (body.get("prompt") or "").strip()
                model = body.get("model") or cfg.get("routing", {}).get("default_model") or ""
                style = body.get("style") or "auto"
                aspect = body.get("aspect") or "16:9"
                attachments = body.get("attachments") or []
                if not prompt:
                    self._send_json(400, {"error": "Prompt is required"})
                    return
                ref_images = [
                    UPLOAD_DIR / safe_filename(att["url"][len("/uploads/") :])
                    for att in attachments
                    if att.get("kind") == "image" and str(att.get("url", "")).startswith("/uploads/")
                ]
                ref_images = [p for p in ref_images if p.exists()]
                out_name = f"photo_{int(time.time())}_{uuid.uuid4().hex[:6]}.png"
                out_path = OUTPUT_DIR / out_name
                use_poster = bool(body.get("posterMode", False)) or bool(
                    re.search(r"\b(poster|thumbnail|banner|cover\s+art|graphic\s+card|title\s+card|infographic)\b", prompt.lower())
                    and ref_images
                )
                if not use_poster:
                    gen = generate_real_image(
                        cfg=cfg,
                        prompt=prompt,
                        out_path=out_path,
                        aspect=aspect,
                        style=style,
                        model=model,
                    )
                    if gen.get("ok"):
                        self._send_json(
                            200,
                            {
                                "url": f"/outputs/{out_name}",
                                "name": out_name,
                                "kind": "image",
                                "provider": gen.get("provider"),
                                "width": gen.get("width"),
                                "height": gen.get("height"),
                                "promptUsed": gen.get("promptUsed"),
                                "latencyMs": gen.get("latencyMs"),
                                "brief": {"headline": prompt[:60]},
                                "model": gen.get("provider") or model,
                            },
                        )
                        return
                    self._send_json(502, {"error": gen.get("error", "Real AI image generation failed")})
                    return

                brief = build_image_brief_with_llm(cfg, prompt, model, style)
                generate_photo_png(
                    brief=brief,
                    out_path=out_path,
                    aspect=aspect,
                    style=style,
                    ref_image=ref_images[0] if ref_images else None,
                    model_label=(model.split("/")[-1] if model else "FCC Studio"),
                )
                self._send_json(200, {"url": f"/outputs/{out_name}", "name": out_name, "kind": "image", "brief": brief, "model": model})
            except Exception as exc:
                self._send_json(500, {"error": str(exc)})
            return

        if path == "/api/studio/realistic-config":
            try:
                body = self._read_json()
                pid = str(body.get("provider") or "").strip().lower()
                api_key = str(body.get("apiKey") or "").strip()
                if pid not in ("fal", "replicate"):
                    self._send_json(400, {"ok": False, "error": "Provider must be 'fal' or 'replicate'"})
                    return
                if not api_key:
                    self._send_json(400, {"ok": False, "error": "API key is required"})
                    return
                cfg = load_config(CONFIG_FILE)
                pdata = cfg.setdefault("providers", {}).setdefault(pid, {"enabled": True, "api_keys": []})
                pdata["enabled"] = True
                pdata["api_keys"] = [api_key]
                save_config(CONFIG_FILE, cfg)
                st = get_realistic_status(cfg)
                st["estimate60s"] = estimate_realistic_cost(60, st.get("activeProvider") or pid)
                self._send_json(200, {"ok": True, "realistic": st})
            except Exception as exc:
                self._send_json(500, {"ok": False, "error": str(exc)})
            return

        if path == "/api/studio/render":
            try:
                body = self._read_json()
                cfg = load_config(CONFIG_FILE)
                prompt = (body.get("script") or body.get("prompt") or "").strip()
                target_duration = int(body.get("duration") or 60)
                language = str(body.get("language") or "hi")
                mode = str(body.get("mode") or body.get("style") or "cinematic")
                aspect = str(body.get("aspect") or "9:16")
                model = body.get("model") or cfg.get("routing", {}).get("default_model") or ""
                if not prompt:
                    self._send_json(400, {"ok": False, "error": "Story script is required"})
                    return

                def _cb(stage: str, pct: int) -> None:
                    STUDIO_PROGRESS.update({"running": True, "stage": stage, "percent": pct, "error": ""})

                result = run_autonomous_production(
                    cfg=cfg,
                    memory=PROD_MEMORY,
                    output_dir=OUTPUT_DIR,
                    prompt=prompt,
                    mode=mode,
                    target_duration=target_duration,
                    language=language,
                    aspect=aspect,
                    model=model,
                    active_skills_txt=get_active_skills_prompt(SKILLS_DIR),
                    progress_cb=_cb,
                )
                STUDIO_PROGRESS.update({"running": False, "stage": "Complete — QC verified!", "percent": 100})
                self._send_json(200, result)
            except Exception as exc:
                STUDIO_PROGRESS.update({"running": False, "stage": "Error", "percent": 0, "error": str(exc)})
                self._send_json(500, {"ok": False, "error": str(exc)})
            return

        if path == "/api/generate/video":
            try:
                body = self._read_json()
                cfg = load_config(CONFIG_FILE)
                prompt = (body.get("prompt") or "").strip()
                model = body.get("model") or cfg.get("routing", {}).get("default_model") or ""
                style = body.get("style") or "auto"
                aspect = body.get("aspect") or "9:16"
                attachments = body.get("attachments") or []
                if not prompt:
                    self._send_json(400, {"error": "Prompt is required"})
                    return
                ref_images = [
                    UPLOAD_DIR / safe_filename(att["url"][len("/uploads/") :])
                    for att in attachments
                    if att.get("kind") == "image" and str(att.get("url", "")).startswith("/uploads/")
                ]
                ref_images = [p for p in ref_images if p.exists()]
                storyboard = build_video_storyboard_with_llm(cfg, prompt, model, style, aspect, bool(ref_images))
                out_name = f"video_{int(time.time())}_{uuid.uuid4().hex[:6]}.mp4"
                if ref_images:
                    storyboard = build_video_storyboard_with_llm(cfg, prompt, model, style, aspect, True)
                    meta = generate_video_mp4(
                        storyboard=storyboard,
                        out_path=OUTPUT_DIR / out_name,
                        aspect=aspect,
                        style=style,
                        ref_images=ref_images,
                        model_label=(model.split("/")[-1] if model else "FCC Studio"),
                    )
                else:
                    target_dur = int(body.get("duration") or 45)
                    language = str(body.get("language") or "hi")
                    plan = create_production_plan(
                        cfg=cfg,
                        prompt=prompt,
                        target_duration=target_dur,
                        language=language,
                        style=style,
                        model=model,
                        active_skills_txt=get_active_skills_prompt(SKILLS_DIR),
                    )
                    storyboard = plan
                    meta = render_cinematic_film(
                        plan=plan,
                        out_path=OUTPUT_DIR / out_name,
                        aspect=aspect,
                        quality="720p",
                        fps=24,
                    )
                self._send_json(200, {"url": f"/outputs/{out_name}", "name": out_name, "kind": "video", "storyboard": storyboard, "meta": meta, "model": model})
            except Exception as exc:
                self._send_json(500, {"error": str(exc)})
            return

        self._send_json(404, {"error": "Not found"})


def main() -> None:
    cfg = load_config(CONFIG_FILE)
    host = cfg.get("server", {}).get("host") or "127.0.0.1"
    server = ThreadingHTTPServer((host, STUDIO_PORT), FCCStudioHandler)
    print(f"FCC Studio v2.0 (Standalone) running at http://127.0.0.1:{STUDIO_PORT}", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
