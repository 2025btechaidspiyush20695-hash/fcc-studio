/**
 * FCC Studio FX — Motion, Theme, Accent & Density Preferences (localStorage)
 * Exposes window.FCCPrefs so any UI control or settings panel can tune live.
 */
(function () {
  const KEYS = {
    motion: "fcc_pref_motion",       // full | reduced | off
    theme: "fcc_pref_theme",         // graphite | midnight | light
    accent: "fcc_pref_accent",       // indigo | slate | sage | amber
    density: "fcc_pref_density",     // comfortable | compact
    ambient: "fcc_pref_ambient",     // "1" | "0"
  };

  function sysReduced() {
    return window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  }

  const state = {
    motion: localStorage.getItem(KEYS.motion) || (sysReduced() ? "reduced" : "full"),
    theme: localStorage.getItem(KEYS.theme) || "graphite",
    accent: localStorage.getItem(KEYS.accent) || "indigo",
    density: localStorage.getItem(KEYS.density) || "comfortable",
    ambient: localStorage.getItem(KEYS.ambient) !== "0",
  };

  function apply() {
    const root = document.documentElement;
    root.setAttribute("data-motion", state.motion);
    root.setAttribute("data-theme", state.theme);
    root.setAttribute("data-accent", state.accent);
    root.setAttribute("data-density", state.density);
    root.setAttribute("data-ambient", state.ambient ? "on" : "off");
    const scale = state.motion === "off" ? "0" : state.motion === "reduced" ? "0.4" : "1";
    root.style.setProperty("--motion-scale", scale);
    window.dispatchEvent(new CustomEvent("fcc:prefschange", { detail: { ...state } }));
  }

  function set(key, value) {
    if (!(key in state)) return;
    state[key] = value;
    localStorage.setItem(KEYS[key], key === "ambient" ? (value ? "1" : "0") : String(value));
    apply();
  }

  apply();
  window.FCCPrefs = {
    get: () => ({ ...state }),
    set,
    apply,
    isReduced: () => state.motion !== "full" || sysReduced(),
    isOff: () => state.motion === "off",
  };
})();
