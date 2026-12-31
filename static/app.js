const state = {
  conversations: [],
  activeId: null,
  models: [],
  config: null,
  selectedModel: "",
  effort: localStorage.getItem("fcc_effort") || "medium",
  mode: "chat",
  computerAccess: false,
  pendingAttachments: [],
  busy: false,
  abortCtrl: null,
  fallbacks: [],
};

const PROVIDER_KEY_LINKS = {
  nvidia_nim: ["build.nvidia.com/settings/api-keys", "https://build.nvidia.com/settings/api-keys"],
  groq: ["console.groq.com/keys", "https://console.groq.com/keys"],
  openrouter: ["openrouter.ai/keys", "https://openrouter.ai/keys"],
  gemini: ["aistudio.google.com/apikey", "https://aistudio.google.com/apikey"],
  cerebras: ["cloud.cerebras.ai", "https://cloud.cerebras.ai/"],
};

const els = {
  sidebar: document.getElementById("sidebar"),
  toggleSidebarBtn: document.getElementById("toggleSidebarBtn"),
  newChatBtn: document.getElementById("newChatBtn"),
  navChatBtn: document.getElementById("navChatBtn"),
  navStudioBtn: document.getElementById("navStudioBtn"),
  navAppsBtn: document.getElementById("navAppsBtn"),
  studioView: document.getElementById("studioView"),
  studioScript: document.getElementById("studioScript"),
  studioDuration: document.getElementById("studioDuration"),
  studioLanguage: document.getElementById("studioLanguage"),
  studioStyle: document.getElementById("studioStyle"),
  studioAspect: document.getElementById("studioAspect"),
  studioRenderBtn: document.getElementById("studioRenderBtn"),
  studioProgressWrap: document.getElementById("studioProgressWrap"),
  studioProgressText: document.getElementById("studioProgressText"),
  studioProgressBar: document.getElementById("studioProgressBar"),
  studioResultCard: document.getElementById("studioResultCard"),
  studioPreviewVideo: document.getElementById("studioPreviewVideo"),
  studioQcBox: document.getElementById("studioQcBox"),
  studioDownloadLink: document.getElementById("studioDownloadLink"),
  studioSrtLink: document.getElementById("studioSrtLink"),
  refreshStudioMemBtn: document.getElementById("refreshStudioMemBtn"),
  studioMemoryBox: document.getElementById("studioMemoryBox"),
  realisticStatusChip: document.getElementById("realisticStatusChip"),
  realisticProviderSel: document.getElementById("realisticProviderSel"),
  realisticApiKey: document.getElementById("realisticApiKey"),
  saveRealisticKeyBtn: document.getElementById("saveRealisticKeyBtn"),
  studioActiveSkillsChip: document.getElementById("studioActiveSkillsChip"),
  navSkillsBtn: document.getElementById("navSkillsBtn"),
  navProvidersBtn: document.getElementById("navProvidersBtn"),
  navRoutingBtn: document.getElementById("navRoutingBtn"),
  navApiBtn: document.getElementById("navApiBtn"),
  navGalleryBtn: document.getElementById("navGalleryBtn"),
  convList: document.getElementById("convList"),
  statusDot: document.getElementById("statusDot"),
  statusText: document.getElementById("statusText"),
  activeTitle: document.getElementById("activeTitle"),
  ffmpegChip: document.getElementById("ffmpegChip"),
  chatStream: document.getElementById("chatStream"),
  msgMinimap: document.getElementById("msgMinimap"),
  minimapPreview: document.getElementById("minimapPreview"),
  minimapPreviewTitle: document.getElementById("minimapPreviewTitle"),
  minimapPreviewSummary: document.getElementById("minimapPreviewSummary"),
  minimapPreviewCount: document.getElementById("minimapPreviewCount"),
  minimapPreviewTime: document.getElementById("minimapPreviewTime"),
  appsView: document.getElementById("appsView"),
  appsGrid: document.getElementById("appsGrid"),
  refreshAppsBtn: document.getElementById("refreshAppsBtn"),
  skillsView: document.getElementById("skillsView"),
  skillsGrid: document.getElementById("skillsGrid"),
  refreshSkillsBtn: document.getElementById("refreshSkillsBtn"),
  newSkillName: document.getElementById("newSkillName"),
  newSkillDesc: document.getElementById("newSkillDesc"),
  createSkillBtn: document.getElementById("createSkillBtn"),
  githubSkillUrl: document.getElementById("githubSkillUrl"),
  importGithubSkillBtn: document.getElementById("importGithubSkillBtn"),
  providersView: document.getElementById("providersView"),
  providersGrid: document.getElementById("providersGrid"),
  refreshProvidersBtn: document.getElementById("refreshProvidersBtn"),
  routingView: document.getElementById("routingView"),
  routeDefault: document.getElementById("routeDefault"),
  routeOpus: document.getElementById("routeOpus"),
  routeSonnet: document.getElementById("routeSonnet"),
  routeHaiku: document.getElementById("routeHaiku"),
  routeEffort: document.getElementById("routeEffort"),
  fallbackAddSelect: document.getElementById("fallbackAddSelect"),
  addFallbackBtn: document.getElementById("addFallbackBtn"),
  fallbackList: document.getElementById("fallbackList"),
  saveRoutingBtn: document.getElementById("saveRoutingBtn"),
  apiView: document.getElementById("apiView"),
  statsGrid: document.getElementById("statsGrid"),
  recentRequestsList: document.getElementById("recentRequestsList"),
  refreshStatsBtn: document.getElementById("refreshStatsBtn"),
  galleryView: document.getElementById("galleryView"),
  galleryGrid: document.getElementById("galleryGrid"),
  refreshGalleryBtn: document.getElementById("refreshGalleryBtn"),
  composerWrap: document.getElementById("composerWrap"),
  attachmentsRow: document.getElementById("attachmentsRow"),
  mediaOptions: document.getElementById("mediaOptions"),
  styleSelect: document.getElementById("styleSelect"),
  aspectSelect: document.getElementById("aspectSelect"),
  promptInput: document.getElementById("promptInput"),
  fileInput: document.getElementById("fileInput"),
  uploadBtn: document.getElementById("uploadBtn"),
  modelSelect: document.getElementById("modelSelect"),
  effortSelect: document.getElementById("effortSelect"),
  modeSwitch: document.getElementById("modeSwitch"),
  computerToggle: document.getElementById("computerToggle"),
  micBtn: document.getElementById("micBtn"),
  voiceLiveBtn: document.getElementById("voiceLiveBtn"),
  sendBtn: document.getElementById("sendBtn"),
  voiceOverlay: document.getElementById("voiceOverlay"),
  voiceSphereCanvas: document.getElementById("voiceSphereCanvas"),
  voiceStatePill: document.getElementById("voiceStatePill"),
  voiceTranscript: document.getElementById("voiceTranscript"),
  voiceMuteBtn: document.getElementById("voiceMuteBtn"),
  voiceCloseBtn: document.getElementById("voiceCloseBtn"),
  dropOverlay: document.getElementById("dropOverlay"),
  mainArea: document.getElementById("mainArea"),
  lightbox: document.getElementById("lightbox"),
  lightboxBody: document.getElementById("lightboxBody"),
  lightboxClose: document.getElementById("lightboxClose"),
  openSetupBtn: document.getElementById("openSetupBtn"),
  setupModal: document.getElementById("setupModal"),
  closeSetupBtn: document.getElementById("closeSetupBtn"),
  cancelSetupBtn: document.getElementById("cancelSetupBtn"),
  setupProvider: document.getElementById("setupProvider"),
  setupKeyWrap: document.getElementById("setupKeyWrap"),
  setupApiKey: document.getElementById("setupApiKey"),
  setupHint: document.getElementById("setupHint"),
  setupSteps: document.getElementById("setupSteps"),
  runSetupBtn: document.getElementById("runSetupBtn"),
  toast: document.getElementById("toast"),
};

function shortModelName(id) {
  if (!id) return "Default";
  const parts = id.split("/");
  return parts.length > 1 ? parts.slice(1).join("/") : id;
}

function showToast(msg) {
  els.toast.textContent = msg;
  els.toast.classList.remove("hidden");
  clearTimeout(showToast._t);
  showToast._t = setTimeout(() => els.toast.classList.add("hidden"), 2600);
}

function getActiveConv() {
  return state.conversations.find((c) => c.id === state.activeId) || null;
}

function createConversation() {
  const conv = { id: "c_" + Date.now() + "_" + Math.random().toString(36).slice(2, 6), title: "New Conversation", createdAt: Date.now(), messages: [] };
  state.conversations.unshift(conv);
  state.activeId = conv.id;
  saveConversations();
  renderSidebar();
  renderChat();
  showView("chat");
  return conv;
}

async function saveConversations() {
  try {
    await fetch("/api/conversations", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ conversations: state.conversations }) });
  } catch (_) {}
}

function showView(view) {
  const map = {
    chat: [els.chatStream, els.navChatBtn, getActiveConv()?.title || "New Conversation"],
    studio: [els.studioView, els.navStudioBtn, "Video Studio"],
    apps: [els.appsView, els.navAppsBtn, "Connect Apps"],
    skills: [els.skillsView, els.navSkillsBtn, "Skills"],
    providers: [els.providersView, els.navProvidersBtn, "Providers"],
    routing: [els.routingView, els.navRoutingBtn, "Routing & Fallback"],
    api: [els.apiView, els.navApiBtn, "API & Integrations"],
    gallery: [els.galleryView, els.navGalleryBtn, "Media Gallery"],
  };
  Object.values(map).forEach(([sec, btn]) => {
    sec.classList.add("hidden");
    btn.classList.remove("active");
  });
  const [activeSec, activeBtn, label] = map[view] || map.chat;
  activeSec.classList.remove("hidden");
  activeBtn.classList.add("active");
  els.composerWrap.classList.toggle("hidden", view !== "chat");
  if (view !== "chat") {
    hideMinimapPreview();
    if (els.msgMinimap) els.msgMinimap.classList.add("hidden");
  } else {
    renderMinimap();
  }
  els.activeTitle.textContent = label;

  if (view === "studio") loadStudioMemory();
  if (view === "apps") loadApps();
  if (view === "skills") loadSkills();
  if (view === "providers") loadConfigAndRenderProviders();
  if (view === "routing") loadRoutingView();
  if (view === "api") loadStats();
  if (view === "gallery") loadGallery();
}

