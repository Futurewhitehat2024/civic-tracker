/* Production flags. Off flags are not rendered. */
(function () {
  "use strict";
  var flags = {
    accounts: false,
    archiveSearch: false,
    savedSearches: false,
    watchlists: false,
    apiKeys: false,
    bulkExport: false,
    billing: false,
    privacySelfServe: false
  };
  Object.freeze(flags);
  window.SITE_FLAGS = flags;
})();
