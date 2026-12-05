/* Street-centerline matcher. The byte layout matches platform/geo/index.py. */
(function (root, factory) {
  var api = factory();
  if (typeof module === "object" && module.exports) {
    module.exports = api;
  }
  root.PlaceGeo = api;
})(typeof globalThis !== "undefined" ? globalThis : this, function () {
  var DIRECTIONS = {
    NORTH: "N",
    SOUTH: "S",
    EAST: "E",
    WEST: "W",
    NORTHEAST: "NE",
    NORTHWEST: "NW",
    SOUTHEAST: "SE",
    SOUTHWEST: "SW",
  };
  var SUFFIXES = {
    STREET: "ST",
    AVENUE: "AVE",
    BOULEVARD: "BLVD",
    DRIVE: "DR",
    ROAD: "RD",
    LANE: "LN",
    COURT: "CT",
    CIRCLE: "CIR",
    PARKWAY: "PKWY",
    PLACE: "PL",
    TERRACE: "TER",
    TRAIL: "TRL",
    HIGHWAY: "HWY",
    SQUARE: "SQ",
    ALLEY: "ALY",
    CROSSING: "XING",
    POINT: "PT",
    COVE: "CV",
    EXPRESSWAY: "EXPY",
    FREEWAY: "FWY",
  };
  var ORDINAL_WORDS = {
    FIRST: "1ST",
    SECOND: "2ND",
    THIRD: "3RD",
    FOURTH: "4TH",
    FIFTH: "5TH",
    SIXTH: "6TH",
    SEVENTH: "7TH",
    EIGHTH: "8TH",
    NINTH: "9TH",
    TENTH: "10TH",
    ELEVENTH: "11TH",
    TWELFTH: "12TH",
  };
  var ORDINAL_NUMBERS = {};
  Object.keys(ORDINAL_WORDS).forEach(function (word) {
    ORDINAL_NUMBERS[ORDINAL_WORDS[word]] = word;
  });

  function wordsOf(raw) {
    var chunks = String(raw || "")
      .toUpperCase()
      .replace(/[,.#]/g, " ")
      .split(/\s+/);
    var words = [];
    chunks.forEach(function (chunk) {
      if (!chunk) {
        return;
      }
      var zipParts = chunk.split("-");
      if (
        zipParts.length === 2 &&
        /^[0-9]{5}$/.test(zipParts[0]) &&
        /^[0-9]+$/.test(zipParts[1])
      ) {
        words.push(zipParts[0]);
        return;
      }
      var token = chunk.replace(/[^A-Z0-9]/g, "");
      if (!token) {
        return;
      }
      words.push(DIRECTIONS[token] || SUFFIXES[token] || token);
    });
    return words;
  }

  function houseNumber(token) {
    var index = 0;
    while (index < token.length && token.charCodeAt(index) >= 48 && token.charCodeAt(index) <= 57) {
      index += 1;
    }
    if (index === 0) {
      return null;
    }
    var rest = token.slice(index);
    if (rest === "" || (rest.length === 1 && rest >= "A" && rest <= "Z")) {
      return parseInt(token.slice(0, index), 10);
    }
    return null;
  }

  function parseAddress(raw) {
    var words = wordsOf(raw);
    var zipCode = "";
    if (words.length && /^[0-9]{5}$/.test(words[words.length - 1])) {
      zipCode = words.pop();
    }
    var house = null;
    var street = words.join(" ");
    for (var i = 0; i < words.length; i += 1) {
      var number = houseNumber(words[i]);
      if (number === null) {
        continue;
      }
      house = number;
      street = words.slice(i + 1).join(" ");
      break;
    }
    return { houseNumber: house, street: street, zipCode: zipCode };
  }

  function streetVariants(street) {
    var parts = street.split(" ");
    var swapped = [];
    var changed = false;
    parts.forEach(function (part) {
      if (ORDINAL_WORDS[part]) {
        swapped.push(ORDINAL_WORDS[part]);
        changed = true;
      } else if (ORDINAL_NUMBERS[part]) {
        swapped.push(ORDINAL_NUMBERS[part]);
        changed = true;
      } else {
        swapped.push(part);
      }
    });
    return changed ? [street, swapped.join(" ")] : [street];
  }

  function decodeIndex(buffer) {
    var view = new DataView(buffer);
    var magic = String.fromCharCode(
      view.getUint8(0),
      view.getUint8(1),
      view.getUint8(2),
      view.getUint8(3)
    );
    if (magic !== "GWST" || view.getUint8(4) !== 1) {
      throw new Error("street index header is not GWST version 1");
    }
    var nameCount = view.getUint16(6, true);
    var offset = 12;
    var decoder = new TextDecoder("utf-8");
    var names = [];
    for (var i = 0; i < nameCount; i += 1) {
      var length = view.getUint8(offset);
      offset += 1;
      names.push(decoder.decode(new Uint8Array(buffer, offset, length)));
      offset += length;
    }
    var rangeCount = view.getUint32(offset, true);
    offset += 4;
    var byName = new Map();
    for (var rangeIndex = 0; rangeIndex < rangeCount; rangeIndex += 1) {
      var nameIdx = view.getUint16(offset, true);
      var fips = view.getUint16(offset + 2, true);
      var zip = view.getUint16(offset + 4, true);
      var item = {
        name: names[nameIdx],
        fips: String(fips).padStart(5, "0"),
        zip: zip ? String(zip).padStart(5, "0") : "",
        start: view.getInt32(offset + 6, true),
        end: view.getInt32(offset + 10, true),
        parity: view.getUint8(offset + 14),
        lon1: view.getInt32(offset + 15, true) / 1e6,
        lat1: view.getInt32(offset + 19, true) / 1e6,
        lon2: view.getInt32(offset + 23, true) / 1e6,
        lat2: view.getInt32(offset + 27, true) / 1e6,
      };
      offset += 31;
      if (!byName.has(item.name)) {
        byName.set(item.name, []);
      }
      byName.get(item.name).push(item);
    }
    if (offset !== buffer.byteLength) {
      throw new Error("street index has trailing bytes");
    }
    return { byName: byName };
  }

  var CITY_COUNTY = [
    ["FORT MYERS BEACH", "12071"],
    ["NORTH FORT MYERS", "12071"],
    ["CAPE CORAL", "12071"],
    ["BONITA SPRINGS", "12071"],
    ["LEHIGH ACRES", "12071"],
    ["MARCO ISLAND", "12021"],
    ["EVERGLADES CITY", "12021"],
    ["AVE MARIA", "12021"],
    ["GOLDEN GATE", "12021"],
    ["FORT MYERS", "12071"],
    ["NAPLES", "12021"],
    ["IMMOKALEE", "12021"],
    ["SANIBEL", "12071"],
    ["ESTERO", "12071"],
    ["BOKEELIA", "12071"],
  ];

  function containsHouse(item, house) {
    var low = Math.min(item.start, item.end);
    var high = Math.max(item.start, item.end);
    return house >= low && house <= high && parityOk(item.parity, house);
  }

  function cityFips(tokens) {
    for (var i = 0; i < CITY_COUNTY.length; i += 1) {
      var parts = CITY_COUNTY[i][0].split(" ");
      for (var start = 0; start <= tokens.length - parts.length; start += 1) {
        var same = true;
        for (var j = 0; j < parts.length; j += 1) {
          if (tokens[start + j] !== parts[j]) {
            same = false;
            break;
          }
        }
        if (same) {
          return CITY_COUNTY[i][1];
        }
      }
    }
    return "";
  }

  var DIRECTION_TOKENS = { N: true, S: true, E: true, W: true, NE: true, NW: true, SE: true, SW: true };

  function streetNames(index, prefix) {
    var names = [];
    if (index.byName.has(prefix)) {
      names.push(prefix);
    }
    var extension = prefix + " ";
    index.byName.forEach(function (_ranges, name) {
      if (name.indexOf(extension) === 0 && DIRECTION_TOKENS[name.slice(extension.length)]) {
        names.push(name);
      }
    });
    return names;
  }

  function chooseRange(ranges, zipCode, city) {
    var viable = ranges.slice();
    if (city) {
      viable = viable.filter(function (item) {
        return item.fips === city;
      });
      if (!viable.length) {
        return null;
      }
    }
    if (zipCode) {
      var inZip = viable.filter(function (item) {
        return item.zip === zipCode;
      });
      if (inZip.length) {
        viable = inZip;
      }
    }
    var seenZip = {};
    viable.forEach(function (item) {
      if (item.zip) {
        seenZip[item.zip] = true;
      }
    });
    if (Object.keys(seenZip).length > 1) {
      return null;
    }
    var county = viable[0].fips;
    for (var i = 1; i < viable.length; i += 1) {
      if (viable[i].fips !== county) {
        return null;
      }
    }
    viable.sort(function (a, b) {
      var span = Math.abs(a.end - a.start) - Math.abs(b.end - b.start);
      if (span) {
        return span;
      }
      if (a.start !== b.start) {
        return a.start - b.start;
      }
      return a.end - b.end;
    });
    return viable[0];
  }

  function parityOk(parity, house) {
    if (parity === 1) {
      return house % 2 === 1;
    }
    if (parity === 2) {
      return house % 2 === 0;
    }
    return true;
  }

  function lookup(index, street, house, zipCode) {
    var tokens = street.split(" ").filter(Boolean);
    if (tokens.length && tokens[tokens.length - 1] === "FL") {
      tokens.pop();
    }
    for (var length = tokens.length; length > 0; length -= 1) {
      var prefix = tokens.slice(0, length).join(" ");
      var ranges = [];
      streetNames(index, prefix).forEach(function (name) {
        index.byName.get(name).forEach(function (item) {
          if (containsHouse(item, house)) {
            ranges.push(item);
          }
        });
      });
      if (!ranges.length) {
        continue;
      }
      var best = chooseRange(ranges, zipCode, cityFips(tokens.slice(length)));
      if (!best) {
        return null;
      }
      var fraction = best.start === best.end ? 0.5 : (house - best.start) / (best.end - best.start);
      fraction = Math.min(1, Math.max(0, fraction));
      return {
        countyFips: best.fips,
        latitude: best.lat1 + (best.lat2 - best.lat1) * fraction,
        longitude: best.lon1 + (best.lon2 - best.lon1) * fraction,
        houseNumber: house,
        street: best.name,
        zipCode: best.zip,
      };
    }
    return null;
  }

  function geocode(index, address) {
    var parsed = parseAddress(address);
    if (parsed.houseNumber === null || !parsed.street) {
      return null;
    }
    var variants = streetVariants(parsed.street);
    for (var i = 0; i < variants.length; i += 1) {
      var hit = lookup(index, variants[i], parsed.houseNumber, parsed.zipCode);
      if (hit) {
        return hit;
      }
    }
    return null;
  }

  return {
    decodeIndex: decodeIndex,
    geocode: geocode,
    parseAddress: parseAddress,
  };
});
