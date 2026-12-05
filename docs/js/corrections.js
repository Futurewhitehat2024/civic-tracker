(function () {
  var list = document.querySelector("#log");

  function render(data) {
    var items = data && Array.isArray(data.items) ? data.items : [];
    if (!list) {
      return;
    }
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

  function renderForm() {
    var options = window.FLAGS && typeof window.FLAGS === "object" ? window.FLAGS : {};
    var endpoint = options.correctionsEndpoint || "";
    if (options.correctionsForm === true && /^https:\/\//.test(endpoint)) {
      var form = document.createElement("form");
      form.method = "post";
      form.action = endpoint;
      [
        ["page", "Page URL"],
        ["recordId", "Record id"],
        ["error", "What is wrong"],
        ["sourceUrl", "Official source"],
      ].forEach(function (pair) {
        var label = document.createElement("label");
        label.appendChild(document.createTextNode(pair[1]));
        var input = document.createElement("input");
        input.name = pair[0];
        input.type = "text";
        input.required = true;
        label.appendChild(input);
        form.appendChild(label);
      });
      var submit = document.createElement("button");
      submit.type = "submit";
      submit.textContent = "Send correction";
      form.appendChild(submit);
      var host = document.querySelector("main");
      if (host) {
        host.appendChild(form);
      }
    }
  }

  if (list) {
    Civic.loadFeed("data/corrections.json")
      .then(render)
      .catch(function () {
        Civic.showMessage(list, "The corrections log could not be loaded.");
      });
  }
  renderForm();
})();
