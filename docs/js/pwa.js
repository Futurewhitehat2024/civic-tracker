(function () {
  if (!("serviceWorker" in navigator)) {
    return;
  }
  var script = document.currentScript;
  if (!script) {
    return;
  }
  var root = new URL("../", script.src);
  navigator.serviceWorker.register(new URL("sw.js", root).href).catch(function () {
    return undefined;
  });
})();
