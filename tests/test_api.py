"""Test the Python API.

uv run pytest tests/test_api.py
"""

from __future__ import annotations

import subprocess
import sys
from typing import TYPE_CHECKING

import pytest

from djlint.api import Finding, format_text, is_excluded, lint_text, load_config

if TYPE_CHECKING:
    from pathlib import Path

_RULE = """\
- rule:
    name: T9001
    message: From a module
    flags: re.I
    python_module: project_rule
"""
_MODULE = """\
def run(rule, config, html, filepath, line_ends, *args, **kwargs):
    return [{{
        "code": rule["name"],
        "line": {line!r},
        "match": "div",
        "message": rule["message"],
    }}]
"""


def _project(tmp_path: Path, line: object = "1:1") -> Path:
    (tmp_path / "djlint.toml").write_text("", encoding="utf-8")
    (tmp_path / ".djlint_rules.yaml").write_text(_RULE, encoding="utf-8")
    (tmp_path / "project_rule.py").write_text(_MODULE.format(line=line), encoding="utf-8")
    return tmp_path


@pytest.fixture(autouse=True)
def _forget_rule_module(monkeypatch: pytest.MonkeyPatch) -> None:
    sys.modules.pop("project_rule", None)
    monkeypatch.setattr(sys, "path", list(sys.path))


@pytest.mark.skipif(sys.platform == "win32", reason="needs symlinks")  # pragma: win32 no cover
def test_is_excluded_by_the_path_of_a_symlink(tmp_path: Path) -> None:
    (tmp_path / ".djlintrc").write_text('{"exclude": "vendor"}', encoding="utf-8")
    (tmp_path / "vendor").mkdir()
    (tmp_path / "templates").mkdir()
    (tmp_path / "templates" / "a.html").touch()
    link = tmp_path / "vendor" / "a.html"
    link.symlink_to(tmp_path / "templates" / "a.html")
    assert is_excluded(load_config(tmp_path), link)


def test_is_excluded(tmp_path: Path) -> None:
    (tmp_path / ".djlintrc").write_text('{"exclude": "vendor"}', encoding="utf-8")
    config = load_config(tmp_path)
    assert is_excluded(config, tmp_path / "vendor" / "a.html")
    assert not is_excluded(config, tmp_path / "templates" / "a.html")


def test_format_text_reads_the_configuration_of_the_folder(tmp_path: Path) -> None:
    sub = tmp_path / "templates"
    sub.mkdir()
    (tmp_path / "pyproject.toml").write_text("[tool.djlint]\nindent = 7\n", encoding="utf-8")
    config = load_config(sub)
    assert format_text(config, "<div><p>hi</p></div>") == ("<div>\n       <p>hi</p>\n</div>\n")


def test_options_win_over_the_configuration(tmp_path: Path) -> None:
    (tmp_path / "djlint.toml").write_text("indent = 7\n", encoding="utf-8")
    config = load_config(tmp_path, indent=2)
    assert format_text(config, "<div><p>hi</p></div>") == ("<div>\n  <p>hi</p>\n</div>\n")


def test_format_text_keeps_a_string_across_lines_in_a_template_tag(tmp_path: Path) -> None:
    """The language server formats through here too."""
    config = load_config(tmp_path, profile="jinja")
    source = '<div>\n    {% trans "a\n   b" %}\n</div>\n'
    assert format_text(config, source) == source


def test_lint_text_gives_positions_as_numbers_in_document_order(tmp_path: Path) -> None:
    config = load_config(tmp_path, profile="django")
    source = '<p>text</p>\n<img src="x">\n<img src="y">'
    findings = [x for x in lint_text(config, source) if x.code == "H013"]
    assert findings == [
        Finding("H013", "Img tag should have an alt attribute.", '<img src="x">', 2, 0, 2, 13),
        Finding("H013", "Img tag should have an alt attribute.", '<img src="y">', 3, 0, 3, 13),
    ]


