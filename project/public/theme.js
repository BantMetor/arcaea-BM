(() => {
  const storageKey = "bantmetor-theme";
  const root = document.documentElement;

  function savedTheme() {
    try {
      return localStorage.getItem(storageKey) === "light" ? "light" : "dark";
    } catch {
      return "dark";
    }
  }

  function rememberTheme(theme) {
    try {
      localStorage.setItem(storageKey, theme);
    } catch {
      // The current page still switches even when storage is unavailable.
    }
  }

  function updateControls(theme) {
    const isLight = theme === "light";
    const label = isLight ? "切换到黑色黑洞模式" : "切换到浅色模式";

    document.querySelectorAll("[data-theme-toggle]").forEach((button) => {
      button.setAttribute("aria-label", label);
      button.setAttribute("aria-pressed", String(isLight));
      button.setAttribute("title", label);
    });

    const themeColor = document.querySelector('meta[name="theme-color"]');
    if (themeColor) {
      themeColor.setAttribute("content", isLight ? "#f8f5ef" : "#080607");
    }
  }

  function applyTheme(theme, { persist = false } = {}) {
    const nextTheme = theme === "light" ? "light" : "dark";
    root.dataset.theme = nextTheme;
    root.style.colorScheme = nextTheme;
    updateControls(nextTheme);

    if (persist) {
      rememberTheme(nextTheme);
    }

    document.dispatchEvent(
      new CustomEvent("themechange", { detail: { theme: nextTheme } }),
    );
  }

  applyTheme(savedTheme());

  document.addEventListener("DOMContentLoaded", () => {
    applyTheme(root.dataset.theme);

    document.querySelectorAll("[data-theme-toggle]").forEach((button) => {
      button.addEventListener("click", () => {
        applyTheme(
          root.dataset.theme === "light" ? "dark" : "light",
          { persist: true },
        );
      });
    });
  });
})();
