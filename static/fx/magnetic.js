/**
 * FCC Studio FX — Magnetic Button Drift
 * Pulls element up to 8px toward pointer inside an 80px proximity feel; inner child moves 1.4x.
 */
(function () {
  const canHover = window.matchMedia && window.matchMedia("(hover: hover) and (pointer: fine)").matches;
  const bound = new WeakSet();

  function attach(el) {
    if (!canHover || !el || bound.has(el)) return;
    bound.add(el);
    const strength = parseFloat(el.dataset.magStrength || "7");

    el.addEventListener("pointermove", (e) => {
      if (window.FCCPrefs?.isReduced() || el.disabled) return;
      const rect = el.getBoundingClientRect();
      const cx = rect.left + rect.width * 0.5;
      const cy = rect.top + rect.height * 0.5;
      const dx = (e.clientX - cx) / Math.max(1, rect.width * 0.5);
      const dy = (e.clientY - cy) / Math.max(1, rect.height * 0.5);
      const tx = Math.max(-1, Math.min(1, dx)) * strength;
      const ty = Math.max(-1, Math.min(1, dy)) * strength;
      el.style.transform = `translate3d(${tx.toFixed(1)}px, ${ty.toFixed(1)}px, 0)`;
      const inner = el.querySelector("[data-fx-inner]");
      if (inner) {
        inner.style.transform = `translate3d(${(tx * 0.4).toFixed(1)}px, ${(ty * 0.4).toFixed(1)}px, 0)`;
      }
    }, { passive: true });

    el.addEventListener("pointerleave", () => {
      el.style.transform = "";
      const inner = el.querySelector("[data-fx-inner]");
      if (inner) inner.style.transform = "";
    }, { passive: true });
  }

  window.FCCMagnetic = { attach };
})();
