/**
 * FCC Studio FX — Declarative Engine Bootstrap
 * Auto-binds data-fx="spotlight tilt magnetic" on existing & dynamically added DOM nodes.
 * Handles tab-visibility pausing and idle ambient slowdown.
 */
(function () {
  let mo = null;
  let idleTimer = 0;

  function bindNode(el) {
    if (!el || el.nodeType !== 1 || !el.dataset || !el.dataset.fx) return;
    const fx = el.dataset.fx.split(/\s+/);
    if (fx.includes("spotlight")) window.FCCSpotlight?.attach(el);
    if (fx.includes("magnetic")) window.FCCMagnetic?.attach(el);
    if (fx.includes("tilt")) window.FCCTilt?.attach(el);
  }

  function scan(root = document) {
    if (!root || !root.querySelectorAll) return;
    if (root.nodeType === 1 && root.dataset?.fx) bindNode(root);
    root.querySelectorAll("[data-fx]").forEach(bindNode);
    window.FCCReveal?.observe(root);
  }

  function onVisibility() {
    document.documentElement.classList.toggle("is-tab-hidden", document.hidden);
  }

  function resetIdle() {
    document.documentElement.classList.remove("is-idle");
    window.FCCBackground?.setIdleSlow(false);
    clearTimeout(idleTimer);
    idleTimer = setTimeout(() => {
      document.documentElement.classList.add("is-idle");
      window.FCCBackground?.setIdleSlow(true);
    }, 20000);
  }

  function boot() {
    window.FCCPointer?.init();
    window.FCCBackground?.init();
    scan(document);

    if ("MutationObserver" in window && !mo) {
      mo = new MutationObserver((muts) => {
        for (const m of muts) {
          m.addedNodes.forEach((n) => {
            if (n.nodeType === 1) scan(n);
          });
        }
      });
      mo.observe(document.body, { childList: true, subtree: true });
    }

    document.addEventListener("visibilitychange", onVisibility, { passive: true });
    ["pointermove", "keydown", "scroll", "touchstart"].forEach((evt) =>
      window.addEventListener(evt, resetIdle, { passive: true })
    );
    resetIdle();
  }

  window.FCCFx = {
    boot,
    scan,
    pulseRouteBar: (ms = 420) => {
      const bar = document.getElementById("fxRouteBar");
      if (!bar || window.FCCPrefs?.isOff()) return;
      bar.classList.add("is-active");
      clearTimeout(bar._t);
      bar._t = setTimeout(() => bar.classList.remove("is-active"), ms);
    },
  };

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", boot, { once: true });
  } else {
    boot();
  }
})();
