(function () {
  if (!("serviceWorker" in navigator)) {
    return;
  }
  var script = document.currentScript;
  if (!script) {
    return;
  }
  var root = new URL("../", script.src);
  navigator.serviceWorker.register(new URL("sw.js", root).href).then(function () {
    return navigator.serviceWorker.ready;
  }).then(function (registration) {
    if (registration.active) {
      registration.active.postMessage({ url: location.href });
    }
  }).catch(function () {
    return undefined;
  });
})();
