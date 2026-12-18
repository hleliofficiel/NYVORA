"""A normal Python import owns synchronization, circularity and retry."""

import sys
from importlib import import_module

sys.modules[__name__] = import_module(__name__.removeprefix('nyvora.'))
