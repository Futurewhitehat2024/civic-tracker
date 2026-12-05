(function () {
  var list = document.querySelector("#record-list");
  var kind = document.querySelector("#record-kind");
  var form = document.querySelector("#record-filters");
  if (!list || !kind) {
    return;
  }
  if (form) {
    form.addEventListener("submit", function (event) {
      event.preventDefault();
    });
  }

  var catalog = [];

  function render() {
    var selected = kind.value;
    var shown = catalog.filter(function (item) {
      return !selected || item.kind === selected;
    }).slice(0, 100);
    list.replaceChildren();
    var heading = document.createElement("h2");
    heading.textContent = selected ? "Matching records" : "Newest records";
    list.appendChild(heading);
    if (!shown.length) {
      var empty = document.createElement("p");
      empty.className = "empty";
      empty.textContent = "No records in this snapshot match that type.";
      list.appendChild(empty);
      return;
    }
    var ul = document.createElement("ul");
    ul.className = "link-list";
    shown.forEach(function (item) {
      var li = document.createElement("li");
      var link = document.createElement("a");
      link.href = item.href;
      link.textContent = item.title || "Untitled";
      li.appendChild(link);
      var detail = [item.identifier, item.date, item.source].filter(Boolean).join(" — ");
      if (detail) {
        li.appendChild(document.createTextNode(" — " + detail));
      }
      ul.appendChild(li);
    });
    list.appendChild(ul);
    if (shown.length < catalog.filter(function (item) { return !selected || item.kind === selected; }).length) {
      var note = document.createElement("p");
      note.className = "note";
      note.textContent = "Showing the first 100. Open a record for the source and the official document.";
      list.appendChild(note);
    }
  }

  kind.addEventListener("change", render);

  fetch("catalog.json", { cache: "no-cache" })
    .then(function (res) {
      if (!res.ok) {
        throw new Error("HTTP " + res.status);
      }
      return res.json();
    })
    .then(function (json) {
      catalog = json && Array.isArray(json.items) ? json.items : [];
      render();
    })
    .catch(function () {
      return undefined;
    });
})();
