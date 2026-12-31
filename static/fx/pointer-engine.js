/**
 * FCC Studio FX — Unified Global Pointer Engine
 * ONE rAF-throttled pointermove listener writing CSS vars (--mx, --my, --nx, --ny),
 * trailing ring cursor (hover+fine only; native cursor stays visible), and click ripple.
 */
(function () {
  const canHover = window.matchMedia && window.matchMedia("(hover: hover) and (pointer: fine)").matches;
  let initialized = false;
  let rafId = 0;
  let px = window.innerWidth * 0.5;
  let py = window.innerHeight * 0.5;
  let rx = px;
  let ry = py;
  let ringEl = null;
  let ringRaf = 0;
  const listeners = new Set();

  function onPointerMove(e) {
    px = e.clientX;
    py = e.clientY;
    if (!rafId) {
      rafId = requestAnimationFrame(flush);
    }
    if (ringEl && canHover && !window.FCCPrefs?.isReduced()) {
      ringEl.classList.add("is-visible");
      const target = e.target;
      if (target && target.closest) {
        const isText = Boolean(target.closest("input[type='text'],input[type='password'],input:not([type]),textarea,[contenteditable='true']"));
        const isInteractive = !isText && Boolean(target.closest("button,a,select,[role='button'],.starter-card,.provider-card,.skill-card,.gallery-item,.conv-item"));
        ringEl.classList.toggle("is-text", isText);
        ringEl.classList.toggle("is-hover", isInteractive);
      }
    }
  }

  function flush() {
    rafId = 0;
    const w = Math.max(1, window.innerWidth);
    const h = Math.max(1, window.innerHeight);
    const nx = (px / w) * 2 - 1;
    const ny = (py / h) * 2 - 1;
    const root = document.documentElement.style;
    root.setProperty("--mx", `${px}px`);
    root.setProperty("--my", `${py}px`);
    root.setProperty("--nx", nx.toFixed(4));
    root.setProperty("--ny", ny.toFixed(4));
    listeners.forEach((fn) => fn(px, py, nx, ny));
  }

  function tickRing() {
    if (ringEl && canHover && !document.hidden && !window.FCCPrefs?.isReduced()) {
      rx += (px - rx) * 0.18;
      ry += (py - ry) * 0.18;
      ringEl.style.setProperty("--ring-x", `${rx.toFixed(1)}px`);
      ringEl.style.setProperty("--ring-y", `${ry.toFixed(1)}px`);
      if (!ringEl.classList.contains("is-down")) {
        ringEl.style.transform = `translate3d(${rx.toFixed(1)}px, ${ry.toFixed(1)}px, 0)`;
      }
    }
    ringRaf = requestAnimationFrame(tickRing);
  }

  function spawnRipple(x, y) {
    if (window.FCCPrefs?.isReduced()) return;
    const el = document.createElement("span");
    el.className = "fx-ripple";
    el.style.left = `${x}px`;
    el.style.top = `${y}px`;
    document.body.appendChild(el);
    el.addEventListener("animationend", () => el.remove(), { once: true });
    setTimeout(() => el.remove(), 650);
  }

  function onPointerDown(e) {
    if (ringEl) ringEl.classList.add("is-down");
    const target = e.target;
    if (target && target.closest && target.closest("button,.starter-card,.pill-btn,.setup-run-btn,.new-chat-btn,.mode-btn,.nav-item")) {
      spawnRipple(e.clientX, e.clientY);
    }
  }

  function onPointerUp() {
    if (ringEl) ringEl.classList.remove("is-down");
  }

  function onLeave() {
    if (ringEl) ringEl.classList.remove("is-visible");
  }

  function init() {
    if (initialized) return;
    initialized = true;
    if (canHover) {
      ringEl = document.createElement("div");
      ringEl.className = "fx-cursor-ring";
      ringEl.setAttribute("aria-hidden", "true");
      document.body.appendChild(ringEl);
      ringRaf = requestAnimationFrame(tickRing);
    }
    window.addEventListener("pointermove", onPointerMove, { passive: true });
    window.addEventListener("pointerdown", onPointerDown, { passive: true });
    window.addEventListener("pointerup", onPointerUp, { passive: true });
    document.addEventListener("mouseleave", onLeave, { passive: true });
  }

  function destroy() {
    if (!initialized) return;
    initialized = false;
    window.removeEventListener("pointermove", onPointerMove);
    window.removeEventListener("pointerdown", onPointerDown);
    window.removeEventListener("pointerup", onPointerUp);
    document.removeEventListener("mouseleave", onLeave);
    if (ringRaf) cancelAnimationFrame(ringRaf);
    if (ringEl) { ringEl.remove(); ringEl = null; }
  }

  window.FCCPointer = {
    init,
    destroy,
    subscribe: (fn) => { listeners.add(fn); return () => listeners.delete(fn); },
    getPos: () => ({ x: px, y: py }),
  };
})();
