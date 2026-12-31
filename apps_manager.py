"""FCC Studio — Connected Apps & Integrations Manager."""

from __future__ import annotations

import json
import threading
from pathlib import Path
from typing import Any

import requests

from pc_control import open_app

_LOCK = threading.Lock()

APPS_CATALOG: list[dict[str, Any]] = [
    # Local Windows Apps
    {"id": "chrome", "name": "Google Chrome", "category": "local", "icon": "🌐", "desc": "Launch Chrome, open websites, research tabs", "fields": []},
    {"id": "edge", "name": "Microsoft Edge", "category": "local", "icon": "🧭", "desc": "Launch Edge & open web pages", "fields": []},
    {"id": "vscode", "name": "VS Code", "category": "local", "icon": "💻", "desc": "Open VS Code editor for coding tasks", "fields": []},
    {"id": "explorer", "name": "File Explorer", "category": "local", "icon": "📁", "desc": "Open & browse local PC folders", "fields": []},
    {"id": "notepad", "name": "Notepad", "category": "local", "icon": "📝", "desc": "Quick notes & text editing", "fields": []},
    {"id": "powershell", "name": "PowerShell", "category": "local", "icon": "⚡", "desc": "Run safe Windows automation commands", "fields": []},
    {"id": "calculator", "name": "Calculator", "category": "local", "icon": "🧮", "desc": "Open Windows Calculator", "fields": []},
    {"id": "spotify", "name": "Spotify", "category": "local", "icon": "🎵", "desc": "Open Spotify desktop app", "fields": []},
    {
        "id": "blender",
        "name": "Blender (3D Animation)",
        "category": "local",
        "icon": "🧊",
        "desc": "Connect Blender for real 3D scene rendering, rigging & camera animation",
        "fields": [
            {"key": "blender_path", "label": "Blender Executable Path (optional)", "secret": False, "placeholder": "C:\\Program Files\\Blender Foundation\\Blender 4.2\\blender.exe"},
        ],
    },
    # Connected Cloud / Bot Services
    {
        "id": "telegram_bot",
        "name": "Telegram Bot",
        "category": "cloud",
        "icon": "✈️",
        "desc": "Send AI alerts, summaries & messages to your Telegram",
        "fields": [
            {"key": "bot_token", "label": "Bot Token (from @BotFather)", "secret": True, "placeholder": "123456:ABC-DEF..."},
            {"key": "chat_id", "label": "Chat ID (from @userinfobot)", "secret": False, "placeholder": "987654321"},
        ],
    },
    {
        "id": "discord_webhook",
        "name": "Discord Webhook",
        "category": "cloud",
        "icon": "💬",
        "desc": "Post AI outputs, logs & updates to a Discord channel",
        "fields": [
            {"key": "webhook_url", "label": "Webhook URL", "secret": True, "placeholder": "https://discord.com/api/webhooks/..."},
        ],
    },
    {
        "id": "github",
        "name": "GitHub",
        "category": "cloud",
        "icon": "🐙",
        "desc": "Access your GitHub repos & check status via Personal Access Token",
        "fields": [
            {"key": "token", "label": "Personal Access Token (PAT)", "secret": True, "placeholder": "ghp_..."},
            {"key": "username", "label": "Username (optional)", "secret": False, "placeholder": "your-github-username"},
        ],
    },
    {
        "id": "custom_webhook",
        "name": "Custom Webhook / n8n / Zapier",
        "category": "cloud",
        "icon": "🔗",
        "desc": "Trigger any external workflow or automation endpoint",
        "fields": [
            {"key": "webhook_url", "label": "Webhook URL", "secret": False, "placeholder": "https://..."},
        ],
    },
]

APP_MAP = {a["id"]: a for a in APPS_CATALOG}


def default_apps_state() -> dict[str, Any]:
    return {
        a["id"]: {
            "enabled": a["category"] == "local" and a["id"] in ("chrome", "vscode", "explorer", "notepad"),
            "config": {},
        }
        for a in APPS_CATALOG
    }


