/**
 * FCC Studio FX — Futuristic Fusion Single-Canvas Animated Background
 * Combines subtle violet/cyan drifting particles, constellation hairline links,
 * pointer-revealed grid dots with gentle repulsion, and smooth ambient aura.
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

  const GRID_GAP = 40;
  const REVEAL_R = 270;
  const LINK_DIST = 132;

  function buildDots() {
    const count = lowPerf ? 26 : 56;
    dots = [];
    for (let i = 0; i < count; i++) {
      const tint = i % 3 === 0 ? "violet" : i % 3 === 1 ? "cyan" : "ice";
      dots.push({
        x: Math.random() * w,
        y: Math.random() * h,
        vx: (Math.random() - 0.5) * 0.2,
        vy: (Math.random() - 0.5) * 0.2,
        r: 1.0 + Math.random() * 1.1,
        alpha: 0.16 + Math.random() * 0.18,
        tint,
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

  function dotRgb(tint, light) {
    if (light) return tint === "violet" ? "109,40,217" : tint === "cyan" ? "8,145,178" : "30,41,59";
    return tint === "violet" ? "167,139,250" : tint === "cyan" ? "34,211,238" : "214,226,255";
  }

  function tick(now) {
    rafId = requestAnimationFrame(tick);
    if (!canvas || !ctx || document.hidden || window.FCCPrefs?.isOff() || !window.FCCPrefs?.get().ambient) {
      return;
    }

    const dt = now - lastT;
    lastT = now;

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

    lpx += (px - lpx) * 0.1;
    lpy += (py - lpy) * 0.1;

    ctx.clearRect(0, 0, w, h);
    const light = isLight();

    // 1. Subtle mouse-following ambient violet/cyan aura
    if (lpx > -100 && lpy > -100 && !window.FCCPrefs?.isReduced()) {
      const auraR = 290;
      const g = ctx.createRadialGradient(lpx, lpy, 0, lpx, lpy, auraR);
      if (light) {
        g.addColorStop(0, "rgba(124, 58, 237, 0.06)");
        g.addColorStop(0.5, "rgba(8, 145, 178, 0.03)");
        g.addColorStop(1, "rgba(0, 0, 0, 0)");
      } else {
        g.addColorStop(0, "rgba(139, 92, 246, 0.11)");
        g.addColorStop(0.45, "rgba(34, 211, 238, 0.045)");
        g.addColorStop(1, "rgba(0, 0, 0, 0)");
      }
      ctx.fillStyle = g;
      ctx.beginPath();
      ctx.arc(lpx, lpy, auraR, 0, Math.PI * 2);
      ctx.fill();
    }

    // 2. Pointer-revealed dot grid with gentle repulsion
    const gridInk = light ? "17,22,38" : "186,204,255";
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
          ctx.fillStyle = `rgba(${gridInk},${(falloff * 0.15).toFixed(3)})`;
          ctx.beginPath();
          ctx.arc(gx + ox, gy + oy, 1.0, 0, Math.PI * 2);
          ctx.fill();
        }
      }
    }

    // 3. Drifting violet/cyan constellation particles
    const speed = idleFactor * (window.FCCPrefs?.isReduced() ? 0.35 : 1);
    for (let i = 0; i < dots.length; i++) {
      const d = dots[i];
      d.x += d.vx * speed;
      d.y += d.vy * speed;

      if (d.x < -12) d.x = w + 12;
      if (d.x > w + 12) d.x = -12;
      if (d.y < -12) d.y = h + 12;
      if (d.y > h + 12) d.y = -12;

      if (lpx > 0 && !window.FCCPrefs?.isReduced()) {
        const dx = lpx - d.x;
        const dy = lpy - d.y;
        const dist = Math.hypot(dx, dy);
        if (dist > 40 && dist < 240) {
          d.x += (dx / dist) * 0.15 * speed;
          d.y += (dy / dist) * 0.15 * speed;
        }
      }

      ctx.fillStyle = `rgba(${dotRgb(d.tint, light)},${d.alpha.toFixed(3)})`;
      ctx.beginPath();
      ctx.arc(d.x, d.y, d.r, 0, Math.PI * 2);
      ctx.fill();

      for (let j = i + 1; j < dots.length; j++) {
        const d2 = dots[j];
        const dist = Math.hypot(d.x - d2.x, d.y - d2.y);
        if (dist < LINK_DIST) {
          const a = (1 - dist / LINK_DIST) * 0.095;
          const lineInk = d.tint === "cyan" || d2.tint === "cyan"
            ? (light ? "8,145,178" : "34,211,238")
            : (light ? "109,40,217" : "139,92,246");
          ctx.strokeStyle = `rgba(${lineInk},${a.toFixed(3)})`;
          ctx.lineWidth = 0.75;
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
