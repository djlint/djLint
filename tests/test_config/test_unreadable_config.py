"""Test configuration files and values djLint cannot read.

uv run pytest tests/test_config/test_unreadable_config.py
"""

from __future__ import annotations

import re
from typing import TYPE_CHECKING

import pytest
from click import BadParameter, UsageError

from djlint._cli import main as djlint  # noqa: PLC2701
from djlint.settings import Config, find_project_root

if TYPE_CHECKING:
    from pathlib import Path

    from click.testing import CliRunner


@pytest.mark.parametrize(
    ("name", "content", "message"),
    [
        pytest.param(
            "pyproject.toml",
            "[tool.djlint\n",
            "Could not read pyproject.toml: Expected ']' at the end of a table declaration",
            id="pyproject.toml",
        ),
        pytest.param(
            "djlint.toml",
            "indent =\n",
            "Could not read djlint.toml: Invalid value",
            id="djlint.toml",
        ),
        pytest.param(
            ".djlint.toml",
            "indent =\n",
            "Could not read .djlint.toml: Invalid value",
            id=".djlint.toml",
        ),
        pytest.param(
            ".djlintrc",
            "{indent: 2}",
            "Could not read .djlintrc: Expecting property name enclosed in double quotes",
            id=".djlintrc",
        ),
        pytest.param(
            ".djlintrc",
            "[1]",
            "Could not read .djlintrc: its djLint settings are not a table",
            id=".djlintrc holding no object",
        ),
        pytest.param(
            "pyproject.toml",
            "[tool]\ndjlint = 1\n",
            "Could not read pyproject.toml: its djLint settings are not a table",
            id="pyproject.toml holding no table",
        ),
        pytest.param(
            "pyproject.toml",
            "[tool]\ndjlint = false\n",
            "Could not read pyproject.toml: its djLint settings are not a table",
            id="pyproject.toml holding false",
        ),
    ],
)
def test_a_broken_project_file_is_a_usage_error(
    tmp_path: Path, name: str, content: str, message: str
) -> None:
    """Running on with the defaults would check against rules nobody chose."""
    (tmp_path / name).write_text(content, encoding="utf-8")

    with pytest.raises(UsageError, match=re.escape(message)):
        Config(str(tmp_path))


def test_a_broken_named_configuration_is_a_usage_error(tmp_path: Path) -> None:
    configuration = tmp_path / "settings.toml"
    configuration.write_text("indent =\n", encoding="utf-8")

    with pytest.raises(UsageError, match=re.escape(f"Could not read {configuration}: Invalid")):
        Config(str(tmp_path), configuration=configuration)


@pytest.mark.parametrize(
    ("content", "reason"),
    [
        pytest.param("- rule: [\n", "while parsing", id="invalid YAML"),
        pytest.param("false\n", "it does not hold a list of rules", id="a scalar"),
        pytest.param("- broken\n", "rule 1 must hold a rule mapping", id="scalar entry"),
        pytest.param("- name: T001\n", "rule 1 must hold a rule mapping", id="missing rule"),
        pytest.param("- rule: null\n", "rule 1 must hold a rule mapping", id="null rule"),
        pytest.param(
            "- rule: {}\n- rule: []\n",
            "rule 2 must hold a rule mapping",
            id="non-mapping rule after a valid entry",
        ),
    ],
)
def test_a_broken_rules_file_is_a_usage_error(tmp_path: Path, content: str, reason: str) -> None:
    rules = tmp_path / ".djlint_rules.yaml"
    rules.write_text(content, encoding="utf-8")

    with pytest.raises(UsageError, match=re.escape(f"Could not read {rules}: {reason}")) as error:
        Config(str(tmp_path))
    assert "\n" not in error.value.message


def test_a_broken_rules_file_fails_the_run(runner: CliRunner, tmp_path: Path) -> None:
    rules = tmp_path / ".djlint_rules.yaml"
    rules.write_text("- rule: null\n", encoding="utf-8")
    (tmp_path / "a.html").write_text("<div></div>\n", encoding="utf-8")

    result = runner.invoke(djlint, (str(tmp_path), "--lint", "--warn"))

    assert result.exit_code == 2
    assert f"Error: Could not read {rules}: rule 1 must hold a rule mapping" in result.stderr
    assert "Traceback" not in result.output


@pytest.mark.parametrize(
    ("settings", "reason"),
    [
        pytest.param("patterns: ['(']", "pattern '(': missing )", id="invalid regex"),
        pytest.param("patterns: [a], flags: re.A|re.L", "pattern 'a': ", id="flags that conflict"),
        pytest.param("patterns: [a], flags: re.I | re.Q", "unknown flag 're.Q'", id="unknown flag"),
        pytest.param("patterns: [a], flags: [re.I]", "its flags are not a string", id="flag list"),
        pytest.param("patterns: null", "its patterns are not a list", id="empty patterns"),
        pytest.param("patterns: <br>", "its patterns are not a list", id="patterns without a list"),
        pytest.param(
            "patterns: [style: x]",
            "its patterns are not a list",
            id="unquoted pattern with a colon",
        ),
        pytest.param("python_module: null", "its python_module is not", id="empty python_module"),
        pytest.param("patterns: [a], exclude: null", "its exclude is not", id="empty exclude"),
        pytest.param("patterns: [a], message: [x]", "its message is not", id="message list"),
    ],
)
def test_a_rule_that_cannot_run_is_a_usage_error(
    tmp_path: Path, settings: str, reason: str
) -> None:
    message = "" if "message" in settings else "message: x, "
    (tmp_path / ".djlint_rules.yaml").write_text(
        f"- rule: {{name: C001, {message}{settings}}}\n", encoding="utf-8"
    )

    with pytest.raises(UsageError, match=re.escape(f"Invalid rule C001: {reason}")):
        Config(str(tmp_path))
    # It stops nothing while it is off.
    Config(str(tmp_path), ignore="C001")


