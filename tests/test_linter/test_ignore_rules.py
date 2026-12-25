"""Test linter code H005.

uv run pytest tests/test_linter/test_ignore_rules.py
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.conftest import config_builder, lint_printer, linter

if TYPE_CHECKING:
    from djlint.types import LintError

test_data = [
    pytest.param(
        ("<img>{# djlint:off H004,H006,H013 #}\n<img>\n"),
        ([
            {
                "code": "H013",
                "line": "1:0",
                "match": "<img>",
                "message": "Img tag should have an alt attribute.",
            }
        ]),
        id="one",
    ),
    pytest.param(
        (
            '<div class="show-timeout"\n'
            "     {# djlint:off H021 #}\n"
            '     style="display:none"\n'
            "     {# djlint:on #}>x</div>\n"
        ),
        ([]),
        id="issue_2245_match_starting_before_pragma",
    ),
    pytest.param(
        ("<img>{# djlint:off #}\n<img>\n"),
        ([
            {
                "code": "H013",
                "line": "1:0",
                "match": "<img>",
                "message": "Img tag should have an alt attribute.",
            }
        ]),
        id="a bare `djlint:off` ignores every rule, but it still starts where it is written - the `<img>` before it is not covered by it",
    ),
    pytest.param(
        (
            '<div class="show-timeout"\n'
            "     {# djlint:off #}\n"
            '     style="display:none"\n'
            "     {# djlint:on #}>x</div>\n"
        ),
        ([]),
        id="bare_pragma_covers_match_starting_before_it",
    ),
]


@pytest.mark.parametrize(("source", "expected"), test_data)
def test_base(source: str, expected: list[LintError]) -> None:
    config = config_builder({})
    filename = "test.html"
    output = linter(config, source, filename, filename)

    lint_printer(source, expected, output[filename])

    mismatch = (
        *(x for x in output[filename] if x not in expected),
        *(x for x in expected if x not in output[filename]),
    )
    assert not mismatch


@pytest.mark.parametrize(
    ("source", "profile"),
    [
        pytest.param("{%- comment -%}\n<img>\n{%- endcomment -%}\n", "liquid", id="trimming tags"),
        pytest.param("{{!-- a }}\n<img>\n--}}\n", "handlebars", id="handlebars"),
        pytest.param("{{! a\n<img> }}\n", "handlebars", id="short handlebars"),
        pytest.param("{{/* a\n<img> */}}\n", "golang", id="go"),
    ],
)
def test_a_comment_is_not_linted(source: str, profile: str) -> None:
    filename = "test.html"
    config = config_builder({"profile": profile})

    assert linter(config, source, filename, filename)[filename] == []
