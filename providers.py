"""Standalone multi-provider AI gateway for FCC Studio (zero FCC dependency)."""

from __future__ import annotations

import json
import threading
import time
from pathlib import Path
from typing import Any

import requests

PROVIDER_CATALOG: list[dict[str, Any]] = [
    {
        "id": "nvidia_nim",
        "name": "NVIDIA NIM",
        "base_url": "https://integrate.api.nvidia.com/v1",
        "requires_key": True,
        "key_url": "https://build.nvidia.com/settings/api-keys",
        "category": "cloud",
        "default_models": [
            "nvidia/nemotron-3.5-super-vl-120b-a12b",
            "poolside/laguna-xs-2.1",
            "nvidia/nemotron-3.5-lightning-30b-a3b",
        ],
    },
    {
        "id": "groq",
        "name": "Groq (Ultra-Fast Free)",
        "base_url": "https://api.groq.com/openai/v1",
        "requires_key": True,
        "key_url": "https://console.groq.com/keys",
        "category": "cloud",
        "default_models": [
            "llama-3.3-70b-versatile",
            "llama-3.1-8b-instant",
        ],
    },
    {
        "id": "openrouter",
        "name": "OpenRouter (Free Tier)",
        "base_url": "https://openrouter.ai/api/v1",
        "requires_key": True,
        "key_url": "https://openrouter.ai/keys",
        "category": "cloud",
        "default_models": [
            "openrouter/free",
            "meta-llama/llama-3.3-70b-instruct:free",
        ],
    },
    {
        "id": "gemini",
        "name": "Google AI Studio (Gemini)",
        "base_url": "https://generativelanguage.googleapis.com/v1beta/openai",
        "requires_key": True,
        "key_url": "https://aistudio.google.com/apikey",
        "category": "cloud",
        "default_models": [
            "gemini-2.5-flash",
            "gemini-2.0-flash",
        ],
    },
    {
        "id": "cerebras",
        "name": "Cerebras Inference",
        "base_url": "https://api.cerebras.ai/v1",
        "requires_key": True,
        "key_url": "https://cloud.cerebras.ai/",
        "category": "cloud",
        "default_models": ["llama-3.3-70b"],
    },
    {
        "id": "sambanova",
        "name": "SambaNova",
        "base_url": "https://api.sambanova.ai/v1",
        "requires_key": True,
        "key_url": "https://cloud.sambanova.ai/apis",
        "category": "cloud",
        "default_models": ["Meta-Llama-3.3-70B-Instruct"],
    },
    {
        "id": "deepseek",
        "name": "DeepSeek",
        "base_url": "https://api.deepseek.com/v1",
        "requires_key": True,
        "key_url": "https://platform.deepseek.com/api_keys",
        "category": "cloud",
        "default_models": ["deepseek-chat", "deepseek-reasoner"],
    },
    {
        "id": "mistral",
        "name": "Mistral AI",
        "base_url": "https://api.mistral.ai/v1",
        "requires_key": True,
        "key_url": "https://console.mistral.ai/",
        "category": "cloud",
        "default_models": ["mistral-small-latest", "codestral-latest"],
    },
    {
        "id": "xai",
        "name": "xAI (Grok)",
        "base_url": "https://api.x.ai/v1",
        "requires_key": True,
        "key_url": "https://console.x.ai/",
        "category": "cloud",
        "default_models": ["grok-2-latest"],
    },
    {
        "id": "together",
        "name": "Together AI",
        "base_url": "https://api.together.xyz/v1",
        "requires_key": True,
        "key_url": "https://api.together.ai/settings/api-keys",
        "category": "cloud",
        "default_models": ["meta-llama/Llama-3.3-70B-Instruct-Turbo"],
    },
    {
        "id": "ollama",
        "name": "Ollama (100% Local Free)",
        "base_url": "http://127.0.0.1:11434/v1",
        "requires_key": False,
        "key_url": "https://ollama.com/",
        "category": "local",
        "default_models": ["llama3.1", "qwen2.5-coder"],
    },
    {
        "id": "lmstudio",
        "name": "LM Studio (Local)",
        "base_url": "http://127.0.0.1:1234/v1",
        "requires_key": False,
        "key_url": "https://lmstudio.ai/",
        "category": "local",
        "default_models": [],
    },
    {
        "id": "custom",
        "name": "Custom OpenAI Endpoint",
        "base_url": "",
        "requires_key": False,
        "key_url": "",
        "category": "custom",
        "default_models": [],
    },
]

