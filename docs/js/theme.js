(function () {
  var root = document.documentElement;
  var query = "";
  try {
    query = new URLSearchParams(location.search).get("theme") || "";
  } catch (err) {
    query = "";
  }
  var stored = "";
  try {
    stored = localStorage.getItem("gw-theme") || "";
  } catch (err) {
    stored = "";
  }
  var theme = "light";
  if (query === "dark" || query === "light") {
    theme = query;
  } else if (stored === "dark" || stored === "light") {
    theme = stored;
  }
  root.setAttribute("data-theme", theme);
  if (query === "dark" || query === "light") {
    try {
      localStorage.setItem("gw-theme", theme);
    } catch (err) {
      /* Persistence is optional when storage is blocked. */
    }
  }
})();
