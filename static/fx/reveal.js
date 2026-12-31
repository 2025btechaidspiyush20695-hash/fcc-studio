/**
 * FCC Studio FX — Scroll-Linked Reveals (IntersectionObserver, stagger capped at 600ms)
 */
(function () {
  let obs = null;

  function ensureObserver() {
    if (obs || !("IntersectionObserver" in window)) return;
    obs = new IntersectionObserver(
      (entries) => {
        entries.forEach((entry) => {
          if (entry.isIntersecting) {
            entry.target.classList.add("is-in");
            obs.unobserve(entry.target);
          }
        });
      },
      { threshold: 0.08, rootMargin: "0px 0px -24px 0px" }
    );
  }

  function observe(root = document) {
    ensureObserver();
    const els = root.querySelectorAll(".fx-reveal:not(.is-in)");
    els.forEach((el, idx) => {
      if (!el.style.getPropertyValue("--reveal-delay")) {
        const d = Math.min(idx * 55, 560);
        el.style.setProperty("--reveal-delay", `${d}ms`);
      }
      if (window.FCCPrefs?.isOff() || !obs) {
        el.classList.add("is-in");
      } else {
        obs.observe(el);
      }
    });
  }

  function stagger(container, selector = ":scope > *", stepMs = 55) {
    if (!container) return;
    const items = container.querySelectorAll(selector);
    items.forEach((el, i) => {
      el.classList.add("fx-reveal");
      el.style.setProperty("--reveal-delay", `${Math.min(i * stepMs, 580)}ms`);
    });
    requestAnimationFrame(() => observe(container));
  }

  window.FCCReveal = { observe, stagger };
})();
