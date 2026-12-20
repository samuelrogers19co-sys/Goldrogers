document.addEventListener("alpine:init", function () {
  window.Alpine.data("theme", function () {
    const defaultTheme = document.documentElement.classList.contains("dark")
      ? "dark"
      : "auto";
    return window.theme(defaultTheme);
  });
});
