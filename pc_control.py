"""FCC Studio — Safe Windows PC Control & Action Execution Engine (stdlib + PIL + psutil)."""

from __future__ import annotations

import ctypes
import os
import re
import subprocess
import time
import uuid
import webbrowser
from pathlib import Path
from typing import Any

import psutil
from PIL import ImageGrab

# Map friendly names -> Windows launch targets
APP_ALIASES: dict[str, str] = {
    "chrome": "chrome",
    "google chrome": "chrome",
    "edge": "msedge",
    "microsoft edge": "msedge",
    "notepad": "notepad",
    "calc": "calc",
    "calculator": "calc",
    "explorer": "explorer",
    "file explorer": "explorer",
    "files": "explorer",
    "paint": "mspaint",
    "cmd": "cmd",
    "command prompt": "cmd",
    "powershell": "powershell",
    "terminal": "wt",
    "windows terminal": "wt",
    "vscode": "code",
    "vs code": "code",
    "visual studio code": "code",
    "task manager": "taskmgr",
    "taskmgr": "taskmgr",
    "settings": "ms-settings:",
    "spotify": "spotify:",
    "discord": "discord:",
    "telegram": "tg:",
    "snipping tool": "snippingtool",
    "word": "winword",
    "excel": "excel",
    "powerpoint": "powerpnt",
}

# Dangerous command patterns that are ALWAYS blocked for PC safety
BLOCKED_PATTERNS = [
    r"\bformat\s+[a-z]:",
    r"\bdiskpart\b",
    r"\bbcdedit\b",
    r"\brm\s+-rf\s+(/|[a-z]:)",
    r"\bdel\s+/s\s+/q\s+[a-z]:\\",
    r"\brd\s+/s\s+/q\s+[a-z]:\\",
    r"\bremove-item\s+.*-recurse.*-force\s+[a-z]:\\",
    r"\breg\s+delete\s+hklm",
    r"\bcipher\s+/w:",
]

_ACTUAL_DESKTOP = Path(r"D:\Desktop") if Path(r"D:\Desktop").exists() else (Path.home() / "Desktop")

SHORTCUT_FOLDERS: dict[str, Path] = {
    "desktop": _ACTUAL_DESKTOP,
    "downloads": Path.home() / "Downloads",
    "documents": Path.home() / "Documents",
    "pictures": Path.home() / "Pictures",
    "videos": Path.home() / "Videos",
    "music": Path.home() / "Music",
    "home": Path.home(),
}


def _resolve_path(raw: str) -> Path:
    r = (raw or "").strip().strip('"').strip("'")
    low = r.lower()
    if low in SHORTCUT_FOLDERS:
        return SHORTCUT_FOLDERS[low]
    for key, folder in SHORTCUT_FOLDERS.items():
        if low.startswith(key + "\\") or low.startswith(key + "/"):
            return folder / r[len(key) + 1 :]
    if low == "d:\\desktop":
        return Path(r"D:\Desktop")
    return Path(os.path.expandvars(os.path.expanduser(r)))


def _is_command_blocked(cmd: str) -> str | None:
    low = (cmd or "").lower()
    for pat in BLOCKED_PATTERNS:
        if re.search(pat, low):
            return f"Blocked unsafe command pattern: {pat}"
    return None


def get_system_status() -> dict[str, Any]:
    cpu = psutil.cpu_percent(interval=0.25)
    vm = psutil.virtual_memory()
    disk_path = "C:\\"
    du = psutil.disk_usage(disk_path)
    battery = None
    try:
        bat = psutil.sensors_battery()
        if bat:
            battery = {"percent": round(bat.percent, 1), "pluggedIn": bool(bat.power_plugged)}
    except Exception:
        pass
    uptime_s = int(time.time() - psutil.boot_time())
    hours, rem = divmod(uptime_s, 3600)
    mins, _ = divmod(rem, 60)
    return {
        "cpuPercent": cpu,
        "ramUsedGB": round(vm.used / (1024**3), 1),
        "ramTotalGB": round(vm.total / (1024**3), 1),
        "ramPercent": vm.percent,
        "diskFreeGB": round(du.free / (1024**3), 1),
        "diskTotalGB": round(du.total / (1024**3), 1),
        "diskPercent": du.percent,
        "battery": battery,
        "uptime": f"{hours}h {mins}m",
        "processes": len(psutil.pids()),
    }