async function loadStatus() {
  try {
    const res = await fetch("/api/status");
    const data = await res.json();
    state.models = data.models || [];
    els.statusDot.className = "dot " + (data.connected ? "ok" : "err");
    els.statusText.textContent = data.connected
      ? `${data.configuredProviders} provider${data.configuredProviders > 1 ? "s" : ""} · ${state.models.length} models`
      : "No provider set — click Setup";
    els.ffmpegChip.textContent = data.ffmpeg ? "FFmpeg Ready" : "FFmpeg Missing";

    els.modelSelect.innerHTML = "";
    state.models.forEach((m) => {
      const opt = document.createElement("option");
      opt.value = m.id;
      opt.textContent = `${m.provider ? m.provider + " · " : ""}${shortModelName(m.id)}`;
      opt.title = m.id;
      els.modelSelect.appendChild(opt);
    });
    if (!state.selectedModel || !state.models.some((m) => m.id === state.selectedModel)) {
      state.selectedModel = data.defaultModel && state.models.some((m) => m.id === data.defaultModel)
        ? data.defaultModel
        : (state.models[0]?.id || "");
    }
    els.modelSelect.value = state.selectedModel;
  } catch (_) {
    els.statusDot.className = "dot err";
    els.statusText.textContent = "Server Error";
  }
}

async function loadConversations() {
  try {
    const res = await fetch("/api/conversations");
    const data = await res.json();
    state.conversations = Array.isArray(data.conversations) ? data.conversations : [];
    if (!state.conversations.length) createConversation();
    else { state.activeId = state.conversations[0].id; renderSidebar(); renderChat(); }
  } catch (_) { createConversation(); }
}

function renderSidebar() {
  els.convList.innerHTML = "";
  state.conversations.forEach((conv) => {
    const div = document.createElement("div");
    div.className = "conv-item" + (conv.id === state.activeId ? " active" : "");
    const title = document.createElement("span");
    title.className = "conv-title";
    title.textContent = conv.title || "New Conversation";
    div.appendChild(title);
    const del = document.createElement("button");
    del.className = "conv-del";
    del.textContent = "×";
    del.onclick = (e) => {
      e.stopPropagation();
      state.conversations = state.conversations.filter((c) => c.id !== conv.id);
      if (!state.conversations.length) createConversation();
      else if (state.activeId === conv.id) state.activeId = state.conversations[0].id;
      saveConversations(); renderSidebar(); renderChat();
    };
    div.appendChild(del);
    div.onclick = () => { state.activeId = conv.id; showView("chat"); renderSidebar(); renderChat(); };
    els.convList.appendChild(div);
  });
}

function openLightbox(url, kind) {
  els.lightboxBody.innerHTML = "";
  if (kind === "video") {
    const v = document.createElement("video");
    v.src = url; v.controls = true; v.autoplay = true;
    els.lightboxBody.appendChild(v);
  } else {
    const img = document.createElement("img");
    img.src = url;
    els.lightboxBody.appendChild(img);
  }
  els.lightbox.classList.remove("hidden");
}

function renderMessage(msg, idx) {
  const row = document.createElement("div");
  row.className = "msg-row " + msg.role + (msg.feedback ? " has-feedback" : "");
  if (typeof idx === "number") row.dataset.msgIdx = String(idx);
  if (Array.isArray(msg.attachments) && msg.attachments.length) {
    const wrap = document.createElement("div");
    wrap.className = "msg-attachments";
    msg.attachments.forEach((att) => {
      const box = document.createElement("div");
      box.className = "att-thumb";
      const el = document.createElement(att.kind === "video" ? "video" : "img");
      el.src = att.url; if (att.kind === "video") el.muted = true;
      box.appendChild(el);
      box.onclick = () => openLightbox(att.url, att.kind);
      wrap.appendChild(box);
    });
    row.appendChild(wrap);
  }
  if (msg.content) {
    const bubble = document.createElement("div");
    bubble.className = "msg-bubble";
    bubble.textContent = msg.content;
    row.appendChild(bubble);
  }
  if (msg.media) {
    const card = document.createElement("div");
    card.className = "media-card";
    if (msg.media.kind === "video") {
      const v = document.createElement("video");
      v.src = msg.media.url; v.controls = true; v.playsInline = true;
      card.appendChild(v);
    } else {
      const img = document.createElement("img");
      img.src = msg.media.url; img.onclick = () => openLightbox(msg.media.url, "image");
      card.appendChild(img);
    }
    const foot = document.createElement("div");
    foot.className = "media-card-footer";
    const info = document.createElement("span");
    info.textContent = msg.media.kind === "video" && msg.media.meta
      ? `MP4 · ${msg.media.meta.width}×${msg.media.meta.height} · ${msg.media.meta.duration}s · ${msg.media.meta.scenes} scenes`
      : `${msg.media.kind.toUpperCase()} · ${shortModelName(msg.model)}`;
    const dl = document.createElement("a");
    dl.className = "dl-link"; dl.href = msg.media.url + "?dl=1"; dl.textContent = "Download";
    foot.append(info, dl); card.appendChild(foot);
    if (msg.media.storyboard && Array.isArray(msg.media.storyboard.scenes)) {
      const sb = document.createElement("div");
      sb.className = "storyboard-box";
      msg.media.storyboard.scenes.forEach((sc, i) => {
        const line = document.createElement("div");
        line.className = "storyboard-scene";
        line.innerHTML = `<strong>${i + 1}. ${sc.headline || ""}</strong> — ${sc.body || ""}`;
        sb.appendChild(line);
      });
      card.appendChild(sb);
    }
    row.appendChild(card);
  }
  if (msg.role === "assistant" && msg.thinking) {
    const det = document.createElement("details");
    det.className = "thinking-details";
    const sum = document.createElement("summary");
    sum.textContent = `🧠 Thinking${msg.effort ? ` (${String(msg.effort).toUpperCase()})` : ""}`;
    const pre = document.createElement("pre");
    pre.className = "thinking-body";
    pre.textContent = msg.thinking;
    det.appendChild(sum);
    det.appendChild(pre);
    row.appendChild(det);
  }
  if (Array.isArray(msg.actions) && msg.actions.length) {
    const actCard = document.createElement("div");
    actCard.className = "action-log-card";
    msg.actions.forEach((a) => {
      const item = document.createElement("div");
      item.className = "action-log-item " + (a.ok ? "ok" : "err");
      item.textContent = `${a.ok ? "✓" : "✕"} ${a.summary || a.action || "action"}`;
      actCard.appendChild(item);
      if (a.url) {
        const img = document.createElement("img");
        img.src = a.url;
        img.style.cssText = "width:100%;max-height:280px;object-fit:contain;border-radius:8px;cursor:pointer;margin-top:4px;";
        img.onclick = () => openLightbox(a.url, "image");
        actCard.appendChild(img);
      }
    });
    row.appendChild(actCard);
  }
  const meta = createMessageMeta(msg, idx);
  row.appendChild(meta);
  return row;
}

const MSG_ICONS = {
  copy: `<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><rect x="9" y="9" width="11" height="11" rx="2"/><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/></svg>`,
  check: `<svg class="fx-check-draw" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="20 6 9 17 4 12"/></svg>`,
  revert: `<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><polyline points="9 14 4 9 9 4"/><path d="M20 20v-7a4 4 0 0 0-4-4H4"/></svg>`,
  branch: `<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M12 20V8"/><path d="M12 13l-5-4"/><path d="M12 13l5-4"/><polyline points="4 11 7 9 6 5"/><polyline points="20 11 17 9 18 5"/></svg>`,
  up: `<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M7 10v11"/><path d="M15 5.88 14 10h5.83a2 2 0 0 1 1.92 2.56l-2.33 8A2 2 0 0 1 17.5 22H4a2 2 0 0 1-2-2v-8a2 2 0 0 1 2-2h2.76a2 2 0 0 0 1.79-1.11L12 2a3.13 3.13 0 0 1 3 3.88Z"/></svg>`,
  down: `<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M17 14V3"/><path d="M9 18.12 10 14H4.17a2 2 0 0 1-1.92-2.56l2.33-8A2 2 0 0 1 6.5 2H20a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2h-2.76a2 2 0 0 0-1.79 1.11L12 22a3.13 3.13 0 0 1-3-3.88Z"/></svg>`,
};

function formatRelativeTime(ts) {
  if (!ts) return "";
  const diffS = Math.max(0, Math.floor((Date.now() - Number(ts)) / 1000));
  if (diffS < 45) return "just now";
  const m = Math.floor(diffS / 60);
  if (m < 60) return `${m}m ago`;
  const h = Math.floor(m / 60);
  if (h < 24) return `${h}h ago`;
  const d = Math.floor(h / 24);
  if (d < 30) return `${d}d ago`;
  return new Date(ts).toLocaleDateString("en-US", { month: "short", day: "numeric" });
}

function makeActionBtn(iconHtml, title, onClick) {
  const btn = document.createElement("button");
  btn.type = "button";
  btn.className = "msg-action-btn";
  btn.title = title;
  btn.setAttribute("aria-label", title);
  btn.innerHTML = iconHtml;
  btn.onclick = onClick;
  return btn;
}

function copyWithMorph(btn, text) {
  const content = String(text || "");
  if (navigator.clipboard && navigator.clipboard.writeText) {
    navigator.clipboard.writeText(content).catch(() => {});
  }
  btn.innerHTML = MSG_ICONS.check;
  btn.classList.add("is-copied");
  showToast("Copied to clipboard");
  clearTimeout(btn._ct);
  btn._ct = setTimeout(() => {
    btn.innerHTML = MSG_ICONS.copy;
    btn.classList.remove("is-copied");
  }, 1500);
}

