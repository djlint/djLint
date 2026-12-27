"""Test linter code H008.

uv run pytest tests/test_linter/test_h008.py
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.conftest import lint_printer, linter

if TYPE_CHECKING:
    from djlint.settings import Config
    from djlint.types import LintError

test_data = [
    pytest.param(
        ("<div class='test'>"),
        ([
            {
                "code": "H008",
                "line": "1:0",
                "match": "<div class='test'",
                "message": "Attributes should be double quoted.",
            },
            {
                "code": "H025",
                "line": "1:0",
                "match": "<div class='test'>",
                "message": "Tag seems to be an orphan.",
            },
        ]),
        id="one",
    ),
    pytest.param(
        ("<div class='test\nclass-two'>"),
        ([
            {
                "code": "H008",
                "line": "1:0",
                "match": "<div class='test\ncla",
                "message": "Attributes should be double quoted.",
            },
            {
                "code": "H025",
                "line": "1:0",
                "match": "<div class='test\ncla",
                "message": "Tag seems to be an orphan.",
            },
        ]),
        id="line break",
    ),
    pytest.param(
        (
            '<link rel="stylesheet" href="styles.css" media="print" onload="this.media=\'all\'" media='
            "/>"
        ),
        ([
            {
                "code": "H037",
                "line": "1:41",
                "match": "media",
                "message": "Duplicate attribute found.",
            }
        ]),
        id="a slash as the whole value",
    ),
    pytest.param(
        ('<link rel="stylesheet" href="styles.css" media="print" onload="this.media=\'all\'"/>'),
        ([]),
        id="single quotes inside a double-quoted value",
    ),
    pytest.param(
        (
            '{% bootstrap_button button_type="submit" content="<i class=\'fas fa-edit\'></i> Save" %}'
        ),
        ([]),
        id="issue_2247_template_tag_string_argument",
    ),
    pytest.param(
        ("""<div style='font-family: "Fira Code", monospace'>c</div>"""),
        ([
            {
                "code": "H021",
                "line": "1:0",
                "match": "<div style=",
                "message": "Inline styles should be avoided.",
            }
        ]),
        id="the single quotes are load-bearing here",
    ),
    pytest.param(("<div data-title='x'>c</div>"), ([]), id="name_merely_ends_in_a_known_one"),
]


@pytest.mark.parametrize(("source", "expected"), test_data)
def test_base(source: str, expected: list[LintError], basic_config: Config) -> None:
    filename = "test.html"
    output = linter(basic_config, source, filename, filename)

    lint_printer(source, expected, output[filename])

    mismatch = (
        *(x for x in output[filename] if x not in expected),
        *(x for x in expected if x not in output[filename]),
    )
    assert not mismatch
