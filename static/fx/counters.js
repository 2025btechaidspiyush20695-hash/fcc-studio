/**
 * FCC Studio FX — Tabular Numeric Count-Up Animator
 */
(function () {
  function countUp(el, target, opts = {}) {
    if (!el) return;
    const num = Number(target);
    if (!Number.isFinite(num)) { el.textContent = String(target); return; }
    const suffix = opts.suffix || "";
    const prefix = opts.prefix || "";
    const decimals = opts.decimals || 0;
    const duration = window.FCCPrefs?.isReduced() ? 160 : (opts.duration || 680);

    if (duration <= 0) {
      el.textContent = `${prefix}${num.toFixed(decimals)}${suffix}`;
      return;
    }

    const from = Number(opts.from ?? 0);
    const t0 = performance.now();
    el.style.fontVariantNumeric = "tabular-nums";

    function step(now) {
      const p = Math.min(1, (now - t0) / duration);
      const eased = 1 - Math.pow(1 - p, 3);
      const val = from + (num - from) * eased;
      el.textContent = `${prefix}${val.toFixed(decimals)}${suffix}`;
      if (p < 1) requestAnimationFrame(step);
    }
    requestAnimationFrame(step);
  }

  window.FCCCounters = { countUp };
})();