function createMessageMeta(msg, idx) {
  const meta = document.createElement("div");
  meta.className = "msg-meta";
  const timeEl = document.createElement("span");
  timeEl.className = "msg-time";
  timeEl.dataset.ts = String(msg.ts || "");
  timeEl.textContent = formatRelativeTime(msg.ts);

  const actions = document.createElement("div");
  actions.className = "msg-actions";

  const copyBtn = makeActionBtn(MSG_ICONS.copy, "Copy message", () => copyWithMorph(copyBtn, msg.content || ""));

  if (msg.role === "user") {
    const revertBtn = makeActionBtn(MSG_ICONS.revert, "Revert & edit prompt", () => {
      if (state.busy) stopGeneration();
      const conv = getActiveConv();
      if (!conv || typeof idx !== "number") return;
      const oldText = msg.content || "";
      conv.messages = conv.messages.slice(0, idx);
      els.promptInput.value = oldText;
      els.promptInput.style.height = "auto";
      els.promptInput.style.height = Math.min(140, els.promptInput.scrollHeight) + "px";
      updateComposerButtons();
      saveConversations();
      renderSidebar();
      renderChat();
      els.promptInput.focus();
      showToast("Reverted to prompt — edit & resend");
    });
    actions.append(copyBtn, revertBtn);
    if (timeEl.textContent) meta.appendChild(timeEl);
    meta.appendChild(actions);
    return meta;
  }

  // Assistant reply action bar: Copy · Branch · Thumbs Up · Thumbs Down · Time · Model
  const branchBtn = makeActionBtn(MSG_ICONS.branch, "Branch conversation from here", () => {
    const conv = getActiveConv();
    if (!conv || typeof idx !== "number") return;
    const clonedMsgs = conv.messages.slice(0, idx + 1).map((m) => ({ ...m }));
    const forked = {
      id: "c_" + Date.now() + "_" + Math.random().toString(36).slice(2, 6),
      title: `${(conv.title || "Chat").replace(/ \(branch\)$/, "")} (branch)`,
      createdAt: Date.now(),
      messages: clonedMsgs,
    };
    state.conversations.unshift(forked);
    state.activeId = forked.id;
    saveConversations();
    renderSidebar();
    renderChat();
    showToast("Branched into new conversation");
  });

  const upBtn = makeActionBtn(MSG_ICONS.up, "Good response", () => {
    msg.feedback = msg.feedback === "up" ? null : "up";
    upBtn.classList.toggle("is-active-up", msg.feedback === "up");
    downBtn.classList.remove("is-active-down");
    meta.closest(".msg-row")?.classList.toggle("has-feedback", Boolean(msg.feedback));
    saveConversations();
    if (msg.feedback === "up") showToast("Thanks for the feedback");
  });
  const downBtn = makeActionBtn(MSG_ICONS.down, "Needs improvement", () => {
    msg.feedback = msg.feedback === "down" ? null : "down";
    downBtn.classList.toggle("is-active-down", msg.feedback === "down");
    upBtn.classList.remove("is-active-up");
    meta.closest(".msg-row")?.classList.toggle("has-feedback", Boolean(msg.feedback));
    saveConversations();
    if (msg.feedback === "down") showToast("Feedback saved");
  });
  if (msg.feedback === "up") upBtn.classList.add("is-active-up");
  if (msg.feedback === "down") downBtn.classList.add("is-active-down");

  actions.append(copyBtn, branchBtn, upBtn, downBtn);
  meta.appendChild(actions);
  if (timeEl.textContent) meta.appendChild(timeEl);

  const modelLabel = `${shortModelName(msg.model || state.selectedModel)}${msg.effort && msg.effort !== "auto" ? ` · ${String(msg.effort).toUpperCase()}` : ""}${msg.fallback ? " (fallback)" : ""}${msg.latencyMs ? ` · ${msg.latencyMs}ms` : ""}`;
  if (modelLabel) {
    const sep = document.createElement("span");
    sep.className = "msg-meta-sep";
    sep.textContent = "·";
    const mTag = document.createElement("span");
    mTag.className = "msg-model-tag";
    mTag.textContent = modelLabel;
    meta.append(sep, mTag);
  }
  return meta;
}

// Keep relative timestamps fresh every 30s (paused when tab is hidden)
setInterval(() => {
  if (document.hidden) return;
  document.querySelectorAll(".msg-time[data-ts]").forEach((el) => {
    const ts = Number(el.dataset.ts);
    if (ts) el.textContent = formatRelativeTime(ts);
  });
}, 30000);

function renderChat() {
  const conv = getActiveConv();
  els.chatStream.innerHTML = "";
  if (!conv || !conv.messages.length) {
    const empty = document.createElement("div");
    empty.className = "empty-state";
    empty.innerHTML = `
      <div class="empty-logo">A</div>
      <h1>FCC Studio v2</h1>
      <p>Standalone AI Hub — 13+ providers, universal API proxy, multi-model fallback, plus Photo &amp; Video studio.</p>
      <div class="starter-grid">
        <button class="starter-card" data-mode="video" data-prompt="AI coding agents future in 12 seconds with futuristic neon storytelling">
          <div class="starter-tag">VIDEO REEL · 9:16</div>
          <div class="starter-title">Generate animated storytelling reel with AI storyboard</div>
        </button>
        <button class="starter-card" data-mode="photo" data-prompt="Futuristic dark studio dashboard launch poster with cosmic blue glow">
          <div class="starter-tag">PHOTO · PNG</div>
          <div class="starter-title">Create high-res AI-directed poster or thumbnail graphic</div>
        </button>
        <button class="starter-card" data-mode="chat" data-prompt="Suggest 3 viral YouTube Shorts storytelling ideas for AI & coding">
          <div class="starter-tag">CHAT</div>
          <div class="starter-title">Chat across NVIDIA, Groq, OpenRouter, Gemini &amp; Ollama</div>
        </button>
      </div>`;
    empty.querySelectorAll(".starter-card").forEach((b) => {
      b.onclick = () => { setMode(b.dataset.mode); els.promptInput.value = b.dataset.prompt; els.promptInput.focus(); };
    });
    els.chatStream.appendChild(empty);
    renderMinimap();
    return;
  }
  conv.messages.forEach((m, idx) => els.chatStream.appendChild(renderMessage(m, idx)));
  els.chatStream.scrollTop = els.chatStream.scrollHeight;
  renderMinimap();
}

// ===== Live Minimal "Working" Activity Indicator =====
function getActivityStages(prompt, mode, computerOn) {
  const low = (prompt || "").toLowerCase();
  if (mode === "video") return ["Writing storyboard", "Generating voices", "Rendering scenes", "Encoding MP4", "Working"];
  if (mode === "photo") return ["Directing composition", "Generating visual", "Rendering PNG", "Working"];
  if (/\b(blender|3d|village|city|house|temple|castle|character|map|scene|model)\b/.test(low)) {
    return ["Working", "Planning 3D scene", "Writing Blender script", "Verifying in Blender", "Finishing"];
  }
  if (mode === "agent" || computerOn) {
    return ["Working", "Planning actions", "Executing on PC", "Verifying result"];
  }
  return ["Working", "Thinking", "Drafting reply", "Working"];
}

function createWorkingIndicator(stages) {
  const row = document.createElement("div");
  row.className = "msg-row assistant working-row";
  const wrap = document.createElement("div");
  wrap.className = "working-status";
  wrap.setAttribute("role", "status");
  wrap.setAttribute("aria-live", "polite");

  const label = document.createElement("span");
  label.className = "working-label";
  label.textContent = stages[0] || "Working";

  const elapsed = document.createElement("span");
  elapsed.className = "working-elapsed";
  elapsed.textContent = "";

  wrap.append(label, elapsed);
  row.appendChild(wrap);

  let stageIdx = 0;
  const startedAt = performance.now();
  const stageTimer = setInterval(() => {
    if (!row.isConnected) { clearInterval(stageTimer); return; }
    stageIdx = (stageIdx + 1) % stages.length;
    label.classList.add("is-swapping");
    setTimeout(() => {
      label.textContent = stages[stageIdx];
      label.classList.remove("is-swapping");
    }, 170);
  }, 2400);

  const clockTimer = setInterval(() => {
    if (!row.isConnected) { clearInterval(clockTimer); return; }
    const s = (performance.now() - startedAt) / 1000;
    if (s >= 1.5) elapsed.textContent = `${s.toFixed(1)}s`;
  }, 200);

  window.FCCBackground?.setIntensity(0.35);

  return {
    el: row,
    stop: () => {
      clearInterval(stageTimer);
      clearInterval(clockTimer);
      window.FCCBackground?.setIntensity(1);
    },
  };
}

// ===== Conversation Dot Minimap + Hover Summary Card =====
let _minimapTurns = [];
let _minimapHideT = 0;

function formatMinimapTime(ts) {
  if (!ts) return "";
  try {
    const d = new Date(ts);
    const datePart = d.toLocaleDateString("en-US", { month: "long", day: "numeric", year: "numeric" });
    const timePart = d.toLocaleTimeString("en-US", { hour: "numeric", minute: "2-digit" });
    return `${datePart} at ${timePart}`;
  } catch (_) {
    return "";
  }
}