def load_apps(apps_file: Path) -> dict[str, Any]:
    with _LOCK:
        state = default_apps_state()
        if apps_file.exists():
            try:
                saved = json.loads(apps_file.read_text(encoding="utf-8"))
                if isinstance(saved, dict):
                    for aid, adata in saved.items():
                        if aid in state and isinstance(adata, dict):
                            state[aid].update(adata)
            except Exception:
                pass
        else:
            apps_file.parent.mkdir(parents=True, exist_ok=True)
            apps_file.write_text(json.dumps(state, indent=2), encoding="utf-8")
        return state


def save_apps(apps_file: Path, state: dict[str, Any]) -> None:
    with _LOCK:
        apps_file.parent.mkdir(parents=True, exist_ok=True)
        apps_file.write_text(json.dumps(state, indent=2), encoding="utf-8")


def masked_apps_list(apps_file: Path) -> list[dict[str, Any]]:
    state = load_apps(apps_file)
    out: list[dict[str, Any]] = []
    for meta in APPS_CATALOG:
        aid = meta["id"]
        st = state.get(aid, {})
        cfg = st.get("config") or {}
        masked_cfg: dict[str, Any] = {}
        configured = meta["category"] == "local"
        for f in meta["fields"]:
            val = str(cfg.get(f["key"]) or "")
            if f["secret"] and val:
                masked_cfg[f["key"]] = (val[:5] + "…" + val[-3:]) if len(val) > 10 else "****"
            else:
                masked_cfg[f["key"]] = val
        if meta["category"] == "cloud":
            first_key = meta["fields"][0]["key"] if meta["fields"] else ""
            configured = bool(cfg.get(first_key))
        out.append(
            {
                **meta,
                "enabled": bool(st.get("enabled")),
                "configured": configured,
                "config": masked_cfg,
            }
        )
    return out


def send_telegram_message(apps_file: Path, message: str) -> dict[str, Any]:
    state = load_apps(apps_file)
    cfg = (state.get("telegram_bot") or {}).get("config") or {}
    token = str(cfg.get("bot_token") or "").strip()
    chat_id = str(cfg.get("chat_id") or "").strip()
    if not token or not chat_id:
        return {"ok": False, "action": "send_telegram", "summary": "Telegram Bot token/chat_id not configured"}
    try:
        r = requests.post(
            f"https://api.telegram.org/bot{token}/sendMessage",
            json={"chat_id": chat_id, "text": message or "Hello from FCC Studio!"},
            timeout=10,
        )
        if r.status_code == 200:
            return {"ok": True, "action": "send_telegram", "summary": "Message sent to Telegram"}
        return {"ok": False, "action": "send_telegram", "summary": f"Telegram HTTP {r.status_code}: {r.text[:120]}"}
    except Exception as exc:
        return {"ok": False, "action": "send_telegram", "summary": str(exc)[:140]}


def send_discord_message(apps_file: Path, message: str) -> dict[str, Any]:
    state = load_apps(apps_file)
    cfg = (state.get("discord_webhook") or {}).get("config") or {}
    url = str(cfg.get("webhook_url") or "").strip()
    if not url:
        return {"ok": False, "action": "send_discord", "summary": "Discord webhook URL not configured"}
    try:
        r = requests.post(url, json={"content": message or "Hello from FCC Studio!"}, timeout=10)
        if r.status_code in (200, 204):
            return {"ok": True, "action": "send_discord", "summary": "Message posted to Discord"}
        return {"ok": False, "action": "send_discord", "summary": f"Discord HTTP {r.status_code}: {r.text[:120]}"}
    except Exception as exc:
        return {"ok": False, "action": "send_discord", "summary": str(exc)[:140]}


