from __future__ import annotations

import os
from pathlib import Path
import subprocess
import sys


def test_platform_modules_only_import_stdlib_and_nyvora_hostplatform() -> None:
    root = Path(__file__).resolve().parents[2]
    code = """
import sys
before = set(sys.modules)
import nyvora.hostplatform.host.facts
import nyvora.hostplatform.host.gpu_adapters
import nyvora.hostplatform.host.cuda_driver
import nyvora.hostplatform.host.runtime
import nyvora.hostplatform.host.products
import nyvora.hostplatform.host.summary
import nyvora.hostplatform.declaration
import nyvora.hostplatform.resolver
import nyvora.hostplatform.resolver.app
import nyvora.hostplatform.resolver.availability
import nyvora.hostplatform.resolver.known_dirs
new_top_levels = {name.partition('.')[0] for name in set(sys.modules) - before}
unexpected = sorted(
    name
    for name in new_top_levels
    if name not in sys.stdlib_module_names and not name.startswith('nyvora.hostplatform')
)
assert not unexpected, unexpected
"""
    env = os.environ.copy()
    env["PYTHONPATH"] = "."

    subprocess.run(
        [sys.executable, "-c", code],
        cwd=root,
        env=env,
        check=True,
    )