PROVIDER_MAP = {p["id"]: p for p in PROVIDER_CATALOG}

_CONFIG_LOCK = threading.Lock()
_STATS_LOCK = threading.Lock()
_MODELS_CACHE: dict[str, tuple[float, list[str]]] = {}

STATS: dict[str, Any] = {
    "requests": 0,
    "successes": 0,
    "failures": 0,
    "fallbacksUsed": 0,
    "totalLatencyMs": 0.0,
    "lastModel": "",
    "lastProvider": "",
    "recent": [],
}


def record_stat(ok: bool, provider: str, model: str, latency_ms: float, used_fallback: bool = False, error: str = "") -> None:
    with _STATS_LOCK:
        STATS["requests"] += 1
        if ok:
            STATS["successes"] += 1
        else:
            STATS["failures"] += 1
        if used_fallback:
            STATS["fallbacksUsed"] += 1
        STATS["totalLatencyMs"] += latency_ms
        STATS["lastModel"] = model
        STATS["lastProvider"] = provider
        entry = {
            "ts": int(time.time() * 1000),
            "ok": ok,
            "provider": provider,
            "model": model,
            "latencyMs": round(latency_ms, 1),
            "fallback": used_fallback,
            "error": error[:140] if error else "",
        }
        STATS["recent"].insert(0, entry)
        STATS["recent"] = STATS["recent"][:20]


def get_stats_snapshot() -> dict[str, Any]:
    with _STATS_LOCK:
        avg = (STATS["totalLatencyMs"] / STATS["requests"]) if STATS["requests"] else 0.0
        return {
            "requests": STATS["requests"],
            "successes": STATS["successes"],
            "failures": STATS["failures"],
            "fallbacksUsed": STATS["fallbacksUsed"],
            "avgLatencyMs": round(avg, 1),
            "lastModel": STATS["lastModel"],
            "lastProvider": STATS["lastProvider"],
            "recent": list(STATS["recent"]),
        }


def default_config() -> dict[str, Any]:
    return {
        "providers": {
            p["id"]: {
                "enabled": p["id"] in ("nvidia_nim", "ollama"),
                "api_keys": [],
                "base_url": p["base_url"],
            }
            for p in PROVIDER_CATALOG
        },
        "routing": {
            "default_model": "nvidia_nim/nvidia/nemotron-3.5-super-vl-120b-a12b",
            "model_opus": "",
            "model_sonnet": "",
            "model_haiku": "nvidia_nim/poolside/laguna-xs-2.1",
            "reasoning_effort": "auto",
            "fallbacks": [],
        },
        "server": {
            "auth_enabled": False,
            "auth_token": "",
            "host": "127.0.0.1",
        },
    }


def _import_existing_fcc_env(cfg: dict[str, Any]) -> None:
    """If user already has ~/.fcc/.env, auto-import its NVIDIA key & model into standalone config."""
    env_p = Path.home() / ".fcc" / ".env"
    if not env_p.exists():
        return
    try:
        for line in env_p.read_text(encoding="utf-8", errors="ignore").splitlines():
            if line.startswith("NVIDIA_NIM_API_KEY="):
                key = line.split("=", 1)[1].strip()
                if key:
                    cfg["providers"]["nvidia_nim"]["api_keys"] = [key]
                    cfg["providers"]["nvidia_nim"]["enabled"] = True
            elif line.startswith("OPENROUTER_API_KEY="):
                key = line.split("=", 1)[1].strip()
                if key:
                    cfg["providers"]["openrouter"]["api_keys"] = [key]
                    cfg["providers"]["openrouter"]["enabled"] = True
            elif line.startswith("GROQ_API_KEY="):
                key = line.split("=", 1)[1].strip()
                if key:
                    cfg["providers"]["groq"]["api_keys"] = [key]
                    cfg["providers"]["groq"]["enabled"] = True
            elif line.startswith("GEMINI_API_KEY="):
                key = line.split("=", 1)[1].strip()
                if key:
                    cfg["providers"]["gemini"]["api_keys"] = [key]
                    cfg["providers"]["gemini"]["enabled"] = True
            elif line.startswith("MODEL="):
                m = line.split("=", 1)[1].strip()
                if m:
                    cfg["routing"]["default_model"] = m
            elif line.startswith("MODEL_HAIKU="):
                m = line.split("=", 1)[1].strip()
                if m:
                    cfg["routing"]["model_haiku"] = m
    except Exception:
        pass