function summarizeText(raw, fallback) {
  const clean = String(raw || "")
    .replace(/```[\s\S]*?```/g, " [code] ")
    .replace(/[#*_>`~]+/g, "")
    .replace(/\s+/g, " ")
    .trim();
  return clean || fallback;
}

function hideMinimapPreview() {
  if (!els.minimapPreview) return;
  els.minimapPreview.classList.remove("is-open");
  clearTimeout(_minimapHideT);
  _minimapHideT = setTimeout(() => {
    if (els.minimapPreview && !els.minimapPreview.classList.contains("is-open")) {
      els.minimapPreview.classList.add("hidden");
      els.minimapPreview.setAttribute("aria-hidden", "true");
    }
  }, 160);
}

function showMinimapPreview(dotEl, turn, index, total) {
  if (!els.minimapPreview) return;
  clearTimeout(_minimapHideT);
  els.minimapPreviewTitle.textContent = summarizeText(turn.prompt, "Uploaded media");
  els.minimapPreviewSummary.textContent = turn.reply
    ? summarizeText(turn.reply, "Completed.")
    : (turn.actionSummary || "Waiting for reply…");
  els.minimapPreviewCount.textContent = `${index + 1} of ${total}`;
  els.minimapPreviewTime.textContent = formatMinimapTime(turn.ts);

  const rect = dotEl.getBoundingClientRect();
  const left = Math.min(window.innerWidth - 340, Math.round(rect.right + 14));
  const clampedY = Math.max(90, Math.min(window.innerHeight - 90, Math.round(rect.top + rect.height / 2)));
  els.minimapPreview.style.left = `${left}px`;
  els.minimapPreview.style.top = `${clampedY}px`;
  els.minimapPreview.classList.remove("hidden");
  els.minimapPreview.setAttribute("aria-hidden", "false");
  requestAnimationFrame(() => els.minimapPreview.classList.add("is-open"));
}

function buildConversationTurns(messages) {
  const turns = [];
  for (let i = 0; i < messages.length; i++) {
    const m = messages[i];
    if (m.role !== "user") continue;
    const next = messages[i + 1];
    const replyMsg = next && next.role === "assistant" ? next : null;
    const actionSummary = replyMsg && Array.isArray(replyMsg.actions) && replyMsg.actions.length
      ? replyMsg.actions.map((a) => a.summary || a.action).filter(Boolean).join(" · ")
      : "";
    turns.push({
      msgIdx: i,
      prompt: m.content || "(Uploaded media)",
      reply: replyMsg ? (replyMsg.content || "") : "",
      actionSummary,
      ts: m.ts || replyMsg?.ts || Date.now(),
    });
  }
  return turns;
}

function updateActiveMinimapDot() {
  if (!els.msgMinimap || !_minimapTurns.length) return;
  const dots = els.msgMinimap.querySelectorAll(".minimap-dot");
  if (!dots.length) return;
  const streamRect = els.chatStream.getBoundingClientRect();
  const focusY = streamRect.top + streamRect.height * 0.42;

  let activeIdx = _minimapTurns.length - 1;
  let bestDist = Infinity;
  _minimapTurns.forEach((t, idx) => {
    const row = els.chatStream.querySelector(`.msg-row[data-msg-idx="${t.msgIdx}"]`);
    if (!row) return;
    const r = row.getBoundingClientRect();
    const dist = Math.abs((r.top + r.height * 0.5) - focusY);
    if (dist < bestDist) {
      bestDist = dist;
      activeIdx = idx;
    }
  });
  dots.forEach((d, idx) => d.classList.toggle("is-active", idx === activeIdx));
}

function renderMinimap() {
  if (!els.msgMinimap) return;
  const isChatVisible = !els.chatStream.classList.contains("hidden");
  const conv = getActiveConv();
  _minimapTurns = conv ? buildConversationTurns(conv.messages || []) : [];

  if (!isChatVisible || !_minimapTurns.length) {
    els.msgMinimap.classList.add("hidden");
    els.msgMinimap.innerHTML = "";
    hideMinimapPreview();
    return;
  }

  els.msgMinimap.classList.remove("hidden");
  els.msgMinimap.innerHTML = "";
  const total = _minimapTurns.length;

  _minimapTurns.forEach((turn, idx) => {
    const dot = document.createElement("button");
    dot.type = "button";
    dot.className = "minimap-dot";
    dot.setAttribute("aria-label", `Jump to message ${idx + 1} of ${total}: ${summarizeText(turn.prompt, "Message").slice(0, 60)}`);

    const enter = () => {
      const all = els.msgMinimap.querySelectorAll(".minimap-dot");
      all.forEach((other, j) => other.classList.toggle("is-near", Math.abs(j - idx) === 1));
      showMinimapPreview(dot, turn, idx, total);
    };
    const leave = () => {
      els.msgMinimap.querySelectorAll(".minimap-dot.is-near").forEach((n) => n.classList.remove("is-near"));
      hideMinimapPreview();
    };

    dot.addEventListener("pointerenter", enter);
    dot.addEventListener("pointerleave", leave);
    dot.addEventListener("focus", enter);
    dot.addEventListener("blur", leave);
    dot.addEventListener("click", () => {
      const row = els.chatStream.querySelector(`.msg-row[data-msg-idx="${turn.msgIdx}"]`);
      if (!row) return;
      row.scrollIntoView({ behavior: window.FCCPrefs?.isReduced() ? "auto" : "smooth", block: "center" });
      row.classList.remove("is-jump-highlight");
      void row.offsetWidth;
      row.classList.add("is-jump-highlight");
      els.msgMinimap.querySelectorAll(".minimap-dot").forEach((d, j) => d.classList.toggle("is-active", j === idx));
      setTimeout(() => row.classList.remove("is-jump-highlight"), 1150);
    });

    els.msgMinimap.appendChild(dot);
  });

  updateActiveMinimapDot();
}

let _minimapScrollRaf = 0;
if (els.chatStream) {
  els.chatStream.addEventListener("scroll", () => {
    if (_minimapScrollRaf) return;
    _minimapScrollRaf = requestAnimationFrame(() => {
      _minimapScrollRaf = 0;
      updateActiveMinimapDot();
    });
  }, { passive: true });
}

function renderPendingAttachments() {
  els.attachmentsRow.innerHTML = "";
  els.attachmentsRow.classList.toggle("hidden", !state.pendingAttachments.length);
  state.pendingAttachments.forEach((att, idx) => {
    const chip = document.createElement("div");
    chip.className = "att-chip";
    const el = document.createElement(att.kind === "video" ? "video" : "img");
    el.src = att.url; if (att.kind === "video") el.muted = true;
    const name = document.createElement("span"); name.textContent = att.name;
    const rm = document.createElement("button"); rm.textContent = "×";
    rm.onclick = () => { state.pendingAttachments.splice(idx, 1); renderPendingAttachments(); };
    chip.append(el, name, rm);
    els.attachmentsRow.appendChild(chip);
  });
}

function setMode(mode) {
  state.mode = mode;
  els.modeSwitch.querySelectorAll(".mode-btn").forEach((b) => b.classList.toggle("active", b.dataset.mode === mode));
  els.mediaOptions.classList.toggle("hidden", mode === "chat" || mode === "agent");
  if (mode === "agent") { els.promptInput.placeholder = "Give your PC an order (e.g. Chrome kholo, screenshot lo, CPU status batao)..."; }
  else if (mode === "photo") { els.aspectSelect.value = "16:9"; els.promptInput.placeholder = "Describe the photo / poster / visual to generate..."; }
  else if (mode === "video") { els.aspectSelect.value = "9:16"; els.promptInput.placeholder = "Describe your video story & animation idea..."; }
  else { els.promptInput.placeholder = "Ask anything, or say 'new skill banao Name - Desc'..."; }
}

async function uploadFiles(fileList) {
  if (!fileList || !fileList.length) return;
  const fd = new FormData();
  Array.from(fileList).forEach((f) => fd.append("files", f));
  try {
    const res = await fetch("/api/upload", { method: "POST", body: fd });
    const data = await res.json();
    if (res.ok && Array.isArray(data.files)) { state.pendingAttachments.push(...data.files); renderPendingAttachments(); }
    else showToast(data.error || "Upload failed");
  } catch (err) { showToast("Upload error: " + err.message); }
}

function stopGeneration() {
  if (!state.busy) return;
  if (state.abortCtrl) {
    try { state.abortCtrl.abort(); } catch (_) {}
  }
}

async function handleSend() {
  if (state.busy) return;
  const prompt = els.promptInput.value.trim();
  const attachments = [...state.pendingAttachments];
  if (!prompt && !attachments.length) return;
  const conv = getActiveConv() || createConversation();
  if (conv.title === "New Conversation" && prompt) conv.title = prompt.slice(0, 34) + (prompt.length > 34 ? "…" : "");

  conv.messages.push({ role: "user", content: prompt || "(Uploaded media)", attachments, mode: state.mode, ts: Date.now() });
  els.promptInput.value = ""; els.promptInput.style.height = "auto";
  state.pendingAttachments = []; renderPendingAttachments();

  state.busy = true;
  state.abortCtrl = new AbortController();
  const signal = state.abortCtrl.signal;
  els.sendBtn.disabled = false;
  updateComposerButtons();
  renderSidebar(); renderChat();

  const working = createWorkingIndicator(getActivityStages(prompt, state.mode, state.computerAccess));
  els.chatStream.appendChild(working.el);
  els.chatStream.scrollTop = els.chatStream.scrollHeight;

  const model = els.modelSelect.value || state.selectedModel;
  const effort = (els.effortSelect && els.effortSelect.value) || state.effort || "medium";
  try {
    if (state.mode === "agent") {
      const res = await fetch("/api/agent", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ prompt, model, effort, autoExecute: true }), signal });
      const data = await res.json();
      if (!res.ok) throw new Error(data.error || "Agent request failed");
      conv.messages.push({ role: "assistant", content: data.reply || "Done!", thinking: data.thinking || "", effort: data.effort || effort, actions: data.actions || [], model: data.model || model, latencyMs: data.latencyMs, ts: Date.now() });
      if (data.createdSkill) showToast(`New skill created: ${data.createdSkill.name}`);
    } else if (state.mode === "photo") {
      const res = await fetch("/api/generate/image", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ prompt, model, style: els.styleSelect.value, aspect: els.aspectSelect.value, attachments }), signal });
      const data = await res.json();
      if (!res.ok) throw new Error(data.error || "Image generation failed");
      conv.messages.push({ role: "assistant", content: `Generated photo: ${data.brief?.headline || prompt}`, media: { url: data.url, kind: "image", name: data.name }, model, ts: Date.now() });
    } else if (state.mode === "video") {
      const res = await fetch("/api/generate/video", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ prompt, model, style: els.styleSelect.value, aspect: els.aspectSelect.value, attachments }), signal });
      const data = await res.json();
      if (!res.ok) throw new Error(data.error || "Video generation failed");
      conv.messages.push({ role: "assistant", content: `Video rendered: ${data.storyboard?.title || prompt}`, media: { url: data.url, kind: "video", name: data.name, meta: data.meta, storyboard: data.storyboard }, model, ts: Date.now() });
    } else {
      const res = await fetch("/api/chat", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ model, effort, computerAccess: state.computerAccess, messages: conv.messages.map((m) => ({ role: m.role, content: m.content || "" })), attachments }), signal });
      const data = await res.json();
      if (!res.ok) throw new Error(data.error || "Chat request failed");
      conv.messages.push({ role: "assistant", content: data.text || "(Empty response)", thinking: data.thinking || "", effort: data.effort || effort, actions: data.actions || [], model: data.model || model, fallback: data.usedFallback, latencyMs: data.latencyMs, ts: Date.now() });
      if (data.createdSkill) showToast(`New skill created: ${data.createdSkill.name}`);
    }
  } catch (err) {
    if (err && err.name === "AbortError") {
      conv.messages.push({ role: "assistant", content: "Stopped.", model, ts: Date.now() });
      showToast("Generation stopped");
    } else {
      conv.messages.push({ role: "assistant", content: `Error: ${err.message}`, model, ts: Date.now() });
    }
  } finally {
    working.stop();
    state.abortCtrl = null;
    state.busy = false;
    els.sendBtn.disabled = false;
    updateComposerButtons();
    saveConversations();
    renderChat();
  }
}

