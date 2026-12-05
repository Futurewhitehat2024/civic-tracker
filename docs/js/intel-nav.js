/* Adds the briefs link only when intel products are on. */
(function () {
  var flags = window.GW_FLAGS || {};
  if (flags.intelProducts !== true) {
    return;
  }
  var nav = document.querySelector('nav[aria-label="Primary"]');
  if (!nav || nav.querySelector("[data-intel-nav]")) {
    return;
  }
  var link = document.createElement("a");
  link.href = "briefs/index.html";
  link.textContent = "Briefs";
  link.setAttribute("data-intel-nav", "briefs");
  nav.appendChild(link);
})();
