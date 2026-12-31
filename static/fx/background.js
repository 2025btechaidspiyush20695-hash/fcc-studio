/**
 * FCC Studio FX — Single-Canvas Living Background
 * Combines pointer-revealed grid + dot repulsion + subtle constellation network.
 * DPR capped at 2, pauses on hidden tab, adaptive quality drops particles if frame > 22ms for 2s.
 */
(function () {
  let canvas = null;
  let ctx = null;
  let rafId = 0;
  let w = 0;
  let h = 0;
  let dots = [];
  let px = -999;
  let py = -999;
  let lpx = -999;
  let lpy = -999;
  let slowFramesMs = 0;
  let lastT = performance.now();
  let lowPerf = false;
  let idleFactor = 1;
  let unsubPointer = null;

  const GRID_GAP = 38;
  const REVEAL_R = 260;
  const LINK_DIST = 122;

  function buildDots() {
    const count = lowPerf ? 24 : 52;
    dots = [];
    for (let i = 0; i < count; i++) {
      dots.push({
        x: Math.random() * w,
        y: Math.random() * h,
        vx: (Math.random() - 0.5) * 0.16,
        vy: (Math.random() - 0.5) * 0.16,
        r: 1 + Math.random() * 0.7,
        alpha: 0.14 + Math.random() * 0.12,
      });
    }
  }

  function resize() {
    if (!canvas) return;
    const dpr = Math.min(2, window.devicePixelRatio || 1);
    w = window.innerWidth;
    h = window.innerHeight;
    canvas.width = Math.floor(w * dpr);
    canvas.height = Math.floor(h * dpr);
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    if (!dots.length) buildDots();
  }

  function isLight() {
    return document.documentElement.getAttribute("data-theme") === "light";
  }

  function tick(now) {
    rafId = requestAnimationFrame(tick);
    if (!canvas || !ctx || document.hidden || window.FCCPrefs?.isOff() || !window.FCCPrefs?.get().ambient) {
      return;
    }

    const dt = now - lastT;
    lastT = now;

    // Adaptive quality safeguard: if frame time > 22ms sustained for 2s -> halve particles, disable tilt
    if (dt > 22 && dt < 200) {
      slowFramesMs += dt;
      if (slowFramesMs > 2000 && !lowPerf) {
        lowPerf = true;
        document.documentElement.classList.add("fx-low-perf");
        buildDots();
      }
    } else if (slowFramesMs > 0) {
      slowFramesMs = Math.max(0, slowFramesMs - dt * 0.5);
    }

    lpx += (px - lpx) * 0.12;
    lpy += (py - lpy) * 0.12;

    ctx.clearRect(0, 0, w, h);
    const ink = isLight() ? "15,20,30" : "232,238,250";

    // 1. Pointer-revealed dot grid with soft repulsion
    if (lpx > -200 && lpy > -200 && !window.FCCPrefs?.isReduced()) {
      const startX = Math.max(0, Math.floor((lpx - REVEAL_R) / GRID_GAP) * GRID_GAP);
      const endX = Math.min(w, lpx + REVEAL_R);
      const startY = Math.max(0, Math.floor((lpy - REVEAL_R) / GRID_GAP) * GRID_GAP);
      const endY = Math.min(h, lpy + REVEAL_R);

      for (let gx = startX; gx <= endX; gx += GRID_GAP) {
        for (let gy = startY; gy <= endY; gy += GRID_GAP) {
          const dx = gx - lpx;
          const dy = gy - lpy;
          const dist = Math.hypot(dx, dy);
          if (dist > REVEAL_R) continue;
          const falloff = 1 - dist / REVEAL_R;
          const push = falloff * falloff * 10;
          const ox = dist > 0.1 ? (dx / dist) * push : 0;
          const oy = dist > 0.1 ? (dy / dist) * push : 0;
          ctx.fillStyle = `rgba(${ink},${(falloff * 0.14).toFixed(3)})`;
          ctx.beginPath();
          ctx.arc(gx + ox, gy + oy, 1.0, 0, Math.PI * 2);
          ctx.fill();
        }
      }
    }

    // 2. Constellation drifting dots & hairline links
    const speed = idleFactor * (window.FCCPrefs?.isReduced() ? 0.35 : 1);
    for (let i = 0; i < dots.length; i++) {
      const d = dots[i];
      d.x += d.vx * speed;
      d.y += d.vy * speed;

      if (d.x < -10) d.x = w + 10;
      if (d.x > w + 10) d.x = -10;
      if (d.y < -10) d.y = h + 10;
      if (d.y > h + 10) d.y = -10;

      // Subtle cursor attraction
      if (lpx > 0 && !window.FCCPrefs?.isReduced()) {
        const dx = lpx - d.x;
        const dy = lpy - d.y;
        const dist = Math.hypot(dx, dy);
        if (dist > 40 && dist < 240) {
          d.x += (dx / dist) * 0.14 * speed;
          d.y += (dy / dist) * 0.14 * speed;
        }
      }

      ctx.fillStyle = `rgba(${ink},${d.alpha.toFixed(3)})`;
      ctx.beginPath();
      ctx.arc(d.x, d.y, d.r, 0, Math.PI * 2);
      ctx.fill();

      for (let j = i + 1; j < dots.length; j++) {
        const d2 = dots[j];
        const dist = Math.hypot(d.x - d2.x, d.y - d2.y);
        if (dist < LINK_DIST) {
          const a = (1 - dist / LINK_DIST) * 0.085;
          ctx.strokeStyle = `rgba(${ink},${a.toFixed(3)})`;
          ctx.lineWidth = 0.8;
          ctx.beginPath();
          ctx.moveTo(d.x, d.y);
          ctx.lineTo(d2.x, d2.y);
          ctx.stroke();
        }
      }
    }
  }

  function init() {
    canvas = document.getElementById("fxBgCanvas");
    if (!canvas) return;
    ctx = canvas.getContext("2d");
    resize();
    window.addEventListener("resize", resize, { passive: true });
    if (window.FCCPointer) {
      unsubPointer = window.FCCPointer.subscribe((x, y) => {
        px = x;
        py = y;
      });
    }
    lastT = performance.now();
    if (!rafId) rafId = requestAnimationFrame(tick);
  }

  function setIntensity(val) {
    document.documentElement.style.setProperty("--ambient-intensity", String(val));
  }

  function setIdleSlow(isIdle) {
    idleFactor = isIdle ? 0.5 : 1;
  }

  function destroy() {
    if (rafId) cancelAnimationFrame(rafId);
    rafId = 0;
    window.removeEventListener("resize", resize);
    if (unsubPointer) unsubPointer();
  }

  window.FCCBackground = { init, destroy, setIntensity, setIdleSlow };
})();
