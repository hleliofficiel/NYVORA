"""agent.redact_nyvora_home compatibility entry point; execute only in the canonical namespace.

Foundation attribution: the moved implementation originates in
NYVORA Agent (MIT, (c) Nous Research) — see LICENSE and NOTICE.
"""

import sys as _sys
from pathlib import Path as _Path

_src = _Path(__file__).resolve().parents[1] / "src"
if (_src / "nyvora" / "agent" / "redact_nyvora_home.py").is_file():
    if str(_src) not in _sys.path:
        _sys.path.insert(0, str(_src))
    import nyvora as _nyvora
    from nyvora._redact_identity import execute as _execute

    _module = _sys.modules[__name__]
    _execute(_module)
    _globals = _module.__dict__
    _globals.pop('_execute', None)
    _globals.pop('_nyvora', None)  # noqa: F821 - deleted after use; module globals are replaced by execute()