def test_lint_text_reads_carriage_returns_as_line_endings(tmp_path: Path) -> None:
    config = load_config(tmp_path)
    for ending in ("\r", "\r\n", "\n"):
        source = f'<p>text</p>{ending}<img src="x">{ending}'
        findings = [x for x in lint_text(config, source) if x.code == "H013"]
        assert [(x.line, x.column) for x in findings] == [(2, 0)]


def test_lint_text_matches_per_file_ignores_against_the_filename(tmp_path: Path) -> None:
    (tmp_path / "djlint.toml").write_text(
        '[per-file-ignores]\n"emails/.*" = "H013"\n', encoding="utf-8"
    )
    config = load_config(tmp_path)
    source = '<img src="x">'
    assert "H013" in {x.code for x in lint_text(config, source, "a.html")}
    assert "H013" not in {x.code for x in lint_text(config, source, "emails/a.html")}


@pytest.mark.parametrize("pragma", ["{# djlint:on #}", "<!-- djlint:on -->"])
def test_require_pragma(tmp_path: Path, pragma: str) -> None:
    config = load_config(tmp_path, profile="django", require_pragma=True)
    off = '<div><img src="x"></div>'
    on = f"{pragma}\n{off}"
    assert format_text(config, off) == off
    assert not lint_text(config, off)
    assert format_text(config, on) != on
    assert lint_text(config, on)


def test_require_pragma_behind_a_byte_order_mark(tmp_path: Path) -> None:
    config = load_config(tmp_path, profile="django", require_pragma=True)
    source = '\ufeff{# djlint:on #}\n<div><img src="x"></div>'
    assert format_text(config, source) != source
    assert lint_text(config, source)


@pytest.mark.parametrize(
    "source",
    [
        pytest.param('<html lang="en"></html>', id="H007"),
        pytest.param("\n\n\n<p>text</p>", id="H014"),
        pytest.param("{# one #}\n{# two #}\n{# three #}\n<p>text</p>", id="D059"),
    ],
)
def test_a_byte_order_mark_hides_no_finding(tmp_path: Path, source: str) -> None:
    config = load_config(tmp_path, profile="django", include="D059")
    codes = [x.code for x in lint_text(config, source)]
    assert codes
    assert [x.code for x in lint_text(config, f"\ufeff{source}")] == codes


def test_lint_text_counts_a_byte_order_mark_in_positions(tmp_path: Path) -> None:
    config = load_config(tmp_path, profile="django")
    source = '\ufeff<img src="x">\n<img src="y">'
    findings = [x for x in lint_text(config, source) if x.code == "H013"]
    assert [(x.line, x.column, x.end_line, x.end_column) for x in findings] == [
        (1, 1, 1, 14),
        (2, 0, 2, 13),
    ]


def test_a_rule_module_is_found_from_the_project_root(tmp_path: Path) -> None:
    config = load_config(_project(tmp_path), profile="django")
    codes = {x.code for x in lint_text(config, "<div>text</div>")}
    assert "T9001" in codes
    assert sys.path[-1] == str(config.project_root)


def test_the_project_stays_off_the_path_without_a_custom_rule(tmp_path: Path) -> None:
    config = load_config(_project(tmp_path), python_rules=False)
    lint_text(config, "<div>")
    assert str(config.project_root) not in sys.path


def test_python_rules_can_be_left_out(tmp_path: Path) -> None:
    config = load_config(_project(tmp_path), profile="django", python_rules=False)
    assert config.skipped_rules == ("T9001",)
    assert "project_rule" not in sys.modules
    findings = lint_text(config, "<div>")
    assert "project_rule" not in sys.modules
    assert {x.code for x in findings} == {"H025"}


