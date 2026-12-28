<<<<<<< HEAD
# FCC Studio v2 — Standalone AI Hub, Gateway & Media Studio

An all-in-one, Antigravity-style dark AI studio and universal multi-provider gateway. **No external Free Claude Code installation required** — clone, run, paste any free API key, and go!

## Features

- **1-Click Standalone Auto Setup** — Pick any free provider (NVIDIA NIM, Groq, OpenRouter, Gemini, Cerebras, or local Ollama), paste your API key, and FCC Studio verifies it, benchmarks the fastest working model, configures fallbacks, and saves locally.
- **13+ Built-in Providers** — NVIDIA NIM, Groq, OpenRouter, Google AI Studio (Gemini), Cerebras, SambaNova, DeepSeek, Mistral, xAI, Together AI, **Ollama (100% local)**, **LM Studio**, and **Custom OpenAI-compatible endpoints**.
- **Multi-Key & Automatic Fallback Chain** — Add backup API keys per provider and build an ordered fallback list so rate limits or outages never stop you.
- **Per-Tier Model Routing & Reasoning Control** — Map `Default`, `Opus / Fable`, `Sonnet`, and `Haiku` tiers independently with global reasoning effort control.
- **Universal Proxy API (`http://127.0.0.1:8090`)**:
  - `GET /v1/models`
  - `POST /v1/chat/completions` (OpenAI-compatible — Cline, Aider, Python, n8n)
  - `POST /v1/messages` (Anthropic-compatible — Claude Code!)
- **Photo & Video Studio** — Upload photos/videos (drag & drop), analyze images, generate AI-directed PNG posters, and render real MP4 storytelling reels with **Pillow + FFmpeg**.
- **Live Request Analytics & Media Gallery** — Track latency, successes, fallback saves, and manage all uploaded/generated assets.

## Quick Start (Windows)

1. Install **Python 3.10+** (and optionally **FFmpeg** for MP4 video rendering).
2. Double-click **`start-fcc-studio.bat`** — it installs dependencies (`requests`, `Pillow`) if needed, starts the server, and opens `http://127.0.0.1:8090`.
3. Click **`⚡ 1-Click Auto Setup`** in the bottom-left sidebar and enter any free API key (or pick **Ollama** for 100% offline local AI).

## Using with Claude Code (Zero Extra Proxy Needed)

```powershell
$env:ANTHROPIC_BASE_URL="http://127.0.0.1:8090"
$env:ANTHROPIC_API_KEY="local-fcc-studio"
claude
```

## Security

Your API keys and chat history are stored locally in `data/config.json` and `data/conversations.json`, both excluded by `.gitignore`. Never commit `data/config.json` to a public repository.
=======
# fcc-studio
argstyrutugdg
>>>>>>> a17e10f9ee8ba59aa68dee499806be81e823cbff