def take_screenshot(output_dir: Path) -> dict[str, Any]:
    output_dir.mkdir(parents=True, exist_ok=True)
    fname = f"screenshot_{int(time.time())}_{uuid.uuid4().hex[:5]}.png"
    out_path = output_dir / fname
    img = ImageGrab.grab(all_screens=False)
    img.save(out_path, format="PNG")
    return {
        "ok": True,
        "action": "screenshot",
        "summary": f"Screenshot captured ({img.width}×{img.height})",
        "url": f"/outputs/{fname}",
        "name": fname,
        "width": img.width,
        "height": img.height,
    }


def open_app(name_or_path: str) -> dict[str, Any]:
    raw = (name_or_path or "").strip()
    if not raw:
        return {"ok": False, "action": "open_app", "summary": "No app name provided"}
    target = APP_ALIASES.get(raw.lower(), raw)
    try:
        if target.endswith(":"):
            os.startfile(target)  # type: ignore[attr-defined]
        else:
            subprocess.Popen(
                ["cmd", "/c", "start", "", target],
                shell=False,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        return {"ok": True, "action": "open_app", "summary": f"Opened app: {raw}"}
    except Exception as exc:
        return {"ok": False, "action": "open_app", "summary": f"Could not open {raw}: {exc}"}


def open_url(url: str) -> dict[str, Any]:
    u = (url or "").strip()
    if not u:
        return {"ok": False, "action": "open_url", "summary": "Empty URL"}
    if not re.match(r"^https?://", u, re.IGNORECASE):
        u = "https://" + u
    try:
        webbrowser.open(u)
        return {"ok": True, "action": "open_url", "summary": f"Opened URL: {u}"}
    except Exception as exc:
        return {"ok": False, "action": "open_url", "summary": f"Failed to open URL: {exc}"}


def list_directory(raw_path: str) -> dict[str, Any]:
    p = _resolve_path(raw_path or "desktop")
    if not p.exists():
        # Fallback for D:\Desktop on Windows moved Desktop
        if (raw_path or "").lower() == "desktop" and Path(r"D:\Desktop").exists():
            p = Path(r"D:\Desktop")
        else:
            return {"ok": False, "action": "list_dir", "summary": f"Path not found: {p}"}
    try:
        entries = []
        for item in sorted(p.iterdir(), key=lambda x: (not x.is_dir(), x.name.lower()))[:60]:
            entries.append(
                {
                    "name": item.name,
                    "isDir": item.is_dir(),
                    "size": item.stat().st_size if item.is_file() else 0,
                }
            )
        return {
            "ok": True,
            "action": "list_dir",
            "summary": f"Listed {len(entries)} items in {p}",
            "path": str(p),
            "items": entries,
        }
    except Exception as exc:
        return {"ok": False, "action": "list_dir", "summary": f"Error listing {p}: {exc}"}


def create_text_file(raw_path: str, content: str) -> dict[str, Any]:
    p = _resolve_path(raw_path)
    try:
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content or "", encoding="utf-8")
        return {"ok": True, "action": "create_file", "summary": f"Created file: {p}", "path": str(p)}
    except Exception as exc:
        return {"ok": False, "action": "create_file", "summary": f"Failed to create file: {exc}"}


def read_text_file(raw_path: str) -> dict[str, Any]:
    p = _resolve_path(raw_path)
    if not p.exists() or not p.is_file():
        return {"ok": False, "action": "read_file", "summary": f"File not found: {p}"}
    try:
        text = p.read_text(encoding="utf-8", errors="ignore")[:6000]
        return {"ok": True, "action": "read_file", "summary": f"Read file: {p} ({len(text)} chars)", "content": text}
    except Exception as exc:
        return {"ok": False, "action": "read_file", "summary": f"Failed to read file: {exc}"}


