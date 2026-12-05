"""Import contract for the site's Intel products.

The public site does not render these products unless ``intelProducts`` is on.
That flag ships off.
"""

SCHEMA_VERSION = "1.0.0"
CONTRACT_ID = "govwatcher-intel-import"

__all__ = ["CONTRACT_ID", "SCHEMA_VERSION"]