def test_a_rule_name_that_is_no_string_is_a_usage_error(tmp_path: Path) -> None:
    (tmp_path / ".djlint_rules.yaml").write_text(
        "- rule: {name: 5, message: x, patterns: [a]}\n", encoding="utf-8"
    )

    with pytest.raises(UsageError, match="Invalid rule 5: its name is not a string"):
        Config(str(tmp_path))


def test_a_python_module_rule_holds_what_its_module_reads(tmp_path: Path) -> None:
    (tmp_path / ".djlint_rules.yaml").write_text(
        "- rule: {name: C001, message: [x], python_module: m, flags: any}\n"
        "- rule: {name: C002, message: x, python_module: m, patterns: text}\n",
        encoding="utf-8",
    )

    codes = {x["rule"]["name"] for x in Config(str(tmp_path)).linter_rules}
    assert {"C001", "C002"} <= codes


def test_a_skipped_python_module_rule_is_not_checked(tmp_path: Path) -> None:
    (tmp_path / ".djlint_rules.yaml").write_text(
        "- rule: {name: 5, message: x, python_module: m, exclude: null}\n", encoding="utf-8"
    )

    assert Config(str(tmp_path), python_rules=False).skipped_rules == ("5",)


def test_an_empty_rules_file_holds_no_rules(tmp_path: Path) -> None:
    (tmp_path / "with").mkdir()
    (tmp_path / "with" / ".djlint_rules.yaml").write_text("", encoding="utf-8")
    (tmp_path / "with" / ".git").mkdir()
    (tmp_path / "without").mkdir()
    (tmp_path / "without" / ".git").mkdir()

    assert (
        Config(str(tmp_path / "with")).linter_rules
        == Config(str(tmp_path / "without")).linter_rules
    )


def test_a_broken_config_fails_the_run(runner: CliRunner, tmp_path: Path) -> None:
    """Exit 2, as for a bad command line, whatever --warn says."""
    (tmp_path / "djlint.toml").write_text("indent =\n", encoding="utf-8")
    (tmp_path / "a.html").write_text("<div></div>\n", encoding="utf-8")

    result = runner.invoke(djlint, (str(tmp_path), "--lint", "--warn"))

    assert result.exit_code == 2
    assert "Error: Could not read djlint.toml: Invalid value" in result.stderr
    assert "Traceback" not in result.output


@pytest.mark.parametrize(
    ("name", "content"),
    [
        pytest.param(
            "pyproject.toml", '[tool.djlint]\nmax_line_length = "wide"\n', id="pyproject.toml"
        ),
        pytest.param("djlint.toml", 'max_line_length = "wide"\n', id="djlint.toml"),
        pytest.param(".djlint.toml", 'max_line_length = "wide"\n', id=".djlint.toml"),
        pytest.param(".djlintrc", '{"max_line_length": "wide"}', id=".djlintrc"),
    ],
)
def test_a_setting_that_is_no_number_is_a_usage_error(
    tmp_path: Path, name: str, content: str
) -> None:
    (tmp_path / name).write_text(content, encoding="utf-8")

    with pytest.raises(UsageError, match=re.escape(f"Invalid {name} max_line_length value wide")):
        Config(str(tmp_path))


@pytest.mark.parametrize("prefer_configuration", [False, True])
def test_a_setting_that_is_no_number_names_the_file_it_came_from(
    tmp_path: Path, *, prefer_configuration: bool
) -> None:
    (tmp_path / "djlint.toml").write_text('indent = "wide"\n', encoding="utf-8")
    configuration = tmp_path / "settings.toml"
    configuration.write_text('indent = "deep"\n', encoding="utf-8")
    expected = (
        f"Invalid {configuration} indent value deep"
        if prefer_configuration
        else "Invalid djlint.toml indent value wide"
    )

    with pytest.raises(UsageError, match=re.escape(expected)):
        Config(
            str(tmp_path), configuration=configuration, prefer_configuration=prefer_configuration
        )


def test_a_quote_style_from_a_file_is_checked(tmp_path: Path) -> None:
    (tmp_path / "djlint.toml").write_text('quote_style = "backtick"\n', encoding="utf-8")

    with pytest.raises(BadParameter, match=r"Invalid quote style 'backtick'\. Choose from"):
        Config(str(tmp_path))


def test_a_form_method_case_from_a_file_is_checked(tmp_path: Path) -> None:
    (tmp_path / "djlint.toml").write_text('form_method_case = "title"\n', encoding="utf-8")

    with pytest.raises(BadParameter, match=r"Invalid form method case 'title'\. Choose from"):
        Config(str(tmp_path))


def test_a_mercurial_checkout_is_a_project_root(tmp_path: Path) -> None:
    (tmp_path / ".hg").mkdir()
    templates = tmp_path / "templates"
    templates.mkdir()

    assert find_project_root(templates) == tmp_path
