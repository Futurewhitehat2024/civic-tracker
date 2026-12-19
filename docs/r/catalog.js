(function () {
  var list = document.querySelector("#record-list");
  var kind = document.querySelector("#record-kind");
  var form = document.querySelector("#record-filters");
  var note = document.querySelector("#record-note");
  if (!list || !kind) {
    return;
  }
  if (form) {
    form.addEventListener("submit", function (event) {
      event.preventDefault();
    });
  }

  var catalog = [];
  var catalogReady = false;
  var limit = 100;

  function render() {
    if (!catalogReady) {
      return;
    }
    var selected = kind.value;
    var matched = catalog.filter(function (item) {
      return !selected || item.kind === selected;
    });
    var shown = matched.slice(0, limit);
    list.replaceChildren();
    var heading = document.createElement("h2");
    heading.textContent = selected ? "Matching records" : "Newest records";
    list.appendChild(heading);
    if (note) {
      note.textContent = matched.length
        ? "Showing " + shown.length + " of " + matched.length + " records in this snapshot."
        : "No records in this snapshot match that type.";
    }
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
    if (shown.length < matched.length) {
      var more = document.createElement("button");
      more.type = "button";
      more.textContent = "Show more records";
      more.addEventListener("click", function () {
        limit += 100;
        render();
      });
      list.appendChild(more);
    }
  }

  kind.addEventListener("change", function () {
    limit = 100;
    render();
  });

  fetch("catalog.json", { cache: "no-cache" })
    .then(function (res) {
      if (!res.ok) {
        throw new Error("HTTP " + res.status);
      }
      return res.json();
    })
    .then(function (json) {
      catalog = json && Array.isArray(json.items) ? json.items : [];
      catalogReady = true;
      render();
    })
    .catch(function () {
      return undefined;
    });
})();
