/**
 * FCC Studio FX — Lightweight FLIP Layout Animation Helper
 */
(function () {
  function animateBetween(fromRect, targetEl, opts = {}) {
    if (!fromRect || !targetEl || window.FCCPrefs?.isReduced()) return;
    const toRect = targetEl.getBoundingClientRect();
    const dx = fromRect.left - toRect.left;
    const dy = fromRect.top - toRect.top;
    const sx = fromRect.width / Math.max(1, toRect.width);
    const sy = fromRect.height / Math.max(1, toRect.height);

    if (Math.abs(dx) < 1 && Math.abs(dy) < 1 && Math.abs(sx - 1) < 0.02) return;

    targetEl.animate(
      [
        {
          transformOrigin: "top left",
          transform: `translate3d(${dx.toFixed(1)}px, ${dy.toFixed(1)}px, 0) scale(${sx.toFixed(3)}, ${sy.toFixed(3)})`,
          opacity: opts.fromOpacity ?? 0.72,
        },
        {
          transformOrigin: "top left",
          transform: "translate3d(0, 0, 0) scale(1, 1)",
          opacity: 1,
        },
      ],
      {
        duration: opts.duration || 320,
        easing: opts.easing || "cubic-bezier(0.22, 1, 0.36, 1)",
        fill: "none",
      }
    );
  }

  function snapshot(container, selector) {
    const map = new Map();
    if (!container) return map;
    container.querySelectorAll(selector).forEach((el) => {
      const key = el.dataset.flipKey || el.id || el.textContent;
      map.set(key, el.getBoundingClientRect());
    });
    return map;
  }

  function play(container, selector, prevMap, opts = {}) {
    if (!container || !prevMap || window.FCCPrefs?.isReduced()) return;
    container.querySelectorAll(selector).forEach((el) => {
      const key = el.dataset.flipKey || el.id || el.textContent;
      const prev = prevMap.get(key);
      if (prev) animateBetween(prev, el, opts);
    });
  }

  window.FCCFlip = { animateBetween, snapshot, play };
})();
