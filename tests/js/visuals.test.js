"use strict";

const fs = require("fs");
const path = require("path");
const vm = require("vm");

const source = fs.readFileSync(path.join(__dirname, "../../docs/js/visuals.js"), "utf8");
const sandbox = {
  window: {},
  document: {
    body: { getAttribute: function () { return null; } },
    querySelector: function () { return null; },
  },
};
sandbox.window = sandbox;
vm.runInNewContext(source, sandbox);

const parseVote = sandbox.window.GWVisuals.parseVote;
const house = parseVote("Passed. yeas 415, nays 5, present 0, not voting 12.");
if (!house || house.yea !== 415 || house.nay !== 5 || house.notVoting !== 12) {
  throw new Error("house vote summary was not parsed");
}
const senate = parseVote("Joint Resolution Passed (51-46)");
if (!senate || senate.yea !== 51 || senate.nay !== 46) {
  throw new Error("senate vote summary was not parsed");
}
if (parseVote("No vote totals in this sentence.") !== null) {
  throw new Error("a summary without totals should not draw a bar");
}
if (parseVote("Hearing notice (2024-01)") !== null) {
  throw new Error("a date in parentheses should not draw a vote bar");
}
