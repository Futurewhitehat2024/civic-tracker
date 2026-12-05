/* Production feature flags. Values match platform/flags.json.
   Load this file before a page uses civicFlag:
   <script src="js/flags.js"></script>
   civicFlag(name) is true only when that flag is strictly true.
   A missing flag is off, and an off feature must not render. */
window.CIVIC_FLAGS = {
  "alerts": false,
  "digests": false,
  "push": false,
  "accounts": false,
  "api": false,
  "archiveSearch": false,
  "billing": false,
  "widgets": false,
  "forecasts": false,
  "peopleSearch": false,
  "legalReviewed": false
};
window.civicFlag = function (name) {
  var flags = window.CIVIC_FLAGS || {};
  return flags[name] === true;
};
