(function () {
  var finder = window.CivicHighlight;
  if (!finder || !window.chrome || !chrome.runtime || !chrome.runtime.getURL) {
    return;
  }

  function load(name) {
    return fetch(chrome.runtime.getURL(name)).then(function (response) {
      if (!response.ok) {
        throw new Error("HTTP " + response.status);
      }
      return response.json();
    });
  }

  Promise.all([load("bills.json"), load("officials.json")])
    .then(function (loaded) {
      linkText(document.body, { bills: loaded[0] || {}, officials: loaded[1] || [] });
    })
    .catch(function () {
      return undefined;
    });

  function linkText(root, indexes) {
    if (!root) {
      return;
    }
    var nodes = [];
    var walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT, {
      acceptNode: function (node) {
        if (!node.nodeValue || !node.nodeValue.trim()) {
          return NodeFilter.FILTER_REJECT;
        }
        var parent = node.parentNode;
        while (parent && parent.nodeType === 1) {
          if (finder.shouldSkip(parent.nodeName) || parent.isContentEditable) {
            return NodeFilter.FILTER_REJECT;
          }
          parent = parent.parentNode;
        }
        return NodeFilter.FILTER_ACCEPT;
      },
    });
    while (walker.nextNode()) {
      nodes.push(walker.currentNode);
    }
    nodes.forEach(function (node) {
      var spans = finder.findSpans(node.nodeValue, indexes);
      if (!spans.length || !node.parentNode) {
        return;
      }
      var fragment = document.createDocumentFragment();
      var cursor = 0;
      spans.forEach(function (span) {
        fragment.appendChild(document.createTextNode(node.nodeValue.slice(cursor, span.start)));
        var link = document.createElement("a");
        link.className = "gw-record";
        link.href = span.href;
        link.rel = "noopener noreferrer";
        link.textContent = node.nodeValue.slice(span.start, span.end);
        fragment.appendChild(link);
        cursor = span.end;
      });
      fragment.appendChild(document.createTextNode(node.nodeValue.slice(cursor)));
      node.parentNode.replaceChild(fragment, node);
    });
  }
})();
