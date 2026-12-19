(function () {
  var list = document.querySelector("#log");
  if (!list) {
    return;
  }

  function render(data) {
    var items = data && Array.isArray(data.items) ? data.items : [];
    if (items.length === 0) {
      Civic.showMessage(list, "No corrections have been posted.");
      return;
    }
    list.replaceChildren();
    items.forEach(function (item) {
      var article = document.createElement("article");
      article.className = "card";
      var heading = document.createElement("h2");
      heading.textContent = item.date || "Undated correction";
      article.appendChild(heading);
      var body = document.createElement("p");
      body.textContent = [item.recordId, item.page, item.error, item.change]
        .filter(Boolean)
        .join(" · ");
      article.appendChild(body);
      var href = Civic.safeUrl(item.sourceUrl);
      if (href) {
        var source = document.createElement("p");
        var link = document.createElement("a");
        link.href = href;
        link.target = "_blank";
        link.rel = "noopener noreferrer";
        link.textContent = "Official source";
        source.appendChild(link);
        article.appendChild(source);
      }
      list.appendChild(article);
    });
  }

  Civic.loadFeed("data/corrections.json")
    .then(render)
    .catch(function () {
      Civic.showMessage(list, "The corrections log could not be loaded.");
    });
})();