// ===== Providers View =====
async function loadConfigAndRenderProviders() {
  const res = await fetch("/api/config");
  state.config = await res.json();
  els.providersGrid.innerHTML = "";
  (state.config.catalogOrder || []).forEach((pid) => {
    const p = state.config.providers[pid];
    if (!p) return;
    const card = document.createElement("div");
    card.className = "provider-card" + (p.configured ? " configured" : "");
    card.innerHTML = `
      <div class="provider-card-top">
        <span class="provider-name">${p.name}</span>
        <span class="provider-badge ${p.configured ? "ok" : ""}">${p.configured ? (p.keyCount ? `${p.keyCount} key${p.keyCount > 1 ? "s" : ""}` : "Enabled") : p.category}</span>
      </div>
      ${p.requires_key ? `<input type="password" class="p-key-input" placeholder="${p.keyCount ? "Add another backup key..." : "Paste API key..."}" />` : ""}
      ${p.category !== "cloud" ? `<input type="text" class="p-url-input" value="${p.base_url || ""}" placeholder="Base URL e.g. http://127.0.0.1:11434/v1" />` : ""}
      <div class="provider-meta">${p.key_url ? `<a href="${p.key_url}" target="_blank" rel="noopener">Get key / docs →</a>` : "Custom OpenAI-compatible endpoint"}</div>
      <div class="provider-actions">
        <button class="pill-btn p-save-btn">Save</button>
        <button class="pill-btn p-test-btn">Test</button>
      </div>
      <div class="provider-result"></div>
    `;
    const resEl = card.querySelector(".provider-result");
    card.querySelector(".p-save-btn").onclick = async () => {
      const keyIn = card.querySelector(".p-key-input");
      const urlIn = card.querySelector(".p-url-input");
      const payload = { providerUpdate: { id: pid, enabled: true } };
      if (keyIn && keyIn.value.trim()) payload.providerUpdate.addKey = keyIn.value.trim();
      if (urlIn) payload.providerUpdate.base_url = urlIn.value.trim();
      const r = await fetch("/api/config", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload) });
      if (r.ok) {
        showToast(`${p.name} saved!`);
        await loadStatus();
        loadConfigAndRenderProviders();
      }
    };
    card.querySelector(".p-test-btn").onclick = async () => {
      resEl.className = "provider-result";
      resEl.textContent = "Testing...";
      const r = await fetch("/api/provider/test", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ id: pid }) });
      const d = await r.json();
      if (d.ok) {
        resEl.className = "provider-result ok";
        resEl.textContent = `✓ Connected · ${d.modelsCount} models · ${d.latencyMs}ms`;
      } else {
        resEl.className = "provider-result err";
        resEl.textContent = `✕ ${d.error || "Failed"}`;
      }
    };
    els.providersGrid.appendChild(card);
  });
}

// ===== Routing & Fallback View =====
function fillSelect(sel, allowEmpty = false, current = "") {
  sel.innerHTML = allowEmpty ? `<option value="">Use Default Model</option>` : "";
  state.models.forEach((m) => {
    const opt = document.createElement("option");
    opt.value = m.id; opt.textContent = m.id;
    sel.appendChild(opt);
  });
  if (current) sel.value = current;
}

function renderFallbackList() {
  els.fallbackList.innerHTML = "";
  if (!state.fallbacks.length) {
    els.fallbackList.innerHTML = `<div style="color:#6f7282;font-size:12.5px;">No fallback models added yet.</div>`;
    return;
  }
  state.fallbacks.forEach((fb, i) => {
    const row = document.createElement("div");
    row.className = "fallback-row";
    row.innerHTML = `<span>${i + 1}. ${fb}</span><button class="fallback-rm" title="Remove">×</button>`;
    row.querySelector(".fallback-rm").onclick = () => { state.fallbacks.splice(i, 1); renderFallbackList(); };
    els.fallbackList.appendChild(row);
  });
}

async function loadRoutingView() {
  await loadStatus();
  const r = await fetch("/api/config");
  const cfg = await r.json();
  const rt = cfg.routing || {};
  fillSelect(els.routeDefault, false, rt.default_model || "");
  fillSelect(els.routeOpus, true, rt.model_opus || "");
  fillSelect(els.routeSonnet, true, rt.model_sonnet || "");
  fillSelect(els.routeHaiku, true, rt.model_haiku || "");
  fillSelect(els.fallbackAddSelect, false, state.models[0]?.id || "");
  els.routeEffort.value = rt.reasoning_effort || "auto";
  if (els.effortSelect && ["low", "medium", "high", "advanced", "extraordinary"].includes(rt.reasoning_effort)) {
    state.effort = rt.reasoning_effort;
    els.effortSelect.value = rt.reasoning_effort;
    localStorage.setItem("fcc_effort", rt.reasoning_effort);
  }
  state.fallbacks = Array.isArray(rt.fallbacks) ? [...rt.fallbacks] : [];
  renderFallbackList();
}

// ===== Stats / API View =====
async function loadStats() {
  const r = await fetch("/api/stats");
  const st = await r.json();
  els.statsGrid.innerHTML = `
    <div class="stat-tile"><span>Total Requests</span><strong>${st.requests}</strong></div>
    <div class="stat-tile"><span>Successful</span><strong style="color:#34d399">${st.successes}</strong></div>
    <div class="stat-tile"><span>Fallbacks Saved</span><strong style="color:#fbbf24">${st.fallbacksUsed}</strong></div>
    <div class="stat-tile"><span>Avg Latency</span><strong>${st.avgLatencyMs} ms</strong></div>
  `;
  els.recentRequestsList.innerHTML = "";
  if (!st.recent?.length) {
    els.recentRequestsList.innerHTML = `<div style="color:#6f7282;">No gateway requests recorded yet.</div>`;
    return;
  }
  st.recent.forEach((item) => {
    const row = document.createElement("div");
    row.className = "recent-row " + (item.ok ? "ok" : "err");
    row.innerHTML = `<span>${item.provider} / ${item.model}${item.fallback ? " (fallback)" : ""}</span><span>${item.ok ? `${item.latencyMs}ms` : item.error}</span>`;
    els.recentRequestsList.appendChild(row);
  });
}

async function loadGallery() {
  els.galleryGrid.innerHTML = "<div style='color:#9b9ead'>Loading assets...</div>";
  try {
    const res = await fetch("/api/assets");
    const data = await res.json();
    const assets = data.assets || [];
    els.galleryGrid.innerHTML = "";
    if (!assets.length) { els.galleryGrid.innerHTML = "<div style='color:#9b9ead'>No photos or videos yet.</div>"; return; }
    assets.forEach((a) => {
      const item = document.createElement("div");
      item.className = "gallery-item";
      const el = document.createElement(a.kind === "video" ? "video" : "img");
      el.src = a.url; if (a.kind === "video") el.muted = true;
      el.onclick = () => openLightbox(a.url, a.kind);
      const meta = document.createElement("div");
      meta.className = "gallery-item-meta";
      meta.innerHTML = `<span>${a.source} · ${a.kind}</span><a class="dl-link" href="${a.url}?dl=1">Download</a>`;
      item.append(el, meta);
      els.galleryGrid.appendChild(item);
    });
  } catch (_) { els.galleryGrid.innerHTML = "<div style='color:#f87171'>Failed to load gallery.</div>"; }
}

// ===== 1-Click Auto Setup Modal =====
function updateSetupHint() {
  const pid = els.setupProvider.value;
  const isLocal = pid === "ollama";
  els.setupKeyWrap.classList.toggle("hidden", isLocal);
  if (isLocal) {
    els.setupHint.textContent = "Make sure Ollama is running locally (http://127.0.0.1:11434) — no API key needed!";
  } else {
    const [label, url] = PROVIDER_KEY_LINKS[pid] || ["provider dashboard", "#"];
    els.setupHint.innerHTML = `Get a free API key at <a href="${url}" target="_blank" rel="noopener">${label}</a>`;
  }
}

async function runAutoSetup() {
  const provider = els.setupProvider.value;
  const apiKey = els.setupApiKey.value.trim();
  els.runSetupBtn.disabled = true;
  els.runSetupBtn.textContent = "Setting up...";
  els.setupSteps.classList.remove("hidden");
  els.setupSteps.innerHTML = `<div class="setup-step-row"><span class="spinner" style="display:inline-block;vertical-align:middle;margin-right:8px;"></span>Connecting provider &amp; benchmarking fastest model...</div>`;
  try {
    const res = await fetch("/api/setup", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ provider, apiKey }) });
    const data = await res.json();
    const html = (data.steps || []).map((s) => `<div class="setup-step-row ${s.status}">${s.status === "ok" ? "✓" : "!"} ${s.label}</div>`).join("");
    if (!res.ok || !data.ok) {
      els.setupSteps.innerHTML = html + `<div class="setup-step-row err">✕ ${data.error || "Setup failed"}</div>`;
    } else {
      els.setupSteps.innerHTML = html + `<div class="setup-step-row ok"><strong>All set! Ready to chat, generate &amp; proxy APIs.</strong></div>`;
      els.setupApiKey.value = "";
      await loadStatus();
      showToast("Auto Setup complete!");
    }
  } catch (err) {
    els.setupSteps.innerHTML = `<div class="setup-step-row err">✕ ${err.message}</div>`;
  } finally {
    els.runSetupBtn.disabled = false;
    els.runSetupBtn.textContent = "Auto Setup Now";
  }
}

// ===== PC Control View =====
async function loadPcStatus() {
  try {
    const r = await fetch("/api/pc/status");
    const st = await r.json();
    const bat = st.battery ? `${st.battery.percent}%${st.battery.pluggedIn ? " ⚡" : ""}` : "AC / Desktop";
    els.pcStatsGrid.innerHTML = `
      <div class="stat-tile"><span>CPU Usage</span><strong>${st.cpuPercent}%</strong></div>
      <div class="stat-tile"><span>RAM Used</span><strong>${st.ramUsedGB}/${st.ramTotalGB} GB</strong></div>
      <div class="stat-tile"><span>Disk Free (C:)</span><strong>${st.diskFreeGB} GB</strong></div>
      <div class="stat-tile"><span>Battery / Uptime</span><strong style="font-size:17px">${bat} · ${st.uptime}</strong></div>
    `;
  } catch (_) {}
}

