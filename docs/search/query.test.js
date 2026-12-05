const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const { tokenize, search } = require("./query.js");

test("query script does not hard-code a brand name", function () {
  const source = fs.readFileSync(path.join(__dirname, "query.js"), "utf8");
  assert.equal(source.includes("GovWatcher"), false);
  assert.equal(source.includes("Civic Tracker"), false);
});

const index = {
  docs: [
    {
      title: "Housing Act",
      identifier: "H.R. 3495",
      href: "../r/bill/hr-3495-119.html",
    },
    {
      title: "Older housing bill",
      identifier: "H.R. 349",
      href: "../r/bill/hr-349-118.html",
    },
    {
      title: "Senate resolution",
      identifier: "S. 12",
      href: "../r/bill/sres-12-119.html",
    },
  ],
  terms: {
    housing: [0, 1],
    act: [0],
    hr: [0, 1],
    "3495": [0],
    "349": [1],
    older: [1],
    bill: [1],
    senate: [2],
    resolution: [2],
    s: [2],
    "12": [2],
  },
};

test("tokenize keeps bill numbers and drops punctuation", function () {
  assert.deepEqual(tokenize("H.R. 3495"), ["hr", "3495"]);
  assert.deepEqual(tokenize("H R 3495"), ["hr", "3495"]);
  assert.deepEqual(tokenize("Congress.gov"), ["congress", "gov"]);
  assert.deepEqual(tokenize("  "), []);
});

test("search requires every token and prefixes only the last one", function () {
  const hits = search(index, "H.R. 349", 10).map(function (doc) {
    return doc.identifier;
  });
  assert.deepEqual(hits, ["H.R. 3495", "H.R. 349"]);
});

test("an unknown token matches nothing", function () {
  assert.deepEqual(search(index, "H.R. 9999"), []);
});

test("a blank query matches nothing", function () {
  assert.deepEqual(search(index, "   "), []);
});

test("results stay in index order and honor the limit", function () {
  const hits = search(index, "housing", 1);
  assert.equal(hits.length, 1);
  assert.equal(hits[0].title, "Housing Act");
});

test("senate bill numbers stay exact when the number is one character", function () {
  assert.deepEqual(
    search(index, "S. 1", 10).map(function (doc) {
      return doc.identifier;
    }),
    [],
  );
  assert.equal(search(index, "S. 12", 10)[0].identifier, "S. 12");
});