def _find_blender_exe(apps_file: Path) -> str | None:
    import shutil as _shutil

    state = load_apps(apps_file)
    custom = str(((state.get("blender") or {}).get("config") or {}).get("blender_path") or "").strip().strip('"')
    if custom:
        cp = Path(custom)
        if cp.is_file() and cp.name.lower().startswith("blender") and cp.suffix.lower() == ".exe":
            return str(cp)
        if cp.is_dir():
            cand = cp / "blender.exe"
            if cand.exists():
                return str(cand)
    found = _shutil.which("blender")
    if found:
        return found
    search_roots = [
        Path("D:/"),
        Path(r"C:\Program Files\Blender Foundation"),
        Path(r"C:\Program Files (x86)\Blender Foundation"),
        Path(r"D:\Program Files\Blender Foundation"),
    ]
    for root in search_roots:
        if not root.exists():
            continue
        pattern = "Blender*/blender.exe" if root == Path("D:/") else "**/blender.exe"
        for exe in sorted(root.glob(pattern), reverse=True):
            return str(exe)
    return None


def test_app(apps_file: Path, app_id: str) -> dict[str, Any]:
    meta = APP_MAP.get(app_id)
    if not meta:
        return {"ok": False, "error": "Unknown app"}
    if app_id == "blender":
        exe = _find_blender_exe(apps_file)
        if not exe:
            return {"ok": False, "summary": "Blender not installed. Download free from blender.org or set blender.exe path."}
        return {"ok": True, "summary": f"Blender detected: {exe}"}
    if meta["category"] == "local":
        return open_app(app_id)
    if app_id == "telegram_bot":
        return send_telegram_message(apps_file, "FCC Studio connected successfully!")
    if app_id == "discord_webhook":
        return send_discord_message(apps_file, "FCC Studio connected successfully!")
    if app_id == "github":
        state = load_apps(apps_file)
        token = str(((state.get("github") or {}).get("config") or {}).get("token") or "").strip()
        if not token:
            return {"ok": False, "summary": "GitHub token missing"}
        try:
            r = requests.get(
                "https://api.github.com/user",
                headers={"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json"},
                timeout=10,
            )
            if r.status_code == 200:
                login = r.json().get("login", "user")
                return {"ok": True, "summary": f"Connected as GitHub user: {login}"}
            return {"ok": False, "summary": f"GitHub HTTP {r.status_code}"}
        except Exception as exc:
            return {"ok": False, "summary": str(exc)[:140]}
    if app_id == "custom_webhook":
        state = load_apps(apps_file)
        url = str(((state.get("custom_webhook") or {}).get("config") or {}).get("webhook_url") or "").strip()
        if not url:
            return {"ok": False, "summary": "Webhook URL missing"}
        try:
            r = requests.post(url, json={"event": "fcc_studio_test", "message": "Hello from FCC Studio!"}, timeout=10)
            return {"ok": 200 <= r.status_code < 300, "summary": f"Webhook responded HTTP {r.status_code}"}
        except Exception as exc:
            return {"ok": False, "summary": str(exc)[:140]}
    return {"ok": False, "summary": "Unsupported test"}


def find_blender_exe(apps_file: Path) -> str | None:
    return _find_blender_exe(apps_file)


def get_enabled_apps_prompt(apps_file: Path) -> str:
    state = load_apps(apps_file)
    enabled = []
    blender_exe = _find_blender_exe(apps_file)
    for meta in APPS_CATALOG:
        st = state.get(meta["id"], {})
        if st.get("enabled"):
            extra = ""
            if meta["id"] == "blender":
                if blender_exe:
                    extra = f" | executable: {blender_exe} | CAN BE SCRIPTED DIRECTLY with run_blender_script (bpy Python)!"
                else:
                    extra = " | executable: NOT FOUND on disk"
            enabled.append(f"- {meta['name']} (id: {meta['id']}, type: {meta['category']}{extra})")
    if not enabled:
        return "Connected apps: none currently enabled."
    return "Connected apps available to use:\n" + "\n".join(enabled)