def test_importing_the_api_leaves_the_command_line_out() -> None:
    """Runs in a process of its own, as the tests import the command line."""
    code = (
        "import sys, djlint.api\n"
        "loaded = sorted({'djlint._cli', 'djlint.server'} & sys.modules.keys())\n"
        "print(*loaded)\n"
    )
    done = subprocess.run(  # noqa: S603
        (sys.executable, "-c", code), capture_output=True, check=True, encoding="utf-8"
    )
    assert not done.stdout.strip()


def test_a_module_of_a_project_does_not_replace_the_standard_library(tmp_path: Path) -> None:
    """Runs in a process of its own, for what djLint first imports late."""
    (tmp_path / "pyproject.toml").write_text("[tool.djlint]\n", encoding="utf-8")
    (tmp_path / "html.py").write_text(
        'def unescape(text):\n    return "replaced"\n', encoding="utf-8"
    )
    code = (
        "from djlint.api import format_text, load_config\n"
        f"config = load_config({str(tmp_path)!r})\n"
        "print(format_text(config, '<div>&copy;</div>'))\n"
    )
    done = subprocess.run(  # noqa: S603
        (sys.executable, "-c", code),
        capture_output=True,
        check=True,
        encoding="utf-8",
        env={"PYTHONIOENCODING": "utf-8", "PATH": ""},
    )
    assert done.stdout.strip() == "<div>©</div>"


def test_a_rule_that_counts_lines_from_zero_still_reports(tmp_path: Path) -> None:
    config = load_config(_project(tmp_path, "0:0"), profile="django")
    (finding,) = [x for x in lint_text(config, "<div>text</div>") if x.code == "T9001"]
    assert (finding.line, finding.end_line) == (0, 0)


def test_a_rule_can_import_a_sibling_while_it_runs(tmp_path: Path) -> None:
    project = _project(tmp_path)
    (project / "project_sibling.py").write_text("LINE = '1:2'\n", encoding="utf-8")
    (project / "project_rule.py").write_text(
        """\
def run(rule, config, html, filepath, line_ends, *args, **kwargs):
    from project_sibling import LINE

    return [{
        "code": rule["name"],
        "line": LINE,
        "match": "",
        "message": rule["message"],
    }]
""",
        encoding="utf-8",
    )
    config = load_config(project, profile="django")
    sys.modules.pop("project_sibling", None)
    (finding,) = [x for x in lint_text(config, "<div>text</div>") if x.code == "T9001"]
    assert finding.column == 2


def test_an_installed_rule_keeps_the_standard_library(tmp_path: Path) -> None:
    """A project's calendar.py doesn't reach an installed rule's import."""
    project = _project(tmp_path)
    (project / "calendar.py").write_text("raise RuntimeError\n", encoding="utf-8")
    (project / "project_rule.py").write_text(
        "import calendar\n\n" + _MODULE.format(line="1:1"), encoding="utf-8"
    )
    sys.modules.pop("calendar", None)
    config = load_config(project, profile="django")
    assert "T9001" in {x.code for x in lint_text(config, "<div>text</div>")}


@pytest.mark.parametrize("key", ["code", "match", "message"])
def test_a_finding_that_is_no_text_names_the_rule(tmp_path: Path, key: str) -> None:
    project = _project(tmp_path)
    module = project / "project_rule.py"
    module.write_text(
        module.read_text("utf-8").replace("    }]", f'    "{key}": 1\n    }}]'), encoding="utf-8"
    )
    config = load_config(project, profile="django")
    with pytest.raises(AssertionError, match="T9001"):
        lint_text(config, "<div>text</div>")


@pytest.mark.parametrize(
    "line", ["-1:0", "1", "x", "1:x", ":1", "", pytest.param(1, id="1 as a number"), None]
)
def test_a_made_up_position_names_the_rule(tmp_path: Path, line: object) -> None:
    config = load_config(_project(tmp_path, line), profile="django")
    with pytest.raises(AssertionError, match="T9001"):
        lint_text(config, "<div>text</div>")


