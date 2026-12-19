const test = require("node:test");
const assert = require("node:assert/strict");
const { billKey, findSpans, shouldSkip } = require("../highlight.js");

const indexes = {
  bills: {
    hr3495: { href: "https://example.test/r/bill/hr-3495-119.html", title: "Harmonization Act" },
    hjres210: { href: "https://example.test/r/bill/hjres-210-119.html" },
    s12: { href: "https://example.test/r/bill/s-12-119.html" },
    sres979: { href: "https://example.test/r/bill/sres-979-119.html" },
  },
  officials: [
    { name: "Maria Cantwell", href: "https://example.test/r/official/C000127.html" },
    { name: "Pat Ryan", href: "https://example.test/r/official/R000579.html" },
  ],
};

test("bill keys keep the resolution type distinct", function () {
  assert.equal(billKey("H.R. 3495"), "hr3495");
  assert.equal(billKey("H.J.Res. 210"), "hjres210");
  assert.equal(billKey("S.Res. 979"), "sres979");
  assert.equal(billKey("S. 12"), "s12");
});

test("known bills are linked and unknown bills are left alone", function () {
  const spans = findSpans("The House passed H.R. 3495 and ignored H.R. 99999.", indexes);
  assert.deepEqual(
    spans.map(function (span) {
      return span.label;
    }),
    ["H.R. 3495"]
  );
  assert.equal(spans[0].href, indexes.bills.hr3495.href);
});

test("a joint resolution is not read as a house resolution or a house bill", function () {
  const spans = findSpans("See H.J.Res. 210 today.", indexes);
  assert.equal(spans.length, 1);
  assert.equal(spans[0].href, indexes.bills.hjres210.href);
});

test("U.S. is not read as a Senate bill", function () {
  assert.equal(findSpans("See U.S. 12.", indexes).length, 0);
  assert.equal(findSpans("S. 12 passed.", indexes).length, 1);
});

test("senate bills require the dotted form", function () {
  assert.equal(findSpans("S. 12 passed.", indexes).length, 1);
  assert.equal(findSpans("S 12 passed.", indexes).length, 0);
  assert.equal(findSpans("S.Res. 979 is live.", indexes)[0].href, indexes.bills.sres979.href);
});

test("only a full official name is linked", function () {
  const spans = findSpans("Maria Cantwell spoke. Cantwell did not.", indexes);
  assert.equal(spans.length, 1);
  assert.equal(spans[0].label, "Maria Cantwell");
  assert.equal(findSpans("Pat Ryan voted.", indexes)[0].href, indexes.officials[1].href);
});

test("overlapping matches keep the earlier span", function () {
  const spans = findSpans("H.R. 3495", indexes);
  assert.equal(spans.length, 1);
});

test("controls and links are not rewritten", function () {
  assert.equal(shouldSkip("A"), true);
  assert.equal(shouldSkip("SCRIPT"), true);
  assert.equal(shouldSkip("CODE"), true);
  assert.equal(shouldSkip("PRE"), true);
  assert.equal(shouldSkip("SELECT"), true);
  assert.equal(shouldSkip("OPTION"), true);
  assert.equal(shouldSkip("P"), false);
});

test("a name that ends in a period still matches", function () {
  const named = {
    bills: {},
    officials: [{ name: "Henry C. Johnson Jr.", href: "https://example.test/r/official/J000288.html" }],
  };
  const spans = findSpans("Henry C. Johnson Jr. spoke.", named);
  assert.equal(spans.length, 1);
  assert.equal(spans[0].label, "Henry C. Johnson Jr.");
});
