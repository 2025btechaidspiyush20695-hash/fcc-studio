"""FCC Studio — Built-in & AI-Generated Custom Skills Manager."""

from __future__ import annotations

import json
import re
import threading
import time
from pathlib import Path
from typing import Any

import requests

from providers import chat_completion

_LOCK = threading.Lock()

BUILTIN_SKILLS: list[dict[str, Any]] = [
    {
        "slug": "pc-assistant",
        "name": "PC Control Assistant",
        "icon": "🖥️",
        "builtin": True,
        "enabled": True,
        "description": "Control your Windows PC with natural language orders: open apps, capture screenshots, check CPU/RAM, browse folders & create files.",
        "triggers": ["open", "screenshot", "cpu", "ram", "folder", "kholo"],
        "system_prompt": "When the user gives a PC task order, break it down into safe, minimal Windows actions and confirm clearly after completing.",
        "steps": ["Understand the user's Windows order", "Pick the safest action (open_app, screenshot, list_dir, create_file)", "Execute and report the result clearly"],
        "examples": ["Chrome kholo aur YouTube open karo", "Mere PC ka screenshot lo", "CPU aur RAM status batao"],
    },
    {
        "slug": "youtube-script-writer",
        "name": "YouTube & Shorts Script Writer",
        "icon": "🎬",
        "builtin": True,
        "enabled": True,
        "description": "Writes high-retention hooks, crisp storytelling beats, B-roll cues, and CTAs for YouTube videos and 9:16 Reels/Shorts.",
        "triggers": ["script", "reel", "shorts", "youtube", "hook"],
        "system_prompt": "You are a viral short-form scriptwriter. Start with a curiosity hook in the first 2 seconds, keep sentences punchy, include visual/B-roll cues, and finish with a crisp CTA.",
        "steps": ["Write a 3-second scroll-stopping hook", "Draft 3–4 tight storytelling beats with visual cues", "Add caption highlights and a strong CTA"],
        "examples": ["AI tools par 30 sec YouTube Short script likho", "Tech reel ke liye 3 viral hooks do"],
    },
    {
        "slug": "social-media-designer",
        "name": "Visual & Poster Art Director",
        "icon": "🎨",
        "builtin": True,
        "enabled": True,
        "description": "Crafts striking color palettes, typography hierarchies, and prompts for posters, thumbnails, and animated video reels.",
        "triggers": ["poster", "thumbnail", "design", "palette", "banner"],
        "system_prompt": "You think like a senior art director. Suggest high-contrast palettes, clean 2–5 word headlines, and balanced visual composition.",
        "steps": ["Define mood and color palette", "Craft bold headline + short subtitle", "Output ready-to-render visual prompt"],
        "examples": ["Launch poster ke liye neon palette aur headline do", "YouTube thumbnail concept banao"],
    },
    {
        "slug": "code-reviewer",
        "name": "Senior Code Reviewer",
        "icon": "🧩",
        "builtin": True,
        "enabled": False,
        "description": "Reviews code for bugs, security risks, performance bottlenecks, and clean structure with concise fix snippets.",
        "triggers": ["review", "bug", "debug", "optimize", "refactor"],
        "system_prompt": "Review code like a pragmatic senior engineer. Prioritize real bugs and security issues first, then readability and performance.",
        "steps": ["Identify bugs/security issues", "Point to exact lines & impact", "Provide minimal, copy-paste fix"],
        "examples": ["Is Python function ko review aur optimize karo", "Bug dhoondho is JS code mein"],
    },
    {
        "slug": "file-organizer",
        "name": "Smart File Organizer",
        "icon": "📂",
        "builtin": True,
        "enabled": False,
        "description": "Plans how to cleanly sort messy Downloads or Desktop folders by file type, project, or date before moving anything.",
        "triggers": ["organize", "sort", "clean", "downloads", "desktop"],
        "system_prompt": "Always inspect files first and propose a clear folder structure before moving or renaming anything.",
        "steps": ["List files in target folder", "Group by Images, Videos, Docs, Code, Installers", "Present clean plan before acting"],
        "examples": ["Mere Downloads folder ko sort karne ka plan banao"],
    },
    {
        "slug": "research-summarizer",
        "name": "Research & Notes Summarizer",
        "icon": "📚",
        "builtin": True,
        "enabled": True,
        "description": "Turns long articles, PDFs, or topics into crisp bullet summaries, key takeaways, and action items.",
        "triggers": ["summarize", "summary", "explain", "notes", "tl;dr"],
        "system_prompt": "Summarize concisely with bold key points, plain language, and actionable takeaways.",
        "steps": ["Extract core thesis", "List 3–5 key insights", "Add clear next actions"],
        "examples": ["Is topic ko 5 bullet points mein samjhao"],
    },
]


