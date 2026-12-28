(function () {
  try {
    var saved = localStorage.getItem("su_theme");
    var prefersDark = window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches;
    if (saved === "dark" || (!saved && prefersDark)) {
      document.documentElement.setAttribute("data-theme", "dark");
      var m = document.getElementById("metaThemeColor");
      if (m) m.setAttribute("content", "#060D1A");
    }
  } catch (_) {}
})();
