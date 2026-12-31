/**
 * FCC Studio FX — Neutral Surface & Border Spotlight
 * Tracks element-relative pointer coords (--lx, --ly) on [data-fx~="spotlight"].
 */
(function () {
  const canHover = window.matchMedia && window.matchMedia("(hover: hover) and (pointer: fine)").matches;
  const bound = new WeakSet();

  function attach(el) {
    if (!canHover || !el || bound.has(el)) return;
    bound.add(el);
    let raf = 0;
    let lastX = 0;
    let lastY = 0;

    function update() {
      raf = 0;
      const rect = el.getBoundingClientRect();
      el.style.setProperty("--lx", `${(lastX - rect.left).toFixed(1)}px`);
      el.style.setProperty("--ly", `${(lastY - rect.top).toFixed(1)}px`);
    }

    el.addEventListener("pointerenter", () => {
      if (window.FCCPrefs?.isOff()) return;
      el.style.setProperty("--spot-opacity", "1");
    }, { passive: true });

    el.addEventListener("pointermove", (e) => {
      if (window.FCCPrefs?.isOff()) return;
      lastX = e.clientX;
      lastY = e.clientY;
      if (!raf) raf = requestAnimationFrame(update);
    }, { passive: true });

    el.addEventListener("pointerleave", () => {
      el.style.setProperty("--spot-opacity", "0");
    }, { passive: true });
  }

  window.FCCSpotlight = { attach };
})();
