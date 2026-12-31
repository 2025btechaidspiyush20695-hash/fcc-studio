/**
 * FCC Studio FX — Text Effects (typewriter, quiet scramble <= 500ms, word reveal)
 */
(function () {
  const CHARS = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789";

  function scramble(el, finalText, duration = 360) {
    if (!el) return;
    if (window.FCCPrefs?.isReduced()) { el.textContent = finalText; return; }
    const t0 = performance.now();
    function frame(now) {
      const p = Math.min(1, (now - t0) / duration);
      const lock = Math.floor(p * finalText.length);
      let out = "";
      for (let i = 0; i < finalText.length; i++) {
        const ch = finalText[i];
        if (ch === " " || ch === "·" || i < lock) out += ch;
        else out += CHARS[(Math.random() * CHARS.length) | 0];
      }
      el.textContent = out;
      if (p < 1) requestAnimationFrame(frame);
      else el.textContent = finalText;
    }
    requestAnimationFrame(frame);
  }

  let twCancel = 0;
  function typewriter(inputEl, text, msPerChar = 16, onDone) {
    if (!inputEl) return;
    clearTimeout(twCancel);
    if (window.FCCPrefs?.isReduced()) {
      inputEl.value = text;
      inputEl.dispatchEvent(new Event("input", { bubbles: true }));
      if (onDone) onDone();
      return;
    }
    inputEl.value = "";
    let idx = 0;
    function tick() {
      idx++;
      inputEl.value = text.slice(0, idx);
      inputEl.dispatchEvent(new Event("input", { bubbles: true }));
      if (idx < text.length) {
        twCancel = setTimeout(tick, msPerChar);
      } else if (onDone) {
        onDone();
      }
    }
    tick();
  }

  window.FCCText = { scramble, typewriter };
})();
