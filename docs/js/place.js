(function () {
  var flags = window.GW_FLAGS || {};
  var form = document.getElementById("address-form");
  if (flags["place.address"] !== true) {
    if (form) {
      form.remove();
    }
    return;
  }

  var COUNTIES = {
    "12021": "Collier County",
    "12071": "Lee County",
  };
  var LAYERS = [
    { id: 82, role: "county", label: "County on the Census map" },
    { id: 54, role: "congress", label: "Congressional district" },
    { id: 56, role: "senate", label: "State Senate district" },
    { id: 58, role: "house", label: "State House district" },
  ];
  var TIGER_SOURCE = "https://www2.census.gov/geo/tiger/TIGER2024/ADDRFEAT/";
  var TIGERWEB = "https://tigerweb.geo.census.gov/tigerweb/";

  var result = document.getElementById("place-result");
  var index = null;
  var indexError = "";
  var builtLabel = "Census TIGER/Line 2024 address ranges.";
  var requestId = 0;

  function setStatus(text) {
    result.replaceChildren();
    var paragraph = document.createElement("p");
    paragraph.className = "empty";
    paragraph.textContent = text;
    result.appendChild(paragraph);
  }

  function line(list, term, value) {
    var row = document.createElement("div");
    var label = document.createElement("dt");
    label.textContent = term;
    var data = document.createElement("dd");
    if (typeof value === "string") {
      data.textContent = value;
    } else {
      data.appendChild(value);
    }
    row.append(label, data);
    list.appendChild(row);
  }

  function link(href, text) {
    var anchor = document.createElement("a");
    anchor.href = href;
    anchor.textContent = text;
    return anchor;
  }

  function tigerUrl(layerId, longitude, latitude) {
    var params = new URLSearchParams({
      geometry: longitude + "," + latitude,
      geometryType: "esriGeometryPoint",
      inSR: "4326",
      spatialRel: "esriSpatialRelIntersects",
      outFields: "NAME,BASENAME,GEOID",
      returnGeometry: "false",
      f: "json",
    });
    return (
      "https://tigerweb.geo.census.gov/arcgis/rest/services/TIGERweb/tigerWMS_Current/MapServer/" +
      layerId +
      "/query?" +
      params.toString()
    );
  }

  function loadLayer(layer, hit) {
    return fetch(tigerUrl(layer.id, hit.longitude, hit.latitude))
      .then(function (response) {
        if (!response.ok) {
          throw new Error("HTTP " + response.status);
        }
        return response.json();
      })
      .then(function (body) {
        var feature = body.features && body.features[0];
        var attributes = (feature && feature.attributes) || {};
        return {
          role: layer.role,
          label: layer.label,
          name: attributes.NAME || attributes.BASENAME || "",
          geoid: attributes.GEOID || "",
        };
      })
      .catch(function () {
        return { role: layer.role, label: layer.label, name: "", geoid: "" };
      });
  }

  function render(hit, layers, retrieved) {
    result.replaceChildren();
    var heading = document.createElement("h2");
    heading.textContent = "Match";
    var list = document.createElement("dl");
    list.className = "card";
    var county = COUNTIES[hit.countyFips] || "County " + hit.countyFips;
    line(list, "County", county + " (FIPS " + hit.countyFips + ")");
    line(list, "Street range", hit.street + (hit.zipCode ? ", ZIP " + hit.zipCode : ""));
    line(
      list,
      "Approximate point",
      hit.latitude.toFixed(5) + ", " + hit.longitude.toFixed(5)
    );
    var districtCount = 0;
    layers.forEach(function (layer) {
      if (!layer.name || layer.role === "county") {
        return;
      }
      districtCount += 1;
      line(list, layer.label, layer.name);
    });
    var tigerCounty = layers.filter(function (layer) {
      return layer.role === "county";
    })[0];
    if (tigerCounty && tigerCounty.geoid && tigerCounty.geoid !== hit.countyFips) {
      line(
        list,
        "Census map county",
        (tigerCounty.name || tigerCounty.geoid) +
          ". That county is not the same as the street-range county."
      );
    }
    line(list, "Street index", builtLabel);
    if (flags["place.districts"] === true && districtCount > 0) {
      line(list, "Districts retrieved", retrieved);
    } else if (flags["place.districts"] === true) {
      line(list, "Districts", "Census TIGERweb did not return a district for this point.");
    }
    var source = document.createElement("p");
    source.className = "note";
    source.append(
      document.createTextNode("Street ranges: "),
      link(TIGER_SOURCE, "Census TIGER/Line 2024 ADDRFEAT"),
      document.createTextNode(". Districts: "),
      link(TIGERWEB, "Census TIGERweb"),
      document.createTextNode(
        " current vintage. The point is on the straight segment between the ends of the TIGER address feature, not on a building. " +
          "If this page and the Census file disagree, the Census file is the record. " +
          "Not a survey. Not legal, tax, or insurance advice. " +
          "The explanation on this page was drafted with automated tools."
      )
    );
    result.append(heading, list, source);
  }

  function lookup(address) {
    var ticket = ++requestId;
    var button = form.querySelector("button");
    function finish() {
      if (ticket === requestId) {
        button.disabled = false;
      }
    }
    button.disabled = true;
    if (indexError) {
      setStatus(indexError);
      finish();
      return;
    }
    if (!index) {
      setStatus("The street index is still loading.");
      finish();
      return;
    }
    var hit = window.PlaceGeo.geocode(index, address);
    if (!hit) {
      setStatus(
        "No single Collier or Lee street range matches that address. Add the ZIP code, or check the house number and street."
      );
      finish();
      return;
    }
    if (flags["place.districts"] !== true) {
      render(hit, [], "");
      finish();
      return;
    }
    setStatus("Reading districts from Census TIGERweb.");
    var retrieved = new Date().toISOString();
    Promise.all(
      LAYERS.map(function (layer) {
        return loadLayer(layer, hit);
      })
    ).then(function (layers) {
      if (ticket !== requestId) {
        return;
      }
      render(hit, layers, retrieved);
      finish();
    });
  }

  fetch("../data/place/streets.json")
    .then(function (response) {
      return response.ok ? response.json() : null;
    })
    .then(function (meta) {
      if (meta && meta.built) {
        builtLabel = "Census TIGER/Line " + (meta.vintage || "2024") + " address ranges, built " + meta.built + ".";
      }
    })
    .catch(function () {});

  fetch("../data/place/streets.bin")
    .then(function (response) {
      if (!response.ok) {
        throw new Error("HTTP " + response.status);
      }
      return response.arrayBuffer();
    })
    .then(function (buffer) {
      index = window.PlaceGeo.decodeIndex(buffer);
    })
    .catch(function () {
      indexError = "The Collier and Lee street index did not load.";
      setStatus(indexError);
    });

  form.addEventListener("submit", function (event) {
    event.preventDefault();
    var input = document.getElementById("address");
    lookup(input.value);
  });
})();