def slugify(name: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", (name or "").lower()).strip("-")
    return s[:48] or f"skill-{int(time.time())}"


def ensure_builtin_skills(skills_dir: Path) -> None:
    skills_dir.mkdir(parents=True, exist_ok=True)
    for sk in BUILTIN_SKILLS:
        fp = skills_dir / f"{sk['slug']}.json"
        if not fp.exists():
            fp.write_text(json.dumps(sk, ensure_ascii=False, indent=2), encoding="utf-8")


def list_skills(skills_dir: Path) -> list[dict[str, Any]]:
    with _LOCK:
        ensure_builtin_skills(skills_dir)
        out: list[dict[str, Any]] = []
        for fp in sorted(skills_dir.glob("*.json")):
            try:
                data = json.loads(fp.read_text(encoding="utf-8"))
                if isinstance(data, dict) and data.get("slug"):
                    out.append(data)
            except Exception:
                continue
        out.sort(key=lambda x: (0 if x.get("builtin") else 1, x.get("name", "").lower()))
        return out


def save_skill(skills_dir: Path, skill: dict[str, Any]) -> dict[str, Any]:
    with _LOCK:
        skills_dir.mkdir(parents=True, exist_ok=True)
        slug = slugify(skill.get("slug") or skill.get("name") or "custom-skill")
        skill["slug"] = slug
        fp = skills_dir / f"{slug}.json"
        fp.write_text(json.dumps(skill, ensure_ascii=False, indent=2), encoding="utf-8")
        return skill


def toggle_skill(skills_dir: Path, slug: str, enabled: bool) -> dict[str, Any] | None:
    with _LOCK:
        fp = skills_dir / f"{slugify(slug)}.json"
        if not fp.exists():
            return None
        data = json.loads(fp.read_text(encoding="utf-8"))
        data["enabled"] = bool(enabled)
        fp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        return data


def delete_skill(skills_dir: Path, slug: str) -> bool:
    with _LOCK:
        fp = skills_dir / f"{slugify(slug)}.json"
        if fp.exists():
            fp.unlink()
            return True
        return False


def _extract_json(raw: str) -> dict[str, Any] | None:
    raw = (raw or "").strip()
    m = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", raw, re.DOTALL)
    if m:
        try:
            return json.loads(m.group(1))
        except Exception:
            pass
    s, e = raw.find("{"), raw.rfind("}")
    if s != -1 and e != -1 and e > s:
        try:
            return json.loads(raw[s : e + 1])
        except Exception:
            pass
    return None


def generate_skill_with_llm(
    cfg: dict[str, Any],
    skills_dir: Path,
    name: str,
    description: str,
    model: str = "",
) -> dict[str, Any]:
    """Auto-build a full structured skill from just Name + Description using the active LLM."""
    sys_prompt = (
        "You are a skill designer for an AI assistant. Given a skill name and short description, "
        "generate ONLY a valid JSON object (no markdown, no extra prose):\n"
        "{\n"
        '  "name": "Clean Title",\n'
        '  "icon": "single relevant emoji",\n'
        '  "description": "Crisp 1-sentence description",\n'
        '  "triggers": ["4-6 lowercase trigger keywords"],\n'
        '  "system_prompt": "Detailed actionable instruction for the AI when this skill is active (2-4 sentences).",\n'
        '  "steps": ["3-5 clear step-by-step execution guidelines"],\n'
        '  "examples": ["2-3 realistic example prompts a user can click"]\n'
        "}"
    )
    res = chat_completion(
        cfg=cfg,
        requested_model=model,
        messages=[{"role": "user", "content": f"Skill Name: {name}\nDescription: {description}"}],
        system=sys_prompt,
        max_tokens=900,
        timeout=45,
    )
    parsed = _extract_json(res.get("text", "")) if res.get("ok") else None
    skill = {
        "slug": slugify(name),
        "name": (parsed or {}).get("name") or name.strip(),
        "icon": (parsed or {}).get("icon") or "✨",
        "builtin": False,
        "enabled": True,
        "description": (parsed or {}).get("description") or description.strip(),
        "triggers": (parsed or {}).get("triggers") or [w.lower() for w in name.split()[:4]],
        "system_prompt": (parsed or {}).get("system_prompt") or f"Act as a specialist for {name}: {description}",
        "steps": (parsed or {}).get("steps") or ["Understand user goal", "Apply domain best practices", "Deliver concise result"],
        "examples": (parsed or {}).get("examples") or [f"Use {name} to help me with a task"],
        "createdAt": int(time.time() * 1000),
    }
    return save_skill(skills_dir, skill)


def detect_create_skill_intent(text: str) -> tuple[str, str] | None:
    """Detect chat prompts asking to create a new skill (English or Hinglish)."""
    t = (text or "").strip()
    low = t.lower()
    # Explicit slash command: /create-skill Name | Description
    if low.startswith("/create-skill"):
        rest = t[len("/create-skill") :].strip()
        if "|" in rest:
            n, d = rest.split("|", 1)
            return n.strip(), d.strip()
        if ":" in rest:
            n, d = rest.split(":", 1)
            return n.strip(), d.strip()
        return rest[:40] or "Custom Skill", rest

    # Natural Hinglish/English intent
    patterns = [
        r"(?:new\s+skill|nayi\s+skill|naya\s+skill|skill)\s+(?:banao|create\s+karo|create|make|add\s+karo)[:\-\s]+(.+)",
        r"(?:create|make|build)\s+(?:a\s+)?(?:new\s+)?skill\s+(?:called|named|for)?\s*[:\-\s]*(.+)",
    ]
    for pat in patterns:
        m = re.search(pat, t, re.IGNORECASE)
        if m:
            body = m.group(1).strip()
            # Try to split "Name - Description" or "Name jisme Description"
            for sep in ("|", " jisme ", " jo ", " where ", " that ", " - ", ": "):
                if sep in body.lower():
                    idx = body.lower().find(sep)
                    name = body[:idx].strip(" \"'")[:48]
                    desc = body[idx + len(sep) :].strip(" \"'")
                    if name and desc:
                        return name, desc
            words = body.split()
            name = " ".join(words[:3]).strip(" \"'")
            return name or "Custom Skill", body
    return None


def fetch_github_skill_source(github_url: str) -> tuple[bool, str, str]:
    """Fetch SKILL.md or README.md from a GitHub repo/blob/raw URL. Returns (ok, repo_name, text)."""
    u = (github_url or "").strip()
    if not u:
        return False, "", "Empty GitHub URL"

    # Direct raw URL
    if "raw.githubusercontent.com" in u:
        try:
            r = requests.get(u, timeout=12, headers={"User-Agent": "FCCStudio/2.0"})
            if r.status_code == 200 and r.text.strip():
                name = Path(u.split("?")[0]).stem
                return True, name, r.text[:14000]
            return False, "", f"Raw URL returned HTTP {r.status_code}"
        except Exception as exc:
            return False, "", str(exc)[:140]

    # Direct blob URL -> convert to raw
    blob_m = re.match(r"https?://github\.com/([^/]+)/([^/]+)/blob/([^/]+)/(.+)", u)
    if blob_m:
        owner, repo, branch, path = blob_m.groups()
        raw_url = f"https://raw.githubusercontent.com/{owner}/{repo}/{branch}/{path}"
        try:
            r = requests.get(raw_url, timeout=12, headers={"User-Agent": "FCCStudio/2.0"})
            if r.status_code == 200 and r.text.strip():
                return True, repo, r.text[:14000]
        except Exception:
            pass

    # Repo root URL -> try SKILL.md then README.md across main/master
    repo_m = re.match(r"https?://github\.com/([^/]+)/([^/#?]+)", u)
    if not repo_m:
        return False, "", "Please paste a valid https://github.com/owner/repo URL"
    owner, repo = repo_m.group(1), repo_m.group(2).removesuffix(".git")
    candidates = [
        f"https://raw.githubusercontent.com/{owner}/{repo}/main/SKILL.md",
        f"https://raw.githubusercontent.com/{owner}/{repo}/master/SKILL.md",
        f"https://raw.githubusercontent.com/{owner}/{repo}/main/README.md",
        f"https://raw.githubusercontent.com/{owner}/{repo}/master/README.md",
    ]
    for raw_url in candidates:
        try:
            r = requests.get(raw_url, timeout=10, headers={"User-Agent": "FCCStudio/2.0"})
            if r.status_code == 200 and len(r.text.strip()) > 40:
                return True, repo, r.text[:14000]
        except Exception:
            continue
    return False, repo, f"Could not find SKILL.md or README.md in {owner}/{repo}"


def import_skill_from_github(
    cfg: dict[str, Any],
    skills_dir: Path,
    github_url: str,
    model: str = "",
) -> tuple[bool, dict[str, Any] | None, str]:
    """Fetch a GitHub repo's SKILL.md/README.md, distill it into an FCC Studio skill, and save it."""
    ok, repo_name, source_text = fetch_github_skill_source(github_url)
    if not ok:
        return False, None, source_text

    sys_prompt = (
        "You convert a GitHub repository's SKILL.md or README.md into a compact, reusable AI skill JSON. "
        "Use the ACTUAL repository name and purpose — NEVER copy example text. "
        "Return ONLY a valid JSON object (no markdown fences, no prose) with keys: "
        "name (short title), icon (one real emoji character like 📦 or ⚡), "
        "description (1 crisp sentence summarizing what this repo does), "
        "triggers (array of 4-6 lowercase keywords), "
        "system_prompt (2-4 actionable sentences capturing the repo workflows), "
        "steps (array of 3-5 concrete steps), "
        "examples (array of 2-3 realistic user prompts)."
    )
    res = chat_completion(
        cfg=cfg,
        requested_model=model,
        messages=[{"role": "user", "content": f"Repo: {repo_name}\nURL: {github_url}\n\nContent:\n{source_text[:10000]}"}],
        system=sys_prompt,
        max_tokens=1000,
        timeout=50,
    )
    parsed = _extract_json(res.get("text", "")) if res.get("ok") else None
    raw_name = str((parsed or {}).get("name") or "").strip()
    if not raw_name or raw_name.lower() in ("clean skill name", "skill name"):
        raw_name = repo_name.replace("-", " ").title()
    raw_icon = str((parsed or {}).get("icon") or "").strip()
    if not raw_icon or len(raw_icon) > 4 or "emoji" in raw_icon.lower():
        raw_icon = "📦"
    skill = {
        "slug": slugify(raw_name),
        "name": raw_name,
        "icon": raw_icon,
        "builtin": False,
        "enabled": True,
        "source_url": github_url.strip(),
        "description": (parsed or {}).get("description") or f"Imported from GitHub repository {repo_name}",
        "triggers": (parsed or {}).get("triggers") or [repo_name.lower(), "github", "skill"],
        "system_prompt": (parsed or {}).get("system_prompt") or f"Follow the workflow and guidance from {repo_name}:\n{source_text[:600]}",
        "steps": (parsed or {}).get("steps") or ["Read user request", f"Apply {repo_name} workflow", "Deliver clean output"],
        "examples": (parsed or {}).get("examples") or [f"Use {repo_name} skill on my task"],
        "createdAt": int(time.time() * 1000),
    }
    saved = save_skill(skills_dir, skill)
    return True, saved, ""


def detect_github_skill_url(text: str) -> str | None:
    """If a user shares a GitHub URL and mentions skill/save/import/banao, return the URL."""
    t = (text or "").strip()
    m = re.search(r"https?://(?:www\.)?(?:github\.com|raw\.githubusercontent\.com)/\S+", t, re.IGNORECASE)
    if not m:
        return None
    low = t.lower()
    if any(k in low for k in ("skill", "save", "import", "banao", "add", "install", "sikho")):
        return m.group(0).rstrip(".,);")
    return None


def get_active_skills_prompt(skills_dir: Path) -> str:
    active = [s for s in list_skills(skills_dir) if s.get("enabled")]
    if not active:
        return ""
    lines = ["Active Skills:"]
    for s in active[:8]:
        lines.append(f"- {s.get('name')}: {s.get('system_prompt', '')}")
    return "\n".join(lines)