def mouse_move_and_click(x: int, y: int, click: bool = True, button: str = "left") -> dict[str, Any]:
    try:
        user32 = ctypes.windll.user32
        user32.SetCursorPos(int(x), int(y))
        if click:
            time.sleep(0.05)
            if button == "right":
                user32.mouse_event(0x0008, 0, 0, 0, 0)  # RIGHTDOWN
                user32.mouse_event(0x0010, 0, 0, 0, 0)  # RIGHTUP
            else:
                user32.mouse_event(0x0002, 0, 0, 0, 0)  # LEFTDOWN
                user32.mouse_event(0x0004, 0, 0, 0, 0)  # LEFTUP
        return {
            "ok": True,
            "action": "mouse_click" if click else "mouse_move",
            "summary": f"{'Clicked' if click else 'Moved cursor to'} ({int(x)}, {int(y)}) [{button}]",
        }
    except Exception as exc:
        return {"ok": False, "action": "mouse_click", "summary": f"Mouse action failed: {exc}"}


def send_keys_or_text(text: str) -> dict[str, Any]:
    """Send text or Windows SendKeys sequence via PowerShell WScript.Shell."""
    if not text:
        return {"ok": False, "action": "type_text", "summary": "Empty text"}
    escaped = text.replace("'", "''")
    ps = f"$ws = New-Object -ComObject WScript.Shell; $ws.SendKeys('{escaped}')"
    try:
        subprocess.run(
            ["powershell", "-NoProfile", "-Command", ps],
            timeout=10,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        return {"ok": True, "action": "type_text", "summary": f"Typed keys: {text[:40]}"}
    except Exception as exc:
        return {"ok": False, "action": "type_text", "summary": f"SendKeys failed: {exc}"}


def run_powershell_command(command: str, timeout: int = 15) -> dict[str, Any]:
    cmd = (command or "").strip()
    if not cmd:
        return {"ok": False, "action": "run_command", "summary": "Empty command"}
    blocked = _is_command_blocked(cmd)
    if blocked:
        return {"ok": False, "action": "run_command", "summary": blocked}
    try:
        proc = subprocess.run(
            ["powershell", "-NoProfile", "-Command", cmd],
            capture_output=True,
            text=True,
            timeout=timeout,
        )
        out = ((proc.stdout or "") + ("\n" + proc.stderr if proc.stderr else "")).strip()[:3000]
        return {
            "ok": proc.returncode == 0,
            "action": "run_command",
            "summary": f"Command exited ({proc.returncode}): {cmd[:60]}",
            "output": out,
        }
    except subprocess.TimeoutExpired:
        return {"ok": False, "action": "run_command", "summary": f"Command timed out ({timeout}s): {cmd[:60]}"}
    except Exception as exc:
        return {"ok": False, "action": "run_command", "summary": f"Command failed: {exc}"}


def test_website(url: str) -> dict[str, Any]:
    import requests as _req

    u = (url or "").strip()
    if not u:
        return {"ok": False, "action": "test_website", "summary": "No URL provided"}
    if not re.match(r"^https?://", u, re.IGNORECASE):
        u = "https://" + u
    t0 = time.perf_counter()
    try:
        r = _req.get(u, timeout=10, headers={"User-Agent": "FCCStudio/2.0"})
        ms = round((time.perf_counter() - t0) * 1000, 1)
        m = re.search(r"<title[^>]*>(.*?)</title>", r.text, re.IGNORECASE | re.DOTALL)
        title = re.sub(r"\s+", " ", m.group(1)).strip()[:80] if m else "(no title)"
        return {
            "ok": r.status_code < 400,
            "action": "test_website",
            "summary": f"{u} → HTTP {r.status_code} · {ms}ms · Title: {title}",
            "status": r.status_code,
            "latencyMs": ms,
            "title": title,
        }
    except Exception as exc:
        return {"ok": False, "action": "test_website", "summary": f"Failed to reach {u}: {str(exc)[:120]}"}


def install_software(package: str) -> dict[str, Any]:
    pkg = (package or "").strip()
    if not pkg:
        return {"ok": False, "action": "install_software", "summary": "No package name provided"}
    if not re.match(r"^[a-zA-Z0-9._\-\s]+$", pkg):
        return {"ok": False, "action": "install_software", "summary": "Invalid package name"}
    try:
        proc = subprocess.run(
            ["winget", "install", "--id", pkg, "-e", "--accept-package-agreements", "--accept-source-agreements", "--silent"],
            capture_output=True,
            text=True,
            timeout=90,
        )
        out = ((proc.stdout or "") + "\n" + (proc.stderr or "")).strip()
        if proc.returncode != 0:
            # Retry by name query if exact --id wasn't found
            proc2 = subprocess.run(
                ["winget", "install", pkg, "--accept-package-agreements", "--accept-source-agreements", "--silent"],
                capture_output=True,
                text=True,
                timeout=90,
            )
            out = ((proc2.stdout or "") + "\n" + (proc2.stderr or "")).strip()
            ok = proc2.returncode == 0
        else:
            ok = True
        return {
            "ok": ok,
            "action": "install_software",
            "summary": f"{'Installed' if ok else 'Install check needed for'} {pkg}",
            "output": out[:1500],
        }
    except Exception as exc:
        return {"ok": False, "action": "install_software", "summary": f"winget error: {str(exc)[:140]}"}


def create_folder(raw_path: str) -> dict[str, Any]:
    p = _resolve_path(raw_path)
    try:
        p.mkdir(parents=True, exist_ok=True)
        return {"ok": True, "action": "create_folder", "summary": f"Created folder: {p}", "path": str(p)}
    except Exception as exc:
        return {"ok": False, "action": "create_folder", "summary": f"Failed to create folder: {exc}"}


def edit_text_file(raw_path: str, old_text: str, new_text: str) -> dict[str, Any]:
    p = _resolve_path(raw_path)
    if not p.exists() or not p.is_file():
        return {"ok": False, "action": "edit_file", "summary": f"File not found: {p}"}
    try:
        content = p.read_text(encoding="utf-8", errors="ignore")
        if old_text and old_text in content:
            updated = content.replace(old_text, new_text)
        else:
            updated = content + ("\n" if content and not content.endswith("\n") else "") + new_text
        p.write_text(updated, encoding="utf-8")
        return {"ok": True, "action": "edit_file", "summary": f"Updated file: {p}", "path": str(p)}
    except Exception as exc:
        return {"ok": False, "action": "edit_file", "summary": f"Failed to edit file: {exc}"}


def move_path(src_raw: str, dst_raw: str) -> dict[str, Any]:
    import shutil as _shutil

    src = _resolve_path(src_raw)
    dst = _resolve_path(dst_raw)
    if not src.exists():
        return {"ok": False, "action": "move_path", "summary": f"Source not found: {src}"}
    try:
        dst.parent.mkdir(parents=True, exist_ok=True)
        final_dst = _shutil.move(str(src), str(dst))
        return {"ok": True, "action": "move_path", "summary": f"Moved {src.name} → {final_dst}", "path": str(final_dst)}
    except Exception as exc:
        return {"ok": False, "action": "move_path", "summary": f"Failed to move: {exc}"}


def delete_path_safe(raw_path: str) -> dict[str, Any]:
    import shutil as _shutil

    p = _resolve_path(raw_path)
    resolved = str(p.resolve()).lower()
    # Block root drives and Windows system directories
    if len(resolved) <= 3 or resolved.startswith("c:\\windows") or resolved.startswith("c:\\program files"):
        return {"ok": False, "action": "delete_path", "summary": f"Blocked deleting protected path: {p}"}
    if not p.exists():
        return {"ok": False, "action": "delete_path", "summary": f"Path not found: {p}"}
    try:
        if p.is_dir():
            _shutil.rmtree(p)
        else:
            p.unlink()
        return {"ok": True, "action": "delete_path", "summary": f"Deleted: {p}"}
    except Exception as exc:
        return {"ok": False, "action": "delete_path", "summary": f"Failed to delete: {exc}"}


def execute_action(action: dict[str, Any], output_dir: Path, apps_ctx: Any = None) -> dict[str, Any]:
    """Execute one structured action dict generated by the AI Agent or user."""
    kind = str(action.get("type") or action.get("action") or "").lower().strip()
    if kind == "open_app":
        return open_app(str(action.get("app") or action.get("name") or action.get("target") or ""))
    if kind == "open_url":
        return open_url(str(action.get("url") or action.get("target") or ""))
    if kind == "test_website":
        return test_website(str(action.get("url") or action.get("target") or ""))
    if kind == "install_software":
        return install_software(str(action.get("package") or action.get("name") or action.get("app") or ""))
    if kind == "create_folder":
        return create_folder(str(action.get("path") or ""))
    if kind == "edit_file":
        return edit_text_file(str(action.get("path") or ""), str(action.get("old_text") or ""), str(action.get("new_text") or action.get("content") or ""))
    if kind == "move_path":
        return move_path(str(action.get("src") or action.get("from") or ""), str(action.get("dst") or action.get("to") or ""))
    if kind == "delete_path":
        return delete_path_safe(str(action.get("path") or ""))
    if kind == "screenshot":
        return take_screenshot(output_dir)
    if kind == "system_status":
        st = get_system_status()
        return {"ok": True, "action": "system_status", "summary": f"CPU {st['cpuPercent']}% · RAM {st['ramUsedGB']}/{st['ramTotalGB']}GB · Disk free {st['diskFreeGB']}GB", "data": st}
    if kind == "list_dir":
        return list_directory(str(action.get("path") or "desktop"))
    if kind == "create_file":
        return create_text_file(str(action.get("path") or ""), str(action.get("content") or ""))
    if kind == "read_file":
        return read_text_file(str(action.get("path") or ""))
    if kind == "mouse_click":
        return mouse_move_and_click(int(action.get("x", 0)), int(action.get("y", 0)), click=True, button=str(action.get("button", "left")))
    if kind == "mouse_move":
        return mouse_move_and_click(int(action.get("x", 0)), int(action.get("y", 0)), click=False)
    if kind in ("type_text", "press_keys"):
        return send_keys_or_text(str(action.get("text") or action.get("keys") or ""))
    if kind == "run_command":
        return run_powershell_command(str(action.get("command") or action.get("cmd") or ""))
    if kind == "send_telegram" and apps_ctx:
        return apps_ctx["send_telegram"](str(action.get("message") or ""))
    if kind == "send_discord" and apps_ctx:
        return apps_ctx["send_discord"](str(action.get("message") or ""))
    return {"ok": False, "action": kind or "unknown", "summary": f"Unknown action type: {kind}"}


AGENT_SYSTEM_PROMPT = """You are FCC Studio PC Agent — an intelligent Windows automation assistant that executes user orders directly on their PC.
Respond ONLY with a valid JSON object (no markdown fences, no extra prose) using this exact schema:
{
  "reply": "Friendly concise reply explaining what you are doing on the PC (in the user's language, e.g. Hinglish or English).",
  "actions": [
    { "type": "...", ... }
  ]
}

Available action types:
- {"type": "open_app", "app": "chrome|edge|notepad|calculator|explorer|vscode|powershell|cmd|paint|task manager|settings|spotify|discord|telegram"}
- {"type": "open_url", "url": "https://..."}
- {"type": "test_website", "url": "https://..."} (checks HTTP status, latency, and page title)
- {"type": "install_software", "package": "vlc|7zip|Git.Git|..."} (installs via Windows winget)
- {"type": "screenshot"}
- {"type": "system_status"}
- {"type": "list_dir", "path": "desktop|downloads|documents|C:\\path"}
- {"type": "create_folder", "path": "desktop\\MyFolder"} (creates folder & parents)
- {"type": "create_file", "path": "desktop\\note.txt", "content": "..."}
- {"type": "edit_file", "path": "desktop\\note.txt", "old_text": "old", "new_text": "new"} (replaces or appends)
- {"type": "read_file", "path": "desktop\\note.txt"}
- {"type": "move_path", "src": "desktop\\a.txt", "dst": "documents\\a.txt"} (move / rename / change location)
- {"type": "delete_path", "path": "desktop\\old.txt"} (only when user explicitly asks to delete)
- {"type": "type_text", "text": "Hello"}
- {"type": "mouse_click", "x": 500, "y": 400, "button": "left|right"}
- {"type": "run_command", "command": "safe PowerShell command"}
- {"type": "send_telegram", "message": "..."} (only if Telegram app is connected)
- {"type": "send_discord", "message": "..."} (only if Discord webhook is connected)

Rules:
- Only include actions strictly needed to fulfill the user's order.
- If the user is just asking a question and no PC action is needed, return "actions": [].
- Never run destructive commands (disk format, deleting system files, wiping drives).
"""