function appendPcLog(res) {
  const row = document.createElement("div");
  row.className = "recent-row " + (res.ok ? "ok" : "err");
  const text = `<span>${res.ok ? "✓" : "✕"} ${res.summary || res.action}</span>`;
  row.innerHTML = res.url ? `${text}<a class="dl-link" href="${res.url}" target="_blank">View</a>` : text;
  if (els.pcActionLog.textContent.includes("Run a quick action")) els.pcActionLog.innerHTML = "";
  els.pcActionLog.prepend(row);
}

// ===== Connect Apps View =====
async function loadApps() {
  const r = await fetch("/api/apps");
  const data = await r.json();
  els.appsGrid.innerHTML = "";
  (data.apps || []).forEach((app) => {
    const card = document.createElement("div");
    card.className = "provider-card" + (app.enabled && app.configured ? " configured" : "");
    const fieldsHtml = (app.fields || []).map((f) =>
      `<input type="${f.secret ? "password" : "text"}" data-key="${f.key}" placeholder="${app.config?.[f.key] || f.placeholder || f.label}" />`
    ).join("");
    card.innerHTML = `
      <div class="provider-card-top">
        <span class="provider-name">${app.icon} ${app.name}</span>
        <label class="toggle-switch" title="Enable/Disable">
          <input type="checkbox" class="app-toggle" ${app.enabled ? "checked" : ""} />
          <span class="toggle-slider"></span>
        </label>
      </div>
      <div class="skill-desc">${app.desc}</div>
      ${fieldsHtml}
      <div class="provider-actions">
        <button class="pill-btn app-save-btn">Save</button>
        <button class="pill-btn app-test-btn">${app.category === "local" ? "Launch" : "Test"}</button>
      </div>
      <div class="provider-result"></div>
    `;
    const toggle = card.querySelector(".app-toggle");
    const resEl = card.querySelector(".provider-result");
    toggle.onchange = async () => {
      await fetch("/api/apps", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ id: app.id, enabled: toggle.checked }) });
      showToast(`${app.name} ${toggle.checked ? "enabled" : "disabled"}`);
    };
    card.querySelector(".app-save-btn").onclick = async () => {
      const cfg = {};
      card.querySelectorAll("input[data-key]").forEach((inp) => { if (inp.value.trim()) cfg[inp.dataset.key] = inp.value.trim(); });
      const rr = await fetch("/api/apps", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ id: app.id, enabled: true, config: cfg }) });
      if (rr.ok) { showToast(`${app.name} saved!`); loadApps(); }
    };
    card.querySelector(".app-test-btn").onclick = async () => {
      resEl.className = "provider-result"; resEl.textContent = "Running...";
      const rr = await fetch("/api/apps/test", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ id: app.id }) });
      const d = await rr.json();
      resEl.className = "provider-result " + (d.ok ? "ok" : "err");
      resEl.textContent = (d.ok ? "✓ " : "✕ ") + (d.summary || d.error || "Done");
    };
    els.appsGrid.appendChild(card);
  });
}

// ===== Skills View =====
async function loadSkills() {
  const r = await fetch("/api/skills");
  const data = await r.json();
  els.skillsGrid.innerHTML = "";
  (data.skills || []).forEach((sk) => {
    const card = document.createElement("div");
    card.className = "skill-card" + (sk.enabled ? " enabled" : "");
    const tags = (sk.triggers || []).slice(0, 4).map((t) => `<span class="skill-tag">#${t}</span>`).join("");
    const ex = (sk.examples || [])[0] || "";
    card.innerHTML = `
      <div class="skill-card-top">
        <div class="skill-title"><span>${sk.icon || "✨"}</span><span>${sk.name}</span></div>
        <label class="toggle-switch" title="Active / Inactive">
          <input type="checkbox" class="sk-toggle" ${sk.enabled ? "checked" : ""} />
          <span class="toggle-slider"></span>
        </label>
      </div>
      <div class="skill-desc">${sk.description || ""}</div>
      <div class="skill-tags">${tags}</div>
      <div class="skill-actions">
        ${ex ? `<button class="pill-btn sk-use-btn">Try in Chat</button>` : `<span></span>`}
        ${sk.builtin ? `<span class="provider-badge">Built-in</span>` : `<button class="pill-btn sk-del-btn" style="color:#f87171">Delete</button>`}
      </div>
    `;
    const tgl = card.querySelector(".sk-toggle");
    tgl.onchange = async () => {
      await fetch("/api/skills/toggle", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ slug: sk.slug, enabled: tgl.checked }) });
      card.classList.toggle("enabled", tgl.checked);
      showToast(`${sk.name} ${tgl.checked ? "activated" : "paused"}`);
    };
    const useBtn = card.querySelector(".sk-use-btn");
    if (useBtn) useBtn.onclick = () => { showView("chat"); setMode("chat"); els.promptInput.value = ex; els.promptInput.focus(); };
    const delBtn = card.querySelector(".sk-del-btn");
    if (delBtn) delBtn.onclick = async () => {
      await fetch("/api/skills/delete", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ slug: sk.slug }) });
      showToast(`Deleted ${sk.name}`);
      loadSkills();
    };
    els.skillsGrid.appendChild(card);
  });
}

// ===== Events =====
els.toggleSidebarBtn.onclick = () => els.sidebar.classList.toggle("collapsed");
els.newChatBtn.onclick = createConversation;
els.navChatBtn.onclick = () => showView("chat");
els.navStudioBtn.onclick = () => showView("studio");
els.navAppsBtn.onclick = () => showView("apps");

async function loadRealisticStatus() {
  if (els.studioActiveSkillsChip) {
    try {
      const sr = await fetch("/api/skills");
      const sd = await sr.json();
      const active = (sd.skills || []).filter((s) => s.enabled).map((s) => s.name);
      els.studioActiveSkillsChip.textContent = active.length
        ? `Skills ON (${active.length}): ${active.slice(0, 2).join(", ")}${active.length > 2 ? "…" : ""}`
        : "Skills ON: None";
    } catch (_) {}
  }
  if (!els.realisticStatusChip) return;
  try {
    const r = await fetch("/api/studio/realistic-status");
    const d = await r.json();
    els.realisticStatusChip.textContent = d.configured
      ? `Ready (${d.activeProvider})`
      : `Not Configured · ~$${d.estimate60s?.estimatedTotalUSD || "4.80"}/60s`;
  } catch (_) {}
}
if (els.saveRealisticKeyBtn) {
  els.saveRealisticKeyBtn.onclick = async () => {
    const apiKey = (els.realisticApiKey?.value || "").trim();
    const provider = els.realisticProviderSel?.value || "fal";
    if (!apiKey) { showToast("Paste a Fal.ai or Replicate API key first"); return; }
    const r = await fetch("/api/studio/realistic-config", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ provider, apiKey }),
    });
    const d = await r.json();
    if (r.ok && d.ok) {
      els.realisticApiKey.value = "";
      showToast(`Mode B configured (${provider})`);
      loadRealisticStatus();
    } else {
      showToast(d.error || "Failed to save key");
    }
  };
}

async function loadStudioMemory() {
  loadRealisticStatus();
  if (!els.studioMemoryBox) return;
  try {
    const [cr, jr] = await Promise.all([fetch("/api/studio/characters"), fetch("/api/studio/jobs")]);
    const cd = await cr.json();
    const jd = await jr.json();
    const chars = cd.characters || [];
    const jobs = jd.jobs || [];
    const rows = [];
    if (chars.length) {
      rows.push(`<div class="recent-row ok"><span><strong>Saved Characters (${chars.length})</strong></span><span>${chars.map((c) => c.name).join(", ")}</span></div>`);
    }
    jobs.slice(0, 6).forEach((j) => {
      const ev = j.evaluation ? ` · Score ${j.evaluation.overallScore}/100 (${j.evaluation.grade})` : "";
      rows.push(`<div class="recent-row ${j.status === "completed" ? "ok" : ""}"><span>${j.mode.toUpperCase()} · ${j.targetDuration}s · ${j.status}${ev}</span><span>${j.outputUrl ? `<a class="dl-link" href="${j.outputUrl}" target="_blank">Play</a>` : `${j.percent || 0}%`}</span></div>`);
    });
    els.studioMemoryBox.innerHTML = rows.length ? rows.join("") : `<div style="color:#6f7282;">No saved characters or production jobs yet.</div>`;
  } catch (_) {}
}
if (els.refreshStudioMemBtn) els.refreshStudioMemBtn.onclick = loadStudioMemory;

