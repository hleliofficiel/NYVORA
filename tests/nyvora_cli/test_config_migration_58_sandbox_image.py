"""Migration 57→58: the former baked-in sandbox default is unset, never a user pin."""

import os
from unittest.mock import patch

import nyvora.yaml_io as yaml


def _run(tmp_path, config):
    from tests.migration_helpers import run_migrations

    (tmp_path / "config.yaml").write_text(yaml.safe_dump(config), encoding="utf-8")
    with patch.dict(os.environ, {"NYVORA_HOME": str(tmp_path)}):
        run_migrations(57, {"env_added": [], "config_added": [], "warnings": []}, quiet=True)
    return yaml.safe_load((tmp_path / "config.yaml").read_text(encoding="utf-8"))["terminal"]


def test_former_baked_in_default_is_unset_and_operator_pin_survives(tmp_path):
    terminal = _run(tmp_path, {"_config_version": 57, "terminal": {
        "backend": "docker",
        "docker_image": "nousresearch/nyvora-sandbox:desktop",
        "daytona_image": "nousresearch/nyvora-sandbox:desktop",
        "singularity_image": "docker://nousresearch/nyvora-sandbox:desktop",
        "modal_image": "ghcr.io/operator/custom:1",
    }})

    assert "docker_image" not in terminal
    assert "daytona_image" not in terminal
    assert "singularity_image" not in terminal
    assert terminal["modal_image"] == "ghcr.io/operator/custom:1"


def test_shipped_defaults_have_no_vendor_guest_or_sandbox():
    from nyvora.cli.config_defaults import DEFAULT_CONFIG, DEFAULT_SANDBOX_IMAGE

    assert DEFAULT_SANDBOX_IMAGE == ""
    assert DEFAULT_CONFIG["terminal"]["docker_image"] == ""
    assert DEFAULT_CONFIG["nous"]["guest"] is False
    assert DEFAULT_CONFIG["_config_version"] == 58
