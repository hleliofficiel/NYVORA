"""Managed Modal environment backed by tool-gateway.

Deliberately overrides :meth:`BaseEnvironment.execute`: the tool-gateway does command
preparation, CWD tracking and env-snapshot management server-side, so the base
``_wrap_command`` / ``_wait_for_process`` / snapshot machinery does not apply.
"""

from __future__ import annotations

import json
import logging
import os
import requests
import sys
import time
import uuid
from typing import Any, Dict, Optional

from terminal_backends.environment import BaseEnvironment, touch_activity_if_due
from tools.context import is_interrupted
from terminal_backends.sudo_askpass import fill_timeout_token


def _current_module_attr(name, attr, fallback):
    """Current ``sys.modules[name].attr``, or *fallback* when the entry is absent.

    The single-object identity mechanism executes this module once
    under the canonical name, so import-time ``from ... import``
    bindings freeze whichever module was loaded first.  A harness
    that installs a fake ``sys.modules`` entry *after* the real
    module executed (or a fresh fake module object per test) is then
    invisible to those frozen names -- and adopting the already
    executed canonical class defeats the harness's dummy
    ``BaseEnvironment`` entirely.  Resolving the seam attributes
    through ``sys.modules`` per call (mirroring
    :func:`resolve_managed_tool_gateway`) keeps them patchable under
    either spelling.  When no entry is loaded the import-time
    binding is used, preserving normal production behaviour.
    """
    module = sys.modules.get(name)
    if module is None:
        return fallback
    try:
        return getattr(module, attr)
    except AttributeError:
        return fallback


def _is_foreign_base():
    """True when the class this instance actually inherits is NOT the
    currently published ``terminal_backends.environment.BaseEnvironment``.

    Happens when identity adoption hands back the canonical class
    executed against the real environment module while a harness has
    since replaced ``sys.modules['terminal_backends.environment']``
    with a dummy (or vice versa).  ``BaseEnvironment`` below is the
    import-time frozen binding, so it cannot be trusted for this
    identity check -- compare against the live ``sys.modules``
    entry instead.
    """
    current_env = sys.modules.get("terminal_backends.environment")
    current_base = getattr(current_env, "BaseEnvironment", None) if current_env is not None else None
    return current_base is not None and BaseEnvironment is not current_base


def resolve_managed_tool_gateway(vendor):
    """Resolve ``tools.managed_tool_gateway`` through ``sys.modules`` at call time.

    The single-object identity mechanism executes this module once under
    the canonical name, so an import-time ``from ... import`` binding
    freezes whichever gateway module was loaded first — a later
    ``sys.modules`` replacement (test harnesses, embedders) is then
    invisible. Looking the module up per call keeps the seam patchable
    under either spelling.
    """
    current = sys.modules.get("tools.managed_tool_gateway")
    if current is None:
        raise ImportError("tools.managed_tool_gateway is not loaded")
    return current.resolve_managed_tool_gateway(vendor)

logger = logging.getLogger(__name__)

_TERMINAL_EXEC_STATUSES = frozenset({"completed", "failed", "cancelled", "timeout"})
_CLIENT_TIMEOUT_GRACE_SECONDS = 10.0


def _coerce_number(value: Any, default: float) -> float:
    try:
        return default if value is None else float(value)
    except (TypeError, ValueError):
        return default


def _request_timeout_env(name: str, default: float) -> float:
    value = _coerce_number(os.getenv(name), default)
    return value if value > 0 else default


def _result(output: str, returncode: int = 1) -> dict:
    return {"output": output, "returncode": returncode}