// ===== Video Studio Production Handler =====
els.studioRenderBtn.onclick = async () => {
  const script = els.studioScript.value.trim();
  if (!script) { showToast("Please write a story or script first"); return; }
  els.studioRenderBtn.disabled = true;
  els.studioRenderBtn.textContent = "Producing...";
  els.studioProgressWrap.classList.remove("hidden");
  els.studioResultCard.classList.add("hidden");
  els.studioProgressText.textContent = "Starting AI Story Director...";
  els.studioProgressBar.style.width = "12%";

  const poll = setInterval(async () => {
    try {
      const pr = await fetch("/api/studio/progress");
      const pd = await pr.json();
      els.studioProgressText.textContent = pd.stage || "Rendering...";
      els.studioProgressBar.style.width = (pd.percent || 30) + "%";
    } catch (_) {}
  }, 1500);

  try {
    const r = await fetch("/api/studio/render", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        script,
        duration: Number(els.studioDuration.value || 60),
        language: els.studioLanguage.value,
        style: els.studioStyle.value,
        aspect: els.studioAspect.value,
        model: els.modelSelect.value,
      }),
    });
    const d = await r.json();
    if (!r.ok || !d.ok) throw new Error(d.error || "Production failed");
    els.studioProgressText.textContent = "Complete!";
    els.studioProgressBar.style.width = "100%";
    els.studioPreviewVideo.src = d.url;
    els.studioDownloadLink.href = d.url + "?dl=1";
    if (d.subtitleUrl && els.studioSrtLink) {
      els.studioSrtLink.href = d.subtitleUrl + "?dl=1";
      els.studioSrtLink.classList.remove("hidden");
    }
    const qc = d.qc || {};
    const ev = d.evaluation || {};
    const cont = d.continuity || {};
    els.studioQcBox.innerHTML = `
      <div class="recent-row ${qc.passed ? "ok" : "err"}"><span><strong>Autonomous QC Grade</strong></span><span>${ev.overallScore || 0}/100 (${ev.grade || "?"}) · ${qc.passed ? "✓ PASSED" : "⚠ ISSUES"}</span></div>
      <div class="recent-row ok"><span>Duration (FFprobe)</span><span>${qc.actualDuration}s / target ${qc.targetDuration}s</span></div>
      <div class="recent-row ok"><span>Continuity Auto-Fixes</span><span>${(cont.autoFixes || []).length} applied</span></div>
      <div class="recent-row ok"><span>Environments &amp; Cast</span><span>${(qc.environments || []).join(", ")} · ${(qc.characters || []).join(", ")}</span></div>
    `;
    loadStudioMemory();
    els.studioResultCard.classList.remove("hidden");
    showToast(`Video ready (${qc.actualDuration}s)!`);
  } catch (err) {
    els.studioProgressText.textContent = "Error: " + err.message;
    showToast("Error: " + err.message);
  } finally {
    clearInterval(poll);
    els.studioRenderBtn.disabled = false;
    els.studioRenderBtn.textContent = "🎬 Produce Cinematic Video";
  }
};
els.navSkillsBtn.onclick = () => showView("skills");
els.navProvidersBtn.onclick = () => showView("providers");
els.navRoutingBtn.onclick = () => showView("routing");
els.navApiBtn.onclick = () => showView("api");
els.navGalleryBtn.onclick = () => showView("gallery");
els.refreshAppsBtn.onclick = loadApps;
els.refreshSkillsBtn.onclick = loadSkills;
els.createSkillBtn.onclick = async () => {
  const name = els.newSkillName.value.trim();
  const description = els.newSkillDesc.value.trim();
  if (!name || !description) { showToast("Enter both Skill Name and Description"); return; }
  els.createSkillBtn.disabled = true;
  els.createSkillBtn.textContent = "Generating...";
  try {
    const r = await fetch("/api/skills/create", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ name, description, model: els.modelSelect.value }) });
    const d = await r.json();
    if (r.ok && d.ok) {
      els.newSkillName.value = ""; els.newSkillDesc.value = "";
      showToast(`Skill created: ${d.skill.name}`);
      loadSkills();
    } else showToast(d.error || "Failed to create skill");
  } finally {
    els.createSkillBtn.disabled = false;
    els.createSkillBtn.textContent = "✨ Generate Skill";
  }
};
els.importGithubSkillBtn.onclick = async () => {
  const url = els.githubSkillUrl.value.trim();
  if (!url) { showToast("Paste a GitHub repo URL first"); return; }
  els.importGithubSkillBtn.disabled = true;
  els.importGithubSkillBtn.textContent = "Importing...";
  try {
    const r = await fetch("/api/skills/import-github", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ url, model: els.modelSelect.value }) });
    const d = await r.json();
    if (r.ok && d.ok) {
      els.githubSkillUrl.value = "";
      showToast(`Imported skill: ${d.skill.name}`);
      loadSkills();
    } else showToast(d.error || "Import failed");
  } finally {
    els.importGithubSkillBtn.disabled = false;
    els.importGithubSkillBtn.textContent = "📦 Import Repo";
  }
};
els.refreshProvidersBtn.onclick = async () => { await loadStatus(); loadConfigAndRenderProviders(); showToast("Models refreshed"); };
els.refreshStatsBtn.onclick = loadStats;
els.refreshGalleryBtn.onclick = loadGallery;

els.addFallbackBtn.onclick = () => {
  const val = els.fallbackAddSelect.value;
  if (val && !state.fallbacks.includes(val)) { state.fallbacks.push(val); renderFallbackList(); }
};
els.saveRoutingBtn.onclick = async () => {
  const routing = {
    default_model: els.routeDefault.value,
    model_opus: els.routeOpus.value,
    model_sonnet: els.routeSonnet.value,
    model_haiku: els.routeHaiku.value,
    reasoning_effort: els.routeEffort.value,
    fallbacks: state.fallbacks,
  };
  const r = await fetch("/api/config", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ routing }) });
  if (r.ok) { showToast("Routing & fallback chain saved!"); loadStatus(); }
};

document.querySelectorAll(".copy-btn").forEach((btn) => {
  btn.onclick = () => {
    const target = document.getElementById(btn.dataset.copy);
    if (target) { navigator.clipboard.writeText(target.textContent); showToast("Copied!"); }
  };
});

els.uploadBtn.onclick = () => els.fileInput.click();
els.fileInput.onchange = (e) => { uploadFiles(e.target.files); e.target.value = ""; };
els.modelSelect.onchange = () => { state.selectedModel = els.modelSelect.value; };
if (els.effortSelect) {
  els.effortSelect.value = state.effort || "medium";
  els.effortSelect.onchange = () => {
    state.effort = els.effortSelect.value;
    localStorage.setItem("fcc_effort", state.effort);
    if (els.routeEffort) els.routeEffort.value = state.effort;
    showToast(`🧠 Thinking effort: ${state.effort.toUpperCase()}`);
  };
}
els.modeSwitch.querySelectorAll(".mode-btn").forEach((b) => { b.onclick = () => setMode(b.dataset.mode); });
els.computerToggle.onclick = () => {
  state.computerAccess = !state.computerAccess;
  els.computerToggle.classList.toggle("active", state.computerAccess);
  els.promptInput.placeholder = state.computerAccess
    ? "Computer access ON — create/edit/move files, install software, test websites..."
    : "Ask anything, or turn ON Computer to control your PC...";
  showToast(state.computerAccess ? "🖥️ Computer access ON" : "Computer access OFF");
};
function updateComposerButtons() {
  const hasContent = els.promptInput.value.trim().length > 0 || state.pendingAttachments.length > 0;
  const showStop = state.busy;
  els.sendBtn.classList.toggle("hidden", !showStop && !hasContent);
  els.sendBtn.classList.toggle("is-stop", showStop);
  els.sendBtn.disabled = false;
  els.sendBtn.title = showStop ? "Stop generating" : "Send";
  els.sendBtn.setAttribute("aria-label", showStop ? "Stop generating" : "Send message");
  els.voiceLiveBtn.classList.toggle("hidden", showStop || hasContent);
}

els.sendBtn.onclick = () => {
  if (state.busy) stopGeneration();
  else handleSend();
};
els.promptInput.addEventListener("keydown", (e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); handleSend(); } });
els.promptInput.addEventListener("input", () => {
  els.promptInput.style.height = "auto";
  els.promptInput.style.height = Math.min(140, els.promptInput.scrollHeight) + "px";
  updateComposerButtons();
});

// ===== Dictation Mic (fills promptInput) =====
const SpeechRec = window.SpeechRecognition || window.webkitSpeechRecognition;
let dictRec = null;
let dictActive = false;

els.micBtn.onclick = () => {
  if (!SpeechRec) { showToast("Speech recognition requires Chrome or Edge"); return; }
  if (dictActive && dictRec) { dictRec.stop(); return; }
  dictRec = new SpeechRec();
  dictRec.lang = "en-IN";
  dictRec.interimResults = true;
  dictRec.continuous = false;
  const base = els.promptInput.value.trim();
  dictRec.onstart = () => { dictActive = true; els.micBtn.classList.add("listening"); };
  dictRec.onresult = (e) => {
    let txt = "";
    for (let i = 0; i < e.results.length; i++) txt += e.results[i][0].transcript;
    els.promptInput.value = (base ? base + " " : "") + txt;
    els.promptInput.style.height = "auto";
    els.promptInput.style.height = Math.min(140, els.promptInput.scrollHeight) + "px";
    updateComposerButtons();
  };
  dictRec.onerror = () => { dictActive = false; els.micBtn.classList.remove("listening"); };
  dictRec.onend = () => { dictActive = false; els.micBtn.classList.remove("listening"); };
  dictRec.start();
};

// ===== Sparkled Sphere Live Voice Mode =====
const voice = {
  open: false,
  muted: false,
  mode: "idle", // listening | thinking | speaking
  rafId: 0,
  audioCtx: null,
  analyser: null,
  stream: null,
  rec: null,
  level: 0,
  particles: [],
};

function initSphereParticles() {
  voice.particles = [];
  const count = 420;
  for (let i = 0; i < count; i++) {
    // Fibonacci sphere distribution
    const phi = Math.acos(1 - (2 * (i + 0.5)) / count);
    const theta = Math.PI * (1 + Math.sqrt(5)) * i;
    voice.particles.push({
      phi,
      theta,
      size: 1.0 + Math.random() * 2.1,
      sparkle: Math.random() > 0.86,
      phase: Math.random() * Math.PI * 2,
      hue: Math.random() > 0.45 ? "rgba(130, 175, 255," : Math.random() > 0.5 ? "rgba(186, 150, 255," : "rgba(255, 255, 255,",
    });
  }
}

