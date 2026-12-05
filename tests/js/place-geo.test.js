"use strict";

const fs = require("fs");
const path = require("path");
const geo = require("../../docs/js/place-geo.js");

const root = path.resolve(__dirname, "../..");
const file = fs.readFileSync(path.join(root, "docs/data/place/streets.bin"));
const bytes = file.buffer.slice(file.byteOffset, file.byteOffset + file.byteLength);
const index = geo.decodeIndex(bytes);
const rows = JSON.parse(fs.readFileSync(path.join(root, "tests/fixtures/geo/collier_lee_20.json"), "utf8"));

function meters(lat1, lon1, lat2, lon2) {
  const p1 = (lat1 * Math.PI) / 180;
  const l1 = (lon1 * Math.PI) / 180;
  const p2 = (lat2 * Math.PI) / 180;
  const l2 = (lon2 * Math.PI) / 180;
  const dlat = p2 - p1;
  const dlon = l2 - l1;
  const h = Math.sin(dlat / 2) ** 2 + Math.cos(p1) * Math.cos(p2) * Math.sin(dlon / 2) ** 2;
  return 2 * 6371000 * Math.asin(Math.min(1, Math.sqrt(h)));
}

if (rows.length !== 20) {
  throw new Error("expected 20 addresses, got " + rows.length);
}

rows.forEach(function (row) {
  const hit = geo.geocode(index, row.input);
  if (!hit) {
    throw new Error("no match for " + row.matched);
  }
  if (hit.countyFips !== row.countyFips) {
    throw new Error(row.matched + " county " + hit.countyFips);
  }
  const distance = meters(row.latitude, row.longitude, hit.latitude, hit.longitude);
  if (distance > 250) {
    throw new Error(row.matched + " is " + distance.toFixed(0) + " m off");
  }
});

if (geo.geocode(index, "101 1st Street") !== null) {
  throw new Error("a shared street with no ZIP guessed a county");
}
const naples = geo.geocode(index, "101 1st Street, Naples");
if (naples && naples.countyFips !== "12021") {
  throw new Error("Naples 1st Street was " + JSON.stringify(naples));
}
if (geo.geocode(index, "100 Estero Bay Ln") !== null) {
  throw new Error("Estero Bay Lane matched a different street");
}
if (geo.geocode(index, "101 1st Street, Fort Myers") !== null) {
  throw new Error("Fort Myers 1st Street guessed a ZIP");
}

const outside = geo.geocode(index, "1600 Pennsylvania Avenue NW, Washington, DC 20500");
if (outside !== null) {
  throw new Error("matched an address outside Collier and Lee");
}

console.log("place-geo.js matched 20 Collier and Lee addresses");
