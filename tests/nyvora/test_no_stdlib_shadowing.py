"""P0 regression guard: NYVORA core module names must never shadow
the standard library.

The defect: `src/nyvora/core/bootstrap.py` computed its root as
`Path(__file__).parent` (correct at the pre-move location, wrong
after the move to src/nyvora/core/), planting `src/nyvora/core`
itself on sys.path. `import platform` in nyvora.cli.config then
bound NYVORA's `nyvora/core/platform.py` instead of stdlib platform,
crashing every CLI path beyond --version.

Two permanent guards:
1. No file in src/nyvora/core/ may carry a stdlib module name.
2. After the real bootstrap chain runs, bare `import platform` /
   `import time` still bind the standard library.
"""

import ast
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
CORE_DIR = REPO / "src" / "nyvora" / "core"


def test_no_core_module_shadows_stdlib():
    stdlib = sys.stdlib_module_names
    offenders = [
        p.name
        for p in CORE_DIR.glob("*.py")
        if p.stem != "__init__" and p.stem in stdlib
    ]
    assert not offenders, f"stdlib-shadowing core modules: {offenders}"


def test_stdlib_platform_and_time_survive_bootstrap_chain():
    code = (
        "import sys\n"
        f"sys.path.insert(0, {str(REPO)!r})\n"
        "sys.argv = ['nyvora', '--help']\n"
        "import platform, time\n"
        "assert hasattr(platform, 'system'), 'stdlib platform shadowed'\n"
        "assert hasattr(time, 'monotonic'), 'stdlib time shadowed'\n"
        "import nyvora.constants, nyvora.bootstrap  # full shim chain\n"
        "import platform as p2, time as t2\n"
        "assert hasattr(p2, 'system'), 'stdlib platform shadowed after shims'\n"
        "assert hasattr(t2, 'monotonic'), 'stdlib time shadowed after shims'\n"
        "assert 'nyvora/core' not in ' '.join(sys.path), 'core dir planted on sys.path'\n"
        "print('STDLIB-INTACT')\n"
    )
    r = subprocess.run(
        [sys.executable, "-c", code],
        capture_output=True, text=True, timeout=180, cwd=str(REPO),
    )
    assert "STDLIB-INTACT" in r.stdout, (r.stdout, r.stderr[-2000:])


def test_core_files_do_not_bare_import_core_siblings():
    """Bare `import platform`/`import time` inside core files would be
    the same hazard in-process; core code must use dotted imports."""
    core_names = {p.stem for p in CORE_DIR.glob("*.py")}
    bad = []
    for p in sorted(CORE_DIR.glob("*.py")):
        tree = ast.parse(p.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for a in node.names:
                    if a.name.split(".")[0] in core_names and a.name not in (
                        "platform", "time",
                    ):
                        bad.append(f"{p.name}: import {a.name}")
    # platform/time bare imports are stdlib-intended (asserted above to
    # resolve to stdlib); anything else matching a core stem is a bug.
    assert not bad, bad
