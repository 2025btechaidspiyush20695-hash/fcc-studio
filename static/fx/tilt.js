/**
 * FCC Studio FX — Subtle 3D Card Tilt (max 6 deg, perspective 900px)
 * Automatically disabled when adaptive quality detects low FPS or reduced motion.
 */
(function () {
  const canHover = window.matchMedia && window.matchMedia("(hover: hover) and (pointer: fine)").matches;
  const bound = new WeakSet();

  function attach(el) {
    if (!canHover || !el || bound.has(el)) return;
    bound.add(el);
    const maxDeg = parseFloat(el.dataset.tiltMax || "5.5");

    el.addEventListener("pointermove", (e) => {
      if (window.FCCPrefs?.isReduced() || document.documentElement.classList.contains("fx-low-perf")) return;
      const rect = el.getBoundingClientRect();
      const px = (e.clientX - rect.left) / Math.max(1, rect.width) - 0.5;
      const py = (e.clientY - rect.top) / Math.max(1, rect.height) - 0.5;
      const rotY = px * maxDeg * 2;
      const rotX = -py * maxDeg * 2;
      el.style.transition = "transform 110ms cubic-bezier(0.22, 1, 0.36, 1)";
      el.style.transform = `perspective(900px) rotateX(${rotX.toFixed(2)}deg) rotateY(${rotY.toFixed(2)}deg) translate3d(0, -3px, 0)`;
    }, { passive: true });

    el.addEventListener("pointerleave", () => {
      el.style.transition = "transform 380ms cubic-bezier(0.22, 1, 0.36, 1)";
      el.style.transform = "";
    }, { passive: true });
  }

  window.FCCTilt = { attach };
})();