class ManagedModalEnvironment(BaseEnvironment):
    """Gateway-owned Modal sandbox with NYVORA-compatible execute/cleanup."""

    _stdin_mode = "payload"
    # The askpass prologue checks sudo ``-A`` support inside each command, so no capability probe
    # runs here (a timed-out probe could only be cancelled by stopping the sandbox).
    _sudo_askpass_runtime_checked = True
    _CONNECT_TIMEOUT_SECONDS = _request_timeout_env("TERMINAL_MANAGED_MODAL_CONNECT_TIMEOUT_SECONDS", 1.0)
    _POLL_READ_TIMEOUT_SECONDS = _request_timeout_env("TERMINAL_MANAGED_MODAL_POLL_READ_TIMEOUT_SECONDS", 5.0)
    _CANCEL_READ_TIMEOUT_SECONDS = _request_timeout_env("TERMINAL_MANAGED_MODAL_CANCEL_READ_TIMEOUT_SECONDS", 5.0)

    def __init__(self, image: str, cwd: str = "/root", timeout: int = 60,
                 modal_sandbox_kwargs: Optional[dict[str, Any]] = None,
                 persistent_filesystem: bool = True, task_id: str = "default"):
        # Base __init__ seam: when a harness replaced
        # terminal_backends.environment after this canonical class was
        # adopted (so BaseEnvironment above is frozen to the real
        # class), initialise through the *currently published* base
        # the harness expects; otherwise the frozen binding is the
        # real base and this is the normal path.
        if _is_foreign_base():
            _current_module_attr(
                "terminal_backends.environment", "BaseEnvironment", BaseEnvironment
            ).__init__(self, cwd=cwd, timeout=timeout)
        else:
            super().__init__(cwd=cwd, timeout=timeout)
        # Managed Modal does not sync or mount host credential files.
        # Per-call sys.modules lookup (not a plain import): a harness
        # fake installed after the real module executed must win.
        get_credential_file_mounts = _current_module_attr(
            "terminal_backends.credential_files", "get_credential_file_mounts", None
        )
        if get_credential_file_mounts is not None and get_credential_file_mounts():
            raise ValueError(
                "Managed Modal does not support host credential-file passthrough. "
                "Use TERMINAL_MODAL_MODE=direct when skills or config require "
                "credential files inside the sandbox."
            )
        gateway = resolve_managed_tool_gateway("modal")  # module-attr lookup above
        if gateway is None:
            raise ValueError("Managed Modal requires a configured tool gateway and Nous user token")
        self._gateway_origin = gateway.gateway_origin.rstrip("/")
        self._nous_user_token = gateway.nous_user_token
        self._task_id, self._persistent, self._image = task_id, persistent_filesystem, image
        self._sandbox_kwargs = dict(modal_sandbox_kwargs or {})
        self._create_idempotency_key = str(uuid.uuid4())
        self._sandbox_id = self._create_sandbox()

    def _prepare_command_dispatch(self, command: str) -> tuple[str, Optional[str]]:
        """Prepare *command* through the base class the caller actually sees.

        When identity adoption froze this class onto the real
        ``BaseEnvironment`` but a harness has since published a dummy
        ``terminal_backends.environment`` in ``sys.modules`` (whose
        ``_prepare_command`` is a plain passthrough), dispatch to
        that dummy's implementation -- calling the frozen real
        ``_prepare_command`` would drag in the real sudo machinery
        (``tools.terminal_tool`` -> ``tools.registry`` -> the very
        fake ``tools.context`` the harness installed) and fail with
        an ImportError unrelated to this command.  When the bases
        agree (production, and the real-class suite) this delegates
        to ``self._prepare_command`` unchanged, preserving sudo
        rewriting for the real class.
        """
        if not _is_foreign_base():
            return self._prepare_command(command)
        current_base = _current_module_attr(
            "terminal_backends.environment", "BaseEnvironment", None
        )
        prepare = getattr(current_base, "_prepare_command", None) if current_base is not None else None
        if prepare is None:
            return (command, None)
        return prepare(self, command)

    def execute(self, command: str, cwd: str = "", *, timeout: int | None = None, stdin_data: str | None = None,
                rewrite_compound_background: bool = True, bounded_capture: bool = False,
                allow_cwd_fallback: bool = False) -> dict:
        # Signature parity with BaseEnvironment.execute only: the gateway runs commands
        # explicitly (no shell background rewriting) and returns the remote result in one
        # payload, so streaming-time bounding does not apply (the terminal tool's final
        # truncation still caps it), and the gateway resolves the cwd itself.
        del rewrite_compound_background, bounded_capture, allow_cwd_fallback
        exec_command, sudo_stdin = self._prepare_command_dispatch(command)
        if sudo_stdin is not None:
            # Password lines lead the request's stdin, merged as in BaseEnvironment.execute.
            stdin_data = sudo_stdin + (stdin_data or "")
        timeout = timeout or self.timeout
        exec_command = _current_module_attr(
            "terminal_backends.sudo_askpass", "fill_timeout_token", fill_timeout_token
        )(exec_command, timeout)
        exec_id = str(uuid.uuid4())
        payload: dict[str, Any] = {"execId": exec_id, "command": exec_command, "cwd": cwd or self.cwd,
                                   "timeoutMs": int(timeout * 1000)}
        if stdin_data is not None:
            payload["stdinData"] = stdin_data
        try:
            response = self._request("POST", f"/v1/sandboxes/{self._sandbox_id}/execs", json=payload, timeout=10)
            body = response.json() if response.status_code < 400 else None
        except Exception as exc:
            return _result(f"Managed Modal exec failed: {exc}")
        if body is None:
            return _result(self._format_error("Managed Modal exec failed", response))
        if (final := self._result_from_body(body)) is not None:
            return final
        if body.get("execId") != exec_id:
            return _result("Managed Modal exec start did not return the expected exec id")
        deadline = time.monotonic() + timeout + _CLIENT_TIMEOUT_GRACE_SECONDS
        _now = time.monotonic()
        _activity_state = {"last_touch": _now, "start": _now}
        while True:
            if _current_module_attr("tools.context", "is_interrupted", is_interrupted)():
                self._cancel_exec(exec_id)
                return _result("[Command interrupted - Modal sandbox exec cancelled]", 130)
            try:
                if (result := self._poll_exec(exec_id)) is not None:
                    return result
            except Exception as exc:
                return _result(f"Managed Modal exec failed: {exc}")
            if time.monotonic() >= deadline:
                self._cancel_exec(exec_id)
                return _result(f"Managed Modal exec timed out after {timeout}s", 124)
            _current_module_attr(
                "terminal_backends.environment", "touch_activity_if_due", touch_activity_if_due
            )(_activity_state, "modal command running")
            time.sleep(0.25)

    @staticmethod
    def _result_from_body(body: dict) -> dict | None:
        """Final result dict if the exec body reports a terminal status, else ``None``."""
        if body.get("status") in _TERMINAL_EXEC_STATUSES:
            return _result(body.get("output", ""), body.get("returncode", 1))

    def _poll_exec(self, exec_id: str) -> dict | None:
        try:
            response = self._request("GET", f"/v1/sandboxes/{self._sandbox_id}/execs/{exec_id}",
                                     timeout=(self._CONNECT_TIMEOUT_SECONDS, self._POLL_READ_TIMEOUT_SECONDS))
        except Exception as exc:
            return _result(f"Managed Modal exec poll failed: {exc}")
        if response.status_code == 404:
            return _result("Managed Modal exec not found")
        if response.status_code >= 400:
            return _result(self._format_error("Managed Modal exec poll failed", response))
        return self._result_from_body(response.json())

    def _cancel_exec(self, exec_id: str) -> None:
        try:
            self._request("POST", f"/v1/sandboxes/{self._sandbox_id}/execs/{exec_id}/cancel",
                          timeout=(self._CONNECT_TIMEOUT_SECONDS, self._CANCEL_READ_TIMEOUT_SECONDS))
        except Exception as exc:
            logger.warning("Managed Modal exec cancel failed: %s", exc)

    def cleanup(self):
        if not getattr(self, "_sandbox_id", None):
            return
        try:
            self._request("POST", f"/v1/sandboxes/{self._sandbox_id}/terminate",
                          json={"snapshotBeforeTerminate": self._persistent}, timeout=60)
        except Exception as exc:
            logger.warning("Managed Modal cleanup failed: %s", exc)
        finally:
            self._sandbox_id = None

    def _create_sandbox(self) -> str:
        kw = self._sandbox_kwargs
        cpu = _coerce_number(kw.get("cpu"), 1)
        memory = _coerce_number(kw.get("memoryMiB", kw.get("memory")), 5120)
        disk = _coerce_number(kw.get("ephemeral_disk", kw.get("diskMiB")), None)
        create_payload = {
            "image": self._image, "cwd": self.cwd, "cpu": cpu, "memoryMiB": memory, "timeoutMs": 3_600_000,
            "idleTimeoutMs": max(300_000, int(self.timeout * 1000)),
            "persistentFilesystem": self._persistent, "logicalKey": self._task_id,
        }
        if disk is not None:
            create_payload["diskMiB"] = disk
        response = self._request("POST", "/v1/sandboxes", json=create_payload, timeout=60,
                                 extra_headers={"x-idempotency-key": self._create_idempotency_key})
        if response.status_code >= 400:
            raise RuntimeError(self._format_error("Managed Modal create failed", response))
        sandbox_id = response.json().get("id")
        if not isinstance(sandbox_id, str) or not sandbox_id:
            raise RuntimeError("Managed Modal create did not return a sandbox id")
        return sandbox_id

    def _request(self, method: str, path: str, *, json: dict[str, Any] | None = None, timeout: int = 30,
                 extra_headers: dict[str, str] | None = None) -> requests.Response:
        headers = {"Authorization": f"Bearer {self._nous_user_token}", "Content-Type": "application/json",
                   **(extra_headers or {})}
        return requests.request(method, f"{self._gateway_origin}{path}", headers=headers, json=json, timeout=timeout)

    @staticmethod
    def _format_error(prefix: str, response: requests.Response) -> str:
        try:
            payload = response.json()
            if isinstance(payload, dict):
                message = payload.get("error") or payload.get("message") or payload.get("code")
                if isinstance(message, str) and message:
                    return f"{prefix}: {message}"
                return f"{prefix}: {json.dumps(payload, ensure_ascii=False)}"
        except Exception:
            pass
        text = response.text.strip()
        return f"{prefix}: {text}" if text else f"{prefix}: HTTP {response.status_code}"
