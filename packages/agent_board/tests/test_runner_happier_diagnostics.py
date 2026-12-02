import logging
import subprocess
from typing import Any

import pytest
from agent_board.runner import happier
from agent_board.runner.happier import Happier, HappierError, _diagnostic

DEP0169 = "(node:4242) [DEP0169] DeprecationWarning: `url.parse()` behavior is not standardized"
HINT = "(Use `node --trace-deprecation ...` to show where the warning was created)"


def _fail_with(monkeypatch: pytest.MonkeyPatch, stderr: str) -> None:
    def run(argv: list[str], **_: Any) -> subprocess.CompletedProcess[str]:
        return subprocess.CompletedProcess(argv, 1, stdout="", stderr=stderr)

    monkeypatch.setattr(happier.subprocess, "run", run)


def test_the_dep0169_pair_is_dropped_and_the_real_error_is_logged(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    _fail_with(monkeypatch, f"{DEP0169}\n{HINT}\nerror: session cmx1 not found\n")
    caplog.set_level(logging.WARNING, logger="agent_board")

    Happier()._run("session", "wait", "cmx1")

    assert len(caplog.records) == 1
    assert caplog.records[0].getMessage().endswith("exited 1: error: session cmx1 not found")


def test_the_exit_code_still_comes_back_to_the_caller(monkeypatch: pytest.MonkeyPatch) -> None:
    _fail_with(monkeypatch, f"{DEP0169}\n{HINT}\n")

    assert Happier()._run("daemon", "list").returncode == 1


def test_a_timeout_is_still_a_happier_error(monkeypatch: pytest.MonkeyPatch) -> None:
    def run(argv: list[str], **_: Any) -> None:
        raise subprocess.TimeoutExpired(argv, 60)

    monkeypatch.setattr(happier.subprocess, "run", run)

    with pytest.raises(HappierError, match="timeout"):
        Happier()._run("session", "wait")


def test_only_the_dep0169_warning_and_its_exact_hint_are_removed() -> None:
    assert _diagnostic(f"{DEP0169}\n{HINT}") == ""
    assert _diagnostic(f"{DEP0169}\n{HINT}\nerror: boom") == "error: boom"


def test_a_node_error_line_is_kept() -> None:
    stderr = "(node:4242) Error: backend connection failed"

    assert _diagnostic(stderr) == stderr


def test_an_unrelated_node_deprecation_is_kept() -> None:
    stderr = "(node:4242) [DEP0005] DeprecationWarning: Buffer() is deprecated\n" + HINT

    assert _diagnostic(stderr) == stderr


def test_a_lookalike_hint_without_the_dep0169_warning_is_kept() -> None:
    assert _diagnostic(f"error: x\n{HINT}") == f"error: x\n{HINT}"


def test_a_hint_that_does_not_follow_the_warning_is_kept() -> None:
    stderr = f"{DEP0169}\nerror: y\n{HINT}"

    assert _diagnostic(stderr) == f"error: y\n{HINT}"


def test_a_non_zero_exit_with_only_dep0169_logs_an_empty_diagnostic(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    _fail_with(monkeypatch, f"{DEP0169}\n{HINT}\n")
    caplog.set_level(logging.WARNING, logger="agent_board")

    Happier()._run("daemon", "list")

    assert caplog.records[0].getMessage().endswith("exited 1: ")
