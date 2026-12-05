(function () {
  var slot = document.querySelector("#last-viewed");
  if (!slot || !window.caches) {
    return;
  }
  caches.open("records-shell-v1").then(function (cache) {
    return cache.match("last-viewed.json");
  }).then(function (response) {
    if (!response) {
      show("No record pages are saved in this browser yet.");
      return null;
    }
    return response.json();
  }).then(function (list) {
    if (!list) {
      return;
    }
    if (!list.length) {
      show("No record pages are saved in this browser yet.");
      return;
    }
    slot.replaceChildren();
    var heading = document.createElement("h2");
    heading.textContent = "Last viewed";
    slot.appendChild(heading);
    var ul = document.createElement("ul");
    ul.className = "link-list";
    list.forEach(function (item) {
      var li = document.createElement("li");
      var link = document.createElement("a");
      link.href = item.url;
      link.textContent = item.title || item.url;
      li.appendChild(link);
      ul.appendChild(li);
    });
    slot.appendChild(ul);
  }).catch(function () {
    show("Saved pages could not be read.");
  });

  function show(text) {
    slot.replaceChildren();
    var note = document.createElement("p");
    note.className = "empty";
    note.textContent = text;
    slot.appendChild(note);
  }
})();
