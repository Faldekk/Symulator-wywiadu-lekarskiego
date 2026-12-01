const savedTheme = localStorage.getItem("simulator-theme");
const systemTheme = matchMedia("(prefers-color-scheme: dark)");
const root = document.documentElement;
root.dataset.theme = savedTheme || (systemTheme.matches ? "dark" : "light");

document.addEventListener("DOMContentLoaded", () => {
  const toggle = document.querySelector("#theme-toggle");
  const update = () => {
    const dark = root.dataset.theme === "dark";
    toggle.setAttribute("aria-pressed", dark);
    toggle.textContent = dark ? "Tryb jasny" : "Tryb ciemny";
  };
  update();
  toggle.addEventListener("click", () => {
    root.dataset.theme = root.dataset.theme === "dark" ? "light" : "dark";
    localStorage.setItem("simulator-theme", root.dataset.theme);
    update();
  });
});
