"""Public, content-addressed copies of reviewed binary inputs."""
from __future__ import annotations

import json
import os
from pathlib import Path
import re

from pm.downloader import Source
from pm.index_config import npm_registry, npm_registry_url

_LAYOUT = json.loads(Path(__file__).with_name("artifact-mirror.json").read_text(encoding="utf-8-sig"))
KEY_PREFIX = _LAYOUT["prefix"]
# NYVORA ships no hosted artifact mirror: the origin is operator-configured
# (NYVORA_ARTIFACT_MIRROR_URL); empty disables mirror fallbacks entirely and
# pinned inputs come only from their upstream registry URLs.
MIRROR_ORIGIN = os.environ.get("NYVORA_ARTIFACT_MIRROR_URL", "").rstrip("/")
PUBLIC_PREFIX = MIRROR_ORIGIN + "/" + KEY_PREFIX if MIRROR_ORIGIN else ""


def object_key(sha256: str) -> str:
    if not isinstance(sha256, str) or not re.fullmatch(r"[a-f0-9]{64}", sha256):
        raise ValueError("A pinned input requires a full lowercase SHA256")
    return KEY_PREFIX + sha256


def mirror_url(sha256: str) -> str:
    object_key(sha256)
    if not PUBLIC_PREFIX:
        raise ValueError("no artifact mirror is configured (NYVORA_ARTIFACT_MIRROR_URL)")
    return PUBLIC_PREFIX + sha256


def pinned_source(url: str, dest: Path, sha256: str) -> Source:
    archive = mirror_url(sha256) if PUBLIC_PREFIX else ""
    # The lock records registry.npmjs.org; a user's npm mirror serves the same pinned bytes (#123132).
    mirrored = npm_registry_url(url, os.environ)
    # A LAN registry is often plain http (#150032). Only its rewritten URL may use it.
    registry = npm_registry(os.environ) if mirrored != url else ""
    fallbacks = (archive,) if archive and mirrored != archive else ()
    return Source(mirrored, dest, sha256, fallbacks=fallbacks,
                  http_mirror=registry if registry.startswith("http://") else "")