function drawSparkledSphere(t) {
  const canvas = els.voiceSphereCanvas;
  if (!canvas || !voice.open) return;
  const dpr = window.devicePixelRatio || 1;
  const w = window.innerWidth;
  const h = window.innerHeight;
  if (canvas.width !== w * dpr || canvas.height !== h * dpr) {
    canvas.width = w * dpr;
    canvas.height = h * dpr;
  }
  const ctx = canvas.getContext("2d");
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  ctx.clearRect(0, 0, w, h);

  // Audio level reactivity
  let targetLevel = 0;
  if (voice.analyser && !voice.muted) {
    const arr = new Uint8Array(voice.analyser.frequencyBinCount);
    voice.analyser.getByteFrequencyData(arr);
    let sum = 0;
    for (let i = 0; i < arr.length; i++) sum += arr[i];
    targetLevel = Math.min(1, sum / (arr.length * 80));
  } else if (voice.mode === "speaking") {
    targetLevel = 0.28 + 0.22 * Math.abs(Math.sin(t * 0.008));
  } else if (voice.mode === "thinking") {
    targetLevel = 0.14 + 0.08 * Math.sin(t * 0.005);
  }
  voice.level += (targetLevel - voice.level) * 0.14;

  const cx = w / 2;
  const cy = h * 0.40;
  const baseR = Math.min(w, h) * 0.18;
  const radius = baseR * (1 + voice.level * 0.28 + 0.03 * Math.sin(t * 0.0022));

  // Core soft radial glow
  const glow = ctx.createRadialGradient(cx, cy, radius * 0.1, cx, cy, radius * 1.9);
  if (voice.mode === "thinking") {
    glow.addColorStop(0, "rgba(192, 132, 252, 0.42)");
    glow.addColorStop(0.5, "rgba(91, 140, 255, 0.16)");
  } else if (voice.mode === "speaking") {
    glow.addColorStop(0, "rgba(96, 165, 250, 0.5)");
    glow.addColorStop(0.5, "rgba(167, 139, 250, 0.2)");
  } else {
    glow.addColorStop(0, "rgba(120, 170, 255, 0.35)");
    glow.addColorStop(0.5, "rgba(139, 92, 246, 0.12)");
  }
  glow.addColorStop(1, "rgba(0, 0, 0, 0)");
  ctx.fillStyle = glow;
  ctx.beginPath();
  ctx.arc(cx, cy, radius * 1.9, 0, Math.PI * 2);
  ctx.fill();

  // Pulsing halo ring
  ctx.strokeStyle = `rgba(170, 200, 255, ${0.14 + voice.level * 0.25})`;
  ctx.lineWidth = 1.4;
  ctx.beginPath();
  ctx.arc(cx, cy, radius * 1.18, 0, Math.PI * 2);
  ctx.stroke();

  // Rotating 3D sparkled particle sphere
  const speed = voice.mode === "thinking" ? 0.0014 : voice.mode === "speaking" ? 0.001 : 0.00045;
  const rotY = t * speed;
  const rotX = Math.sin(t * 0.0003) * 0.35;
  const cosY = Math.cos(rotY), sinY = Math.sin(rotY);
  const cosX = Math.cos(rotX), sinX = Math.sin(rotX);

  const projected = [];
  for (const p of voice.particles) {
    const wave = 1 + Math.sin(p.phi * 5 + t * 0.003 + p.phase) * (0.04 + voice.level * 0.16);
    const r = radius * wave;
    let x = r * Math.sin(p.phi) * Math.cos(p.theta);
    let y = r * Math.cos(p.phi);
    let z = r * Math.sin(p.phi) * Math.sin(p.theta);
    // Rotate Y
    const x1 = x * cosY - z * sinY;
    const z1 = x * sinY + z * cosY;
    // Rotate X
    const y2 = y * cosX - z1 * sinX;
    const z2 = y * sinX + z1 * cosX;
    projected.push({ sx: cx + x1, sy: cy + y2, z: z2, p });
  }
  projected.sort((a, b) => a.z - b.z);

  for (const pt of projected) {
    const depth = (pt.z / radius + 1) * 0.5; // 0..1
    const twinkle = 0.55 + 0.45 * Math.sin(t * 0.006 + pt.p.phase);
    const alpha = (0.14 + depth * 0.8) * (pt.p.sparkle ? twinkle : 0.9);
    const sz = pt.p.size * (0.55 + depth * 0.75) * (pt.p.sparkle ? 1.35 : 1);
    ctx.fillStyle = `${pt.p.hue}${alpha.toFixed(3)})`;
    ctx.beginPath();
    ctx.arc(pt.sx, pt.sy, sz, 0, Math.PI * 2);
    ctx.fill();

    // 4-point sparkle star on selected bright front particles
    if (pt.p.sparkle && depth > 0.62 && twinkle > 0.72) {
      const len = sz * 3.1;
      ctx.strokeStyle = `rgba(255, 255, 255, ${(alpha * 0.85).toFixed(3)})`;
      ctx.lineWidth = 1;
      ctx.beginPath();
      ctx.moveTo(pt.sx - len, pt.sy); ctx.lineTo(pt.sx + len, pt.sy);
      ctx.moveTo(pt.sx, pt.sy - len); ctx.lineTo(pt.sx, pt.sy + len);
      ctx.stroke();
    }
  }

  voice.rafId = requestAnimationFrame(drawSparkledSphere);
}

function setVoiceState(mode, text) {
  voice.mode = mode;
  els.voiceStatePill.textContent = mode === "thinking" ? "Thinking..." : mode === "speaking" ? "Speaking..." : voice.muted ? "Paused" : "Listening...";
  if (text) els.voiceTranscript.textContent = text;
}

function startLiveRecognition() {
  if (!voice.open || voice.muted || !SpeechRec) return;
  try { if (voice.rec) voice.rec.abort(); } catch (_) {}
  const rec = new SpeechRec();
  rec.lang = "en-IN";
  rec.interimResults = true;
  rec.continuous = false;
  let finalTxt = "";
  rec.onstart = () => setVoiceState("listening");
  rec.onresult = (e) => {
    let interim = "";
    for (let i = e.resultIndex; i < e.results.length; i++) {
      const t = e.results[i][0].transcript;
      if (e.results[i].isFinal) finalTxt += t;
      else interim += t;
    }
    els.voiceTranscript.textContent = (finalTxt + interim).trim() || "Listening...";
  };
  rec.onend = async () => {
    if (!voice.open || voice.muted) return;
    const prompt = finalTxt.trim();
    if (!prompt) { setTimeout(startLiveRecognition, 250); return; }
    setVoiceState("thinking", `"${prompt}"`);
    const conv = getActiveConv() || createConversation();
    conv.messages.push({ role: "user", content: prompt, ts: Date.now() });
    try {
      const model = els.modelSelect.value || state.selectedModel;
      const effort = (els.effortSelect && els.effortSelect.value) || state.effort || "medium";
      const res = await fetch("/api/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ model, effort, computerAccess: state.computerAccess, messages: conv.messages.map((m) => ({ role: m.role, content: m.content || "" })), attachments: [] }),
      });
      const data = await res.json();
      const reply = (data.text || "Done.").slice(0, 600);
      conv.messages.push({ role: "assistant", content: data.text || reply, actions: data.actions || [], model: data.model || model, ts: Date.now() });
      saveConversations();
      renderChat();
      if (!voice.open) return;
      setVoiceState("speaking", reply);
      if (window.speechSynthesis) {
        window.speechSynthesis.cancel();
        const utt = new SpeechSynthesisUtterance(reply);
        utt.lang = "en-IN";
        utt.rate = 1.03;
        utt.onend = () => { if (voice.open && !voice.muted) startLiveRecognition(); };
        utt.onerror = () => { if (voice.open && !voice.muted) startLiveRecognition(); };
        window.speechSynthesis.speak(utt);
      } else {
        setTimeout(() => { if (voice.open && !voice.muted) startLiveRecognition(); }, 1200);
      }
    } catch (err) {
      setVoiceState("listening", "Error: " + err.message);
      setTimeout(() => { if (voice.open && !voice.muted) startLiveRecognition(); }, 1500);
    }
  };
  rec.onerror = () => { if (voice.open && !voice.muted && voice.mode === "listening") setTimeout(startLiveRecognition, 600); };
  voice.rec = rec;
  try { rec.start(); } catch (_) {}
}

async function openLiveVoice() {
  voice.open = true;
  voice.muted = false;
  els.voiceMuteBtn.classList.remove("muted");
  els.voiceOverlay.classList.remove("hidden");
  initSphereParticles();
  setVoiceState("listening", "Say anything — I'm listening...");
  try {
    voice.stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    voice.audioCtx = new (window.AudioContext || window.webkitAudioContext)();
    const src = voice.audioCtx.createMediaStreamSource(voice.stream);
    voice.analyser = voice.audioCtx.createAnalyser();
    voice.analyser.fftSize = 256;
    src.connect(voice.analyser);
  } catch (_) {}
  cancelAnimationFrame(voice.rafId);
  voice.rafId = requestAnimationFrame(drawSparkledSphere);
  if (SpeechRec) startLiveRecognition();
  else els.voiceTranscript.textContent = "Speech recognition works best in Chrome or Edge.";
}

function closeLiveVoice() {
  voice.open = false;
  els.voiceOverlay.classList.add("hidden");
  cancelAnimationFrame(voice.rafId);
  try { if (voice.rec) voice.rec.abort(); } catch (_) {}
  try { if (window.speechSynthesis) window.speechSynthesis.cancel(); } catch (_) {}
  try { if (voice.stream) voice.stream.getTracks().forEach((tr) => tr.stop()); } catch (_) {}
  try { if (voice.audioCtx) voice.audioCtx.close(); } catch (_) {}
  voice.stream = null; voice.audioCtx = null; voice.analyser = null;
}

els.voiceLiveBtn.onclick = openLiveVoice;
els.voiceCloseBtn.onclick = closeLiveVoice;
els.voiceMuteBtn.onclick = () => {
  voice.muted = !voice.muted;
  els.voiceMuteBtn.classList.toggle("muted", voice.muted);
  if (voice.muted) {
    try { if (voice.rec) voice.rec.abort(); } catch (_) {}
    try { if (window.speechSynthesis) window.speechSynthesis.cancel(); } catch (_) {}
    setVoiceState("listening", "Mic paused — click mic to resume.");
  } else {
    startLiveRecognition();
  }
};

els.lightboxClose.onclick = () => { els.lightbox.classList.add("hidden"); els.lightboxBody.innerHTML = ""; };
els.lightbox.onclick = (e) => { if (e.target === els.lightbox) els.lightboxClose.click(); };

els.openSetupBtn.onclick = () => { els.setupModal.classList.remove("hidden"); els.setupSteps.classList.add("hidden"); updateSetupHint(); };
els.closeSetupBtn.onclick = () => els.setupModal.classList.add("hidden");
els.cancelSetupBtn.onclick = () => els.setupModal.classList.add("hidden");
els.setupModal.onclick = (e) => { if (e.target === els.setupModal) els.setupModal.classList.add("hidden"); };
els.setupProvider.onchange = updateSetupHint;
els.runSetupBtn.onclick = runAutoSetup;

els.mainArea.addEventListener("dragover", (e) => { e.preventDefault(); els.dropOverlay.classList.remove("hidden"); });
els.dropOverlay.addEventListener("dragleave", () => els.dropOverlay.classList.add("hidden"));
els.dropOverlay.addEventListener("drop", (e) => { e.preventDefault(); els.dropOverlay.classList.add("hidden"); uploadFiles(e.dataTransfer.files); });

// Boot
loadStatus();
loadConversations();