def load_config(config_file: Path) -> dict[str, Any]:
    with _CONFIG_LOCK:
        cfg = default_config()
        if config_file.exists():
            try:
                saved = json.loads(config_file.read_text(encoding="utf-8"))
                if isinstance(saved, dict):
                    for pid, pdata in (saved.get("providers") or {}).items():
                        if not isinstance(pdata, dict):
                            continue
                        if pid in cfg["providers"]:
                            cfg["providers"][pid].update(pdata)
                        else:
                            # Preserve video/extra providers (e.g. fal, replicate)
                            cfg["providers"][pid] = dict(pdata)
                    if isinstance(saved.get("routing"), dict):
                        cfg["routing"].update(saved["routing"])
                    if isinstance(saved.get("server"), dict):
                        cfg["server"].update(saved["server"])
            except Exception:
                pass
        else:
            # First run: auto-import any existing FCC keys if present
            _import_existing_fcc_env(cfg)
            config_file.parent.mkdir(parents=True, exist_ok=True)
            config_file.write_text(json.dumps(cfg, indent=2), encoding="utf-8")
        return cfg


def save_config(config_file: Path, cfg: dict[str, Any]) -> None:
    with _CONFIG_LOCK:
        config_file.parent.mkdir(parents=True, exist_ok=True)
        config_file.write_text(json.dumps(cfg, indent=2), encoding="utf-8")
        _MODELS_CACHE.clear()


def masked_config(cfg: dict[str, Any]) -> dict[str, Any]:
    """Return config safe for sending to UI (masks raw API keys)."""
    out_providers: dict[str, Any] = {}
    for meta in PROVIDER_CATALOG:
        pid = meta["id"]
        pdata = cfg["providers"].get(pid, {})
        keys = [k for k in (pdata.get("api_keys") or []) if k]
        masked_keys = [
            (k[:6] + "…" + k[-4:]) if len(k) > 12 else "****"
            for k in keys
        ]
        out_providers[pid] = {
            **meta,
            "enabled": bool(pdata.get("enabled", False)),
            "base_url": pdata.get("base_url") or meta["base_url"],
            "keyCount": len(keys),
            "maskedKeys": masked_keys,
            "configured": (len(keys) > 0) if meta["requires_key"] else bool(pdata.get("enabled") and (pdata.get("base_url") or meta["base_url"])),
        }
    return {
        "providers": out_providers,
        "catalogOrder": [p["id"] for p in PROVIDER_CATALOG],
        "routing": cfg.get("routing", {}),
        "server": {
            "auth_enabled": bool(cfg.get("server", {}).get("auth_enabled")),
            "has_token": bool(cfg.get("server", {}).get("auth_token")),
            "host": cfg.get("server", {}).get("host", "127.0.0.1"),
        },
    }


def _split_model_ref(model_ref: str, default_provider: str = "nvidia_nim") -> tuple[str, str]:
    """Split 'provider/model/id' into (provider_id, upstream_model_id)."""
    ref = (model_ref or "").strip()
    if not ref:
        return default_provider, ""
    head, sep, tail = ref.partition("/")
    if sep and head in PROVIDER_MAP:
        return head, tail
    return default_provider, ref