def test_custom_rules_load_with_a_tab_in_a_block_scalar(tmp_path: Path) -> None:
    """libyaml refuses such a file, which the Python loader reads."""
    (tmp_path / "djlint.toml").write_text("", encoding="utf-8")
    (tmp_path / ".djlint_rules.yaml").write_text(
        "- rule:\n"
        "    name: X901\n"
        "    message: Tab first\n"
        "    flags: re.X\n"
        "    patterns:\n"
        "      - |\n"
        "        \t<foo\\s+bar\n",
        encoding="utf-8",
    )
    config = load_config(tmp_path)

    assert [x.code for x in lint_text(config, "<foo  bar>")] == ["H025", "X901"]


def test_a_file_outside_the_project_is_not_excluded(tmp_path: Path) -> None:
    project = tmp_path / "project"
    project.mkdir()
    (project / ".git").mkdir()
    (project / ".gitignore").write_text("build\n", encoding="utf-8")
    (project / ".djlintrc").write_text(
        '{"exclude": "vendor", "use_gitignore": true}', encoding="utf-8"
    )
    config = load_config(project)
    assert is_excluded(config, project / "vendor" / "a.html")
    assert is_excluded(config, project / "build" / "a.html")
    assert not is_excluded(config, tmp_path / "vendor" / "a.html")
    assert not is_excluded(config, tmp_path / "build" / "a.html")


def test_a_rule_ending_before_its_start_names_the_rule(tmp_path: Path) -> None:
    project = _project(tmp_path, "1:3")
    module = project / "project_rule.py"
    module.write_text(
        module.read_text("utf-8").replace("    }]", '    "end": "1:1",\n    }]'), encoding="utf-8"
    )
    config = load_config(project, profile="django")
    with pytest.raises(AssertionError, match=r"T9001 .* returned end '1:1', which is before line"):
        lint_text(config, "<div>text</div>")


def test_a_rule_returning_no_sequence_names_the_rule(tmp_path: Path) -> None:
    project = _project(tmp_path)
    (project / "project_rule.py").write_text(
        "def run(rule, config, html, filepath, line_ends, *args, **kwargs):\n    return None\n",
        encoding="utf-8",
    )
    config = load_config(project, profile="django")
    with pytest.raises(
        AssertionError, match=r"T9001 python_module run\(\) should return a sequence"
    ):
        lint_text(config, "<div>text</div>")


def test_a_custom_rule_can_report_an_empty_file(tmp_path: Path) -> None:
    (tmp_path / "djlint.toml").write_text("", encoding="utf-8")
    (tmp_path / ".djlint_rules.yaml").write_text(
        "- rule:\n    name: X902\n    message: Empty file\n    patterns:\n      - ^$\n",
        encoding="utf-8",
    )
    config = load_config(tmp_path)

    assert lint_text(config, "") == [Finding("X902", "Empty file", "", 1, 0, 1, 0)]


def test_custom_rule_flags_can_be_a_number(tmp_path: Path) -> None:
    (tmp_path / "djlint.toml").write_text("", encoding="utf-8")
    (tmp_path / ".djlint_rules.yaml").write_text(
        "- rule:\n    name: X903\n    message: No hello\n    flags: 2\n    patterns:\n      - hello\n",
        encoding="utf-8",
    )
    config = load_config(tmp_path)

    assert [x.code for x in lint_text(config, "HELLO")] == ["X903"]


def test_on_warning_gets_every_warning_instead_of_stderr(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (tmp_path / ".djlintrc").write_text('{"max_line_lenght": 100}', encoding="utf-8")
    warnings: list[str] = []

    for _ in range(2):
        load_config(tmp_path, ignore="H999", on_warning=warnings.append)

    assert (
        warnings
        == [
            (
                ".djlintrc sets max_line_lenght, which is not a djLint setting."
                " Did you mean max_line_length?"
            ),
            "ignore names H999, which is not a linter rule.",
        ]
        * 2
    )
    assert not capsys.readouterr().err
