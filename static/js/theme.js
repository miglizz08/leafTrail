(() => {
  const storageKey = "leaftrail-theme";
  const root = document.documentElement;

  let theme = "dark";
  try {
    const savedTheme = localStorage.getItem(storageKey);
    if (savedTheme === "light" || savedTheme === "dark") theme = savedTheme;
  } catch (_error) {
    // Keep dark mode when browser storage is unavailable.
  }

  root.dataset.theme = theme;

  function syncThemeControls() {
    const isLight = root.dataset.theme === "light";
    document.querySelectorAll("[data-theme-toggle]").forEach((button) => {
      const icon = button.querySelector("[data-theme-icon]");
      button.setAttribute("aria-pressed", String(isLight));
      button.title = isLight ? "Ativar tema escuro" : "Ativar tema claro";
      if (icon) icon.className = `fa-solid ${isLight ? "fa-moon" : "fa-sun"}`;
    });
  }

  document.addEventListener("DOMContentLoaded", () => {
    document.querySelectorAll("[data-theme-toggle]").forEach((button) => {
      button.addEventListener("click", () => {
        theme = root.dataset.theme === "light" ? "dark" : "light";
        root.dataset.theme = theme;
        try {
          localStorage.setItem(storageKey, theme);
        } catch (_error) {
          // The selected theme remains active for this page view.
        }
        syncThemeControls();
        window.dispatchEvent(new CustomEvent("leaftrail:themechange", { detail: { theme } }));
      });
    });
    syncThemeControls();
  });
})();
