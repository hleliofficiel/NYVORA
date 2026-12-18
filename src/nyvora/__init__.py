"""NYVORA AGENT — independent personal intelligence system.

Product identity: NYVORA AGENT (see .nyvora/decisions/ADR-0002.md and the
ADR-0003 restructure proposal). This package is the primary codebase of
the product; modules land here incrementally from the foundation tree
under dependency analysis and parity tests (ADR-0003 plan).

See LICENSE for upstream foundation attribution.
The upstream copyright and permission notices are retained verbatim in
the repository LICENSE file, with an attribution summary in NOTICE.
Licensing is not product branding: no module in this package presents
the foundation as the product name.
"""

__all__ = ["__version__"]
__version__ = "0.1.0-phase0"

# Install only the persistence name mapping, never initialize storage here.
from . import _persistence_identity
from . import _redact_identity
from . import _utils_identity
from . import _providers_identity
from . import _terminal_identity
from . import _plugin_identity
from . import _cron_identity