def fetch_provider_models(provider_id: str, cfg: dict[str, Any], force: bool = False) -> tuple[bool, list[str], float, str]:
    """Query a provider's /models endpoint. Returns (ok, model_ids, latency_ms, error)."""
    meta = PROVIDER_MAP.get(provider_id)
    if not meta:
        return False, [], 0.0, "Unknown provider"

    pdata = cfg["providers"].get(provider_id, {})
    base_url = (pdata.get("base_url") or meta["base_url"] or "").rstrip("/")
    keys = [k for k in (pdata.get("api_keys") or []) if k]

    if not base_url:
        return False, [], 0.0, "Base URL not set"
    if meta["requires_key"] and not keys:
        return False, [], 0.0, "No API key configured"

    now = time.time()
    if not force and provider_id in _MODELS_CACHE:
        ts, cached = _MODELS_CACHE[provider_id]
        if now - ts < 180:
            return True, cached, 0.0, ""

    headers = {"Content-Type": "application/json"}
    if keys:
        headers["Authorization"] = f"Bearer {keys[0]}"

    t0 = time.perf_counter()
    try:
        r = requests.get(f"{base_url}/models", headers=headers, timeout=6 if meta["category"] == "local" else 10)
        latency = round((time.perf_counter() - t0) * 1000, 1)
        if r.status_code != 200:
            return False, [], latency, f"HTTP {r.status_code}: {r.text[:160]}"
        data = r.json()
        ids = [
            item.get("id")
            for item in (data.get("data", []) if isinstance(data, dict) else [])
            if isinstance(item, dict) and item.get("id")
        ]
        if not ids and meta["default_models"]:
            ids = list(meta["default_models"])
        _MODELS_CACHE[provider_id] = (now, ids)
        return True, ids, latency, ""
    except Exception as exc:
        latency = round((time.perf_counter() - t0) * 1000, 1)
        return False, [], latency, str(exc)[:160]


def discover_all_models(cfg: dict[str, Any], force: bool = False) -> list[dict[str, str]]:
    """Aggregate live models from all configured providers."""
    results: list[dict[str, str]] = []
    seen: set[str] = set()
    preferred = [
        "nvidia_nim/nvidia/nemotron-3.5-super-vl-120b-a12b",
        "nvidia_nim/poolside/laguna-xs-2.1",
        "nvidia_nim/nvidia/nemotron-3.5-lightning-30b-a3b",
        "groq/llama-3.3-70b-versatile",
        "openrouter/openrouter/free",
        "gemini/gemini-2.5-flash",
    ]
    for meta in PROVIDER_CATALOG:
        pid = meta["id"]
        pdata = cfg["providers"].get(pid, {})
        keys = [k for k in (pdata.get("api_keys") or []) if k]
        if meta["requires_key"] and not keys:
            continue
        if not meta["requires_key"] and not pdata.get("enabled"):
            continue
        ok, ids, _, _ = fetch_provider_models(pid, cfg, force=force)
        source_ids = ids if ok and ids else meta["default_models"]
        for mid in source_ids[:40]:
            full_id = f"{pid}/{mid}"
            if full_id in seen:
                continue
            seen.add(full_id)
            results.append({"id": full_id, "display_name": full_id, "provider": pid})

    results.sort(key=lambda x: (preferred.index(x["id"]) if x["id"] in preferred else 99, x["id"]))
    return results


def _resolve_model_chain(requested_model: str, cfg: dict[str, Any]) -> list[str]:
    """Resolve Claude tier aliases + append configured fallback models."""
    routing = cfg.get("routing", {})
    default_m = routing.get("default_model") or "nvidia_nim/nvidia/nemotron-3.5-super-vl-120b-a12b"
    req = (requested_model or "").strip()
    lower = req.lower()

    primary = req
    if not req or req == "auto":
        primary = default_m
    elif "haiku" in lower:
        primary = routing.get("model_haiku") or default_m
    elif "sonnet" in lower:
        primary = routing.get("model_sonnet") or default_m
    elif "opus" in lower or "fable" in lower:
        primary = routing.get("model_opus") or default_m

    chain = [primary]
    for fb in routing.get("fallbacks") or []:
        if fb and fb not in chain:
            chain.append(fb)
    if default_m and default_m not in chain:
        chain.append(default_m)
    return chain


