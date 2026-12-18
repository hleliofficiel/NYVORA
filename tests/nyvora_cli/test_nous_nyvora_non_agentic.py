"""Tests for the Nous-NYVORA-3/4 non-agentic warning detector.

Prior to this check, the warning fired on any model whose name contained
``"nyvora"`` anywhere (case-insensitive). That false-positived on unrelated
local Modelfiles such as ``nyvora-brain:qwen3-14b-ctx16k`` — a tool-capable
Qwen3 wrapper that happens to live under the "nyvora" tag namespace.

``is_nous_nyvora_non_agentic`` should only match the actual Nous Research
NYVORA-3 / NYVORA-4 chat family.
"""

from __future__ import annotations

import pytest

from nyvora.cli.model_switch import (
    _NYVORA_MODEL_WARNING,
    _check_nyvora_model_warning,
    is_nous_nyvora_non_agentic,
)


@pytest.mark.parametrize(
    "model_name",
    [
        "NousResearch/NYVORA-3-Llama-3.1-70B",
        "NousResearch/NYVORA-3-Llama-3.1-405B",
        "nyvora-3",
        "NYVORA-3",
        "nyvora-4",
        "nyvora-4-405b",
        "nyvora_4_70b",
        "openrouter/nyvora3:70b",
        "openrouter/nousresearch/nyvora-4-405b",
        "NousResearch/Nyvora3",
        "nyvora-3.1",
    ],
)
def test_matches_real_nous_nyvora_chat_models(model_name: str) -> None:
    assert is_nous_nyvora_non_agentic(model_name), (
        f"expected {model_name!r} to be flagged as Nous NYVORA 3/4"
    )
    assert _check_nyvora_model_warning(model_name) == _NYVORA_MODEL_WARNING


