(function () {
  var kind = document.body.getAttribute("data-widget");
  var list = document.querySelector("#widget-list");
  var meta = document.querySelector("#as-of");
  if (!kind || !list) {
    return;
  }

  function show(text) {
    list.replaceChildren();
    var note = document.createElement("p");
    note.className = "empty";
    note.setAttribute("role", "status");
    note.textContent = text;
    list.appendChild(note);
  }

  function render(items) {
    if (!items.length) {
      show("Nothing in this snapshot matches.");
      return;
    }
    list.replaceChildren();
    var ul = document.createElement("ul");
    ul.className = "link-list";
    items.forEach(function (item) {
      var row = document.createElement("li");
      var link = document.createElement("a");
      link.href = item.href;
      link.target = "_top";
      link.rel = "noopener";
      link.textContent = item.title || "Untitled";
      row.appendChild(link);
      var bits = [item.identifier, item.date, item.source];
      if (item.due) {
        bits.push("comments due " + item.due);
      }
      row.appendChild(document.createTextNode(" — " + bits.filter(Boolean).join(" — ")));
      if (item.url && /^https?:\/\//i.test(item.url)) {
        var official = document.createElement("a");
        official.href = item.url;
        official.target = "_blank";
        official.rel = "noopener";
        official.textContent = "Official document";
        row.appendChild(document.createTextNode(" "));
        row.appendChild(official);
      }
      ul.appendChild(row);
    });
    list.appendChild(ul);
  }

  fetch("data/" + kind + ".json", { cache: "no-cache" })
    .then(function (res) {
      if (!res.ok) {
        throw new Error("HTTP " + res.status);
      }
      return res.json();
    })
    .then(function (json) {
      if (meta) {
        meta.textContent = json && json.asOf ? "As of " + json.asOf + "." : "";
      }
      render(json && Array.isArray(json.items) ? json.items : []);
    })
    .catch(function () {
      if (meta) {
        meta.textContent = "";
      }
      show("This widget could not be loaded.");
    });
})();