def _anthropic_to_openai_messages(messages: list[dict[str, Any]], system: str | None = None) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    if system:
        out.append({"role": "system", "content": system})
    for m in messages:
        role = m.get("role", "user")
        content = m.get("content", "")
        if isinstance(content, str):
            out.append({"role": role, "content": content})
        elif isinstance(content, list):
            parts: list[dict[str, Any]] = []
            for block in content:
                if not isinstance(block, dict):
                    continue
                btype = block.get("type")
                if btype == "text":
                    parts.append({"type": "text", "text": block.get("text", "")})
                elif btype == "image" and isinstance(block.get("source"), dict):
                    src = block["source"]
                    if src.get("type") == "base64":
                        mime = src.get("media_type", "image/png")
                        data = src.get("data", "")
                        parts.append({"type": "image_url", "image_url": {"url": f"data:{mime};base64,{data}"}})
            out.append({"role": role, "content": parts if parts else ""})
    return out


def chat_completion(
    cfg: dict[str, Any],
    requested_model: str,
    messages: list[dict[str, Any]],
    system: str | None = None,
    max_tokens: int = 2048,
    reasoning_effort: str | None = None,
    timeout: int = 60,
    is_anthropic_input: bool = False,
) -> dict[str, Any]:
    """Send a chat request directly to providers with multi-key + fallback chain support."""
    oai_messages = _anthropic_to_openai_messages(messages, system) if is_anthropic_input else list(messages)
    if not is_anthropic_input and system:
        oai_messages = [{"role": "system", "content": system}] + oai_messages

    chain = _resolve_model_chain(requested_model, cfg)
    effort = reasoning_effort or cfg.get("routing", {}).get("reasoning_effort") or "auto"
    last_error = "No configured providers available."

    for chain_idx, model_ref in enumerate(chain):
        pid, upstream_model = _split_model_ref(model_ref)
        meta = PROVIDER_MAP.get(pid)
        if not meta or not upstream_model:
            continue
        pdata = cfg["providers"].get(pid, {})
        base_url = (pdata.get("base_url") or meta["base_url"] or "").rstrip("/")
        keys = [k for k in (pdata.get("api_keys") or []) if k]
        if not base_url:
            continue
        if meta["requires_key"] and not keys:
            last_error = f"{meta['name']} has no API key configured."
            continue

        key_list = keys if keys else [""]
        for key in key_list:
            headers = {"Content-Type": "application/json"}
            if key:
                headers["Authorization"] = f"Bearer {key}"
            payload: dict[str, Any] = {
                "model": upstream_model,
                "messages": oai_messages,
                "max_tokens": max_tokens,
            }
            if effort in ("low", "medium", "high"):
                payload["reasoning_effort"] = effort

            t0 = time.perf_counter()
            try:
                r = requests.post(
                    f"{base_url}/chat/completions",
                    headers=headers,
                    json=payload,
                    timeout=timeout,
                )
                latency = (time.perf_counter() - t0) * 1000
                if r.status_code != 200:
                    last_error = f"{pid} HTTP {r.status_code}: {r.text[:240]}"
                    record_stat(False, pid, upstream_model, latency, used_fallback=(chain_idx > 0), error=last_error)
                    continue

                data = r.json()
                choice = (data.get("choices") or [{}])[0]
                msg = choice.get("message") or {}
                text = (msg.get("content") or "").strip()
                thinking = (msg.get("reasoning_content") or msg.get("reasoning") or "").strip()
                if not text and thinking:
                    text = thinking[:1200]
                record_stat(True, pid, upstream_model, latency, used_fallback=(chain_idx > 0))
                return {
                    "ok": True,
                    "text": text,
                    "thinking": thinking,
                    "model": f"{pid}/{upstream_model}",
                    "provider": pid,
                    "usedFallback": chain_idx > 0,
                    "latencyMs": round(latency, 1),
                    "usage": data.get("usage") or {},
                }
            except Exception as exc:
                latency = (time.perf_counter() - t0) * 1000
                last_error = f"{pid}: {str(exc)[:200]}"
                record_stat(False, pid, upstream_model, latency, used_fallback=(chain_idx > 0), error=last_error)
                continue

    return {"ok": False, "error": last_error}
