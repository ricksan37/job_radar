// Shares the choice of theme with the demo page, which uses the same key.
const KEY = "job_radar theme";
const root = document.documentElement;
// Loaded in the head, so a saved dark theme never flashes white.
try { if (localStorage.getItem(KEY) === "dark") root.dataset.theme = "dark"; } catch {}

document.addEventListener("DOMContentLoaded", () => {
  const button = document.getElementById("theme");
  const nameTheme = () => { button.textContent = root.dataset.theme === "dark" ? "Thème clair" : "Thème sombre"; };
  button.addEventListener("click", () => {
    root.dataset.theme = root.dataset.theme === "dark" ? "light" : "dark";
    try { localStorage.setItem(KEY, root.dataset.theme); } catch {}
    nameTheme();
  });
  nameTheme();
});
