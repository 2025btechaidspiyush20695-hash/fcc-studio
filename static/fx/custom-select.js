/**
 * FCC Studio FX — Universal Glassmorphism Dropdown Enhancer
 * Transforms EVERY native <select> across the ENTIRE app (including modals,
 * Video Studio, Routing, Media Options & dynamically populated lists) into a
 * custom Futuristic Fusion animated glass dropdown while keeping the native
 * <select> synced under the hood (zero JS/API breakage!).
 */
(function () {
  const CHECK_SVG = `<svg class="cs-check" width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><polyline points="20 6 9 17 4 12"/></svg>`;
  const CHEV_SVG = `<svg class="cs-chev" width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><polyline points="6 9 12 15 18 9"/></svg>`;

  const enhanced = new WeakMap();
  let openInstance = null;

  function closeOpen() {
    if (!openInstance) return;
    openInstance.wrap.classList.remove("is-open");
    openInstance.trigger.setAttribute("aria-expanded", "false");
    openInstance.menu.classList.add("hidden");
    openInstance = null;
  }

  function enhanceSelect(sel) {
    if (!sel || sel.tagName !== "SELECT") return;
    if (enhanced.has(sel)) {
      enhanced.get(sel).sync();
      return;
    }
    // Skip selects already replaced by dedicated custom pickers in the composer
    if (sel.classList.contains("hidden") || sel.dataset.csSkip === "1") return;
    if (sel.id === "modelSelect" || sel.id === "effortSelect") return;

    const wrap = document.createElement("div");
    wrap.className = "cs-wrap" + (sel.classList.contains("studio-select") ? " cs-compact" : "");
    if (sel.style.flex) wrap.style.flex = sel.style.flex;
    if (sel.style.minWidth) wrap.style.minWidth = sel.style.minWidth;

    const trigger = document.createElement("button");
    trigger.type = "button";
    trigger.className = "cs-trigger";
    trigger.setAttribute("aria-haspopup", "listbox");
    trigger.setAttribute("aria-expanded", "false");
    trigger.setAttribute("data-fx", "spotlight");

    const label = document.createElement("span");
    label.className = "cs-label";
    trigger.appendChild(label);
    trigger.insertAdjacentHTML("beforeend", CHEV_SVG);

    const menu = document.createElement("div");
    menu.className = "cs-menu hidden";
    menu.setAttribute("role", "listbox");

    // Place native select right inside wrapper, visually hidden (keeps form/JS/id intact)
    sel.parentNode.insertBefore(wrap, sel);
    sel.classList.add("cs-native-hidden");
    sel.setAttribute("tabindex", "-1");
    sel.setAttribute("aria-hidden", "true");
    wrap.append(sel, trigger, menu);

    let activeIdx = 0;

    function getSelectedText() {
      const opt = sel.options[sel.selectedIndex];
      return opt ? opt.textContent : (sel.options[0]?.textContent || "Select...");
    }

    function renderOptions() {
      menu.innerHTML = "";
      const opts = Array.from(sel.options);
      activeIdx = Math.max(0, sel.selectedIndex);
      opts.forEach((opt, idx) => {
        const item = document.createElement("button");
        item.type = "button";
        item.className = "cs-option" + (idx === sel.selectedIndex ? " is-selected" : "");
        item.setAttribute("role", "option");
        item.setAttribute("aria-selected", idx === sel.selectedIndex ? "true" : "false");
        item.title = opt.textContent;
        const txt = document.createElement("span");
        txt.className = "cs-opt-text";
        txt.textContent = opt.textContent;
        item.appendChild(txt);
        if (idx === sel.selectedIndex) item.insertAdjacentHTML("beforeend", CHECK_SVG);

        item.onmouseenter = () => {
          activeIdx = idx;
          menu.querySelectorAll(".cs-option").forEach((el, j) => el.classList.toggle("is-hover", j === idx));
        };
        item.onclick = (e) => {
          e.stopPropagation();
          if (sel.value !== opt.value) {
            sel.value = opt.value;
            sel.dispatchEvent(new Event("change", { bubbles: true }));
          }
          sync();
          closeOpen();
          trigger.focus();
        };
        menu.appendChild(item);
      });
    }

    function sync() {
      label.textContent = getSelectedText();
      trigger.disabled = sel.disabled;
      if (openInstance && openInstance.sel === sel) renderOptions();
    }

    function open() {
      if (sel.disabled) return;
      const wasSame = openInstance && openInstance.sel === sel;
      closeOpen();
      if (wasSame) return;

      renderOptions();
      // Auto-flip upward when near bottom of viewport
      const rect = trigger.getBoundingClientRect();
      const spaceBelow = window.innerHeight - rect.bottom;
      menu.classList.toggle("is-flip-up", spaceBelow < 240 && rect.top > 240);

      menu.classList.remove("hidden");
      wrap.classList.add("is-open");
      trigger.setAttribute("aria-expanded", "true");
      openInstance = { sel, wrap, trigger, menu };

      const selEl = menu.querySelector(".cs-option.is-selected");
      selEl?.scrollIntoView({ block: "nearest" });
    }

    trigger.onclick = (e) => {
      e.stopPropagation();
      open();
    };

    trigger.onkeydown = (e) => {
      const items = Array.from(menu.querySelectorAll(".cs-option"));
      if (e.key === "ArrowDown" || e.key === "ArrowUp") {
        e.preventDefault();
        if (!openInstance || openInstance.sel !== sel) {
          open();
          return;
        }
        const dir = e.key === "ArrowDown" ? 1 : -1;
        activeIdx = (activeIdx + dir + items.length) % Math.max(1, items.length);
        items.forEach((el, j) => el.classList.toggle("is-hover", j === activeIdx));
        items[activeIdx]?.scrollIntoView({ block: "nearest" });
      } else if (e.key === "Enter" || e.key === " ") {
        if (openInstance && openInstance.sel === sel && items[activeIdx]) {
          e.preventDefault();
          items[activeIdx].click();
        }
      } else if (e.key === "Escape") {
        closeOpen();
      }
    };

    // Keep label synced when JS updates sel.value or sel.innerHTML directly (e.g. fillSelect!)
    sel.addEventListener("change", sync);
    const mo = new MutationObserver(() => sync());
    mo.observe(sel, { childList: true, subtree: true, attributes: true });

    enhanced.set(sel, { sync, mo });
    sync();
  }

  function scan(root = document) {
    if (!root || !root.querySelectorAll) return;
    root.querySelectorAll("select").forEach(enhanceSelect);
  }

  // Periodically sync JS-assigned sel.value (property assignment doesn't fire 'change')
  function syncAll() {
    document.querySelectorAll("select").forEach((sel) => {
      const inst = enhanced.get(sel);
      if (inst) inst.sync();
    });
  }

  document.addEventListener("click", (e) => {
    if (openInstance && !e.target.closest?.(".cs-wrap")) closeOpen();
  });
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") closeOpen();
  });

  function init() {
    scan(document);
    const bodyMo = new MutationObserver((muts) => {
      for (const m of muts) {
        m.addedNodes.forEach((n) => {
          if (n.nodeType === 1) {
            if (n.tagName === "SELECT") enhanceSelect(n);
            else if (n.querySelectorAll) n.querySelectorAll("select").forEach(enhanceSelect);
          }
        });
      }
    });
    bodyMo.observe(document.body, { childList: true, subtree: true });
    // Lightweight poll keeps programmatic .value changes in sync (zero layout cost)
    setInterval(() => { if (!document.hidden) syncAll(); }, 350);
  }

  window.FCCSelect = { scan, syncAll, closeOpen };
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init, { once: true });
  } else {
    init();
  }
})();
