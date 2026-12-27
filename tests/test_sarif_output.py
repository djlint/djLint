"""Test the SARIF output.

uv run pytest tests/test_sarif_output.py
"""

from __future__ import annotations

import json
import sys
from typing import TYPE_CHECKING

import pytest

from djlint._cli import main as djlint  # noqa: PLC2701

if TYPE_CHECKING:
    from pathlib import Path
    from typing import Any

    from click.testing import CliRunner


def _document(output: str) -> dict[str, Any]:
    document: dict[str, Any] = json.loads(output)
    assert document["version"] == "2.1.0"
    assert document["$schema"].endswith("sarif-2.1.0.json")
    assert len(document["runs"]) == 1
    return document


def test_lint_finding_is_a_result(runner: CliRunner) -> None:
    result = runner.invoke(djlint, ("-", "--lint", "--sarif"), input="<div></div>")
    assert result.exit_code == 1

    run = _document(result.output)["runs"][0]
    assert run["tool"]["driver"]["name"] == "djLint"
    assert run["tool"]["driver"]["version"]

    (finding,) = [r for r in run["results"] if r["ruleId"] == "H020"]
    assert finding["level"] == "warning"
    assert finding["message"]["text"]
    location = finding["locations"][0]["physicalLocation"]
    assert location["artifactLocation"] == {"uri": "stdin"}
    assert location["region"] == {"startLine": 1, "startColumn": 1, "endLine": 1, "endColumn": 12}

    rule = run["tool"]["driver"]["rules"][finding["ruleIndex"]]
    assert rule["id"] == "H020"
    assert rule["helpUri"] == "https://djlint.com/docs/linter/#h020"


def test_artifact_uri_escapes_the_filename(runner: CliRunner, tmp_path: Path) -> None:
    (tmp_path / "pyproject.toml").write_text("[tool.djlint]\n", encoding="utf-8")
    templates = tmp_path / "templates"
    templates.mkdir()
    (templates / "100%20 #1.html").write_text('<img src="x">\n', encoding="utf-8")

    result = runner.invoke(djlint, (str(tmp_path), "--lint", "--sarif"))

    assert result.exit_code == 1
    (finding,) = _document(result.output)["runs"][0]["results"]
    location = finding["locations"][0]["physicalLocation"]
    assert location["artifactLocation"] == {"uri": "templates/100%2520%20%231.html"}


@pytest.mark.skipif(sys.platform != "win32", reason="a Windows name")  # pragma: win32 cover
def test_artifact_uri_takes_a_lone_surrogate(runner: CliRunner, tmp_path: Path) -> None:
    (tmp_path / "pyproject.toml").write_text("[tool.djlint]\n", encoding="utf-8")
    (tmp_path / "\ud800.html").write_text('<img src="x">\n', encoding="utf-8")

    result = runner.invoke(djlint, (str(tmp_path), "--lint", "--sarif"))

    assert result.exit_code == 1
    assert '"uri": "%ED%A0%80.html"' in result.output


def test_every_enabled_rule_is_listed(runner: CliRunner) -> None:
    result = runner.invoke(
        djlint, ("-", "--lint", "--sarif", "--profile", "django"), input="<p>x</p>"
    )

    run = _document(result.output)["runs"][0]
    ids = {rule["id"] for rule in run["tool"]["driver"]["rules"]}
    assert {"H005", "H020", "T001"} <= ids
    assert all(rule["shortDescription"]["text"] for rule in run["tool"]["driver"]["rules"])


def test_clean_input_has_no_results(runner: CliRunner) -> None:
    result = runner.invoke(djlint, ("-", "--lint", "--sarif"), input="<p>x</p>\n")
    assert result.exit_code == 0
    assert _document(result.output)["runs"][0]["results"] == []


def test_file_needing_formatting_is_a_result(runner: CliRunner, tmp_path: Path) -> None:
    page = tmp_path / "page.html"
    page.write_text("<div><p>x</p></div>\n", encoding="utf-8")

    result = runner.invoke(djlint, (str(tmp_path), "--check", "--sarif"))
    assert result.exit_code == 1

    run = _document(result.output)["runs"][0]
    (finding,) = run["results"]
    assert finding["ruleId"] == "formatting"
    assert finding["level"] == "error"
    uri = finding["locations"][0]["physicalLocation"]["artifactLocation"]["uri"]
    assert uri.endswith("page.html")
    assert "\\" not in uri
    assert "region" not in finding["locations"][0]["physicalLocation"]
    assert run["tool"]["driver"]["rules"][finding["ruleIndex"]]["id"] == "formatting"


def test_statistics_do_not_break_the_document(runner: CliRunner) -> None:
    result = runner.invoke(djlint, ("-", "--lint", "--sarif", "--statistics"), input="<div></div>")
    _document(result.output)


def test_document_keeps_off_stdout_while_it_carries_the_file(runner: CliRunner) -> None:
    result = runner.invoke(
        djlint, ("-", "--reformat", "--lint", "--sarif"), input="<div><p>x</p></div>"
    )
    assert result.stdout.startswith("<div>")
    _document(result.stderr)


def test_unreadable_file_is_a_failed_run(runner: CliRunner, tmp_path: Path) -> None:
    """A file that could not be read has no results, so it fails the run."""
    (tmp_path / "pyproject.toml").write_text("[tool.djlint]\n", encoding="utf-8")
    (tmp_path / "latin.html").write_bytes("<div>caf\xe9</div>\n".encode("latin-1"))
    (tmp_path / "real.html").write_text('<img src="x">\n', encoding="utf-8")

    result = runner.invoke(djlint, (str(tmp_path), "--lint", "--sarif"))

    assert result.exit_code == 2
    run = _document(result.stdout)["runs"][0]
    assert [r["ruleId"] for r in run["results"]] == ["H013"]
    (invocation,) = run["invocations"]
    assert invocation["executionSuccessful"] is False
    (notification,) = invocation["toolExecutionNotifications"]
    assert notification["level"] == "error"
    assert notification["message"]["text"].startswith("not valid UTF-8: ")
    location = notification["locations"][0]["physicalLocation"]
    assert location["artifactLocation"] == {"uri": "latin.html"}
    assert "Error: latin.html: not valid UTF-8" in result.stderr


def test_a_clean_run_succeeded(runner: CliRunner) -> None:
    result = runner.invoke(djlint, ("-", "--lint", "--sarif"), input="<p>x</p>\n")

    assert _document(result.output)["runs"][0]["invocations"] == [{"executionSuccessful": True}]
