# Version manifest

`docs/legal/versions.json` is the list an account system uses when it records acceptance.

Each document has `id`, `title`, `version`, `effective`, `path` (under `docs/`), `sha256` of the published HTML bytes, and `requiresAcceptance`.

Store `id`, `version`, and `sha256` together. When the HTML changes, the digest changes and the version must change with it.

This site does not keep accounts, so it does not store acceptance itself.
