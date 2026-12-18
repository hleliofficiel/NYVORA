"""Parity + security for the nyvora.yaml_io migration (ADR-0003).

Covers: identity of objects, YAML 1.1 booleans, malformed/empty docs,
nested structures, Unicode, aliases, duplicate keys, unsafe tags
(must never construct arbitrary objects), round-trip preservation,
and NYVORA-native import without loading nyvora.yaml_io.
"""

from __future__ import annotations

import io
import subprocess
import sys
from pathlib import Path

import pytest

_SRC = Path(__file__).resolve().parents[2] / "src"
_REPO = Path(__file__).resolve().parents[2]
if str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))
if str(_REPO) not in sys.path:
    sys.path.insert(0, str(_REPO))

import nyvora.yaml_io as hy
from nyvora.core import yaml_io as ny


def test_same_objects():
    for name in ("safe_load", "safe_dump", "roundtrip_yaml", "YAMLError",
                 "_RoundTripEmitter", "_Yaml11Resolver", "ROUNDTRIP_YAML_WIDTH"):
        assert getattr(hy, name) is getattr(ny, name), name


def test_yaml11_booleans():
    vals = hy.safe_load("a: yes\nb: no\nc: on\nd: off\n")
    assert vals == {"a": True, "b": False, "c": True, "d": False}
    # y/n/on/off as KEYS collapse to the same booleans -> duplicate-key error (upstream behavior).
    with pytest.raises(hy.YAMLError):
        hy.safe_load("on: 1\nyes: true\n")
    out = hy.safe_dump({"a": "off", "b": "yes", "c": "no"})
    assert "'off'" in out and "'yes'" in out and "'no'" in out  # quoted: strings, not bools
    assert hy.safe_load(out) == {"a": "off", "b": "yes", "c": "no"}


def test_nested_and_unicode():
    data = {"ключ": {"emoji": "☤ café", "list": [1, {"deep": [True, None]}]}, "empty": {}, "n": None}
    text = hy.safe_dump(data)
    assert "café" in text and "☤" in text  # allow_unicode: no escapes
    assert hy.safe_load(text) == data
    buf = io.StringIO()
    hy.safe_dump(data, buf)
    assert hy.safe_load(buf.getvalue()) == data


def test_empty_and_malformed():
    assert hy.safe_load("") is None
    assert hy.safe_load("\n# only a comment\n") is None
    assert hy.safe_load("[]") == [] and hy.safe_load("{}") == {}
    with pytest.raises(hy.YAMLError):
        hy.safe_load("a: [1, 2\nb: {unclosed")
    with pytest.raises(hy.YAMLError):
        hy.safe_load("\tbad: tab-indent\n")


def test_duplicate_keys_rejected():
    with pytest.raises(hy.YAMLError):
        hy.safe_load("a: 1\na: 2\n")


def test_aliases_resolve_as_data():
    data = hy.safe_load("base: &b\n  x: 1\nref: *b\n")
    assert data == {"base": {"x": 1}, "ref": {"x": 1}}


def test_unsafe_tags_never_construct():
    payloads = [
        "!!python/object:os.system [echo pwned]\n",
        "!!python/object/new:os.system ['echo pwned']\n",
        "!!python/name:os.system\n",
        "x: !!python/module:os\n",
    ]
    for payload in payloads:
        with pytest.raises(hy.YAMLError):
            hy.safe_load(payload)


def test_roundtrip_preserves_comments_and_quotes():
    text = "# header\nkey: 'single'  # trailing\nother: \"double\"\nempty:\n"
    editor = hy.roundtrip_yaml()
    data = editor.load(text)
    buf = io.StringIO()
    editor.dump(data, buf)
    out = buf.getvalue()
    assert "# header" in out and "# trailing" in out
    assert "'single'" in out and '"double"' in out
    assert hy.safe_load(out)["key"] == "single"


def test_stream_and_bytes_inputs():
    assert hy.safe_load(io.StringIO("a: 1\n")) == {"a": 1}
    assert hy.safe_load(b"a: 1\n") == {"a": 1}
    assert hy.safe_load(io.BytesIO(b"a: 1\n")) == {"a": 1}


def test_nyvora_native_without_legacy(tmp_path):
    code = (
        "import sys; sys.path.insert(0, %r)\n"
        "from nyvora.core import yaml_io as ny\n"
        "assert 'nyvora.yaml_io' not in sys.modules, 'legacy yaml loaded'\n"
        "data = ny.safe_load('a: yes\\n')\n"
        "assert data == {'a': True}, data\n"
        "try:\n"
        "    ny.safe_load('!!python/object:os.system [id]\\n')\n"
        "    raise AssertionError('unsafe tag accepted')\n"
        "except ny.YAMLError:\n"
        "    pass\n"
        "print('nyvora-native yaml OK')\n"
    ) % (str(_SRC),)
    result = subprocess.run(
        [sys.executable, "-c", code], capture_output=True, text=True,
        timeout=120, cwd=str(tmp_path),
        env={"HOME": str(tmp_path), "PATH": "/usr/bin:/bin", "PYTHONPATH": str(_SRC)},
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "nyvora-native yaml OK" in result.stdout
