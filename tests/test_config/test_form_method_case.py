"""Test for the case of a form's method.

--form-method-case

uv run pytest tests/test_config/test_form_method_case.py
"""

from __future__ import annotations

import pytest

from djlint.lint import linter
from djlint.reformat import formatter
from tests.conftest import config_builder, printer

_LOWERCASE_MESSAGE = "Consider using lowercase form method values."
_UPPERCASE_MESSAGE = "Consider using uppercase form method values."


@pytest.mark.parametrize(
    ("case", "source", "expected"),
    [
        pytest.param("lowercase", '<form method="POST">', '<form method="post">', id="lowercase"),
        pytest.param("uppercase", '<form method="post">', '<form method="POST">', id="uppercase"),
        pytest.param("uppercase", "<form method=Post>", '<form method="POST">', id="unquoted"),
        pytest.param(
            "uppercase",
            '<form data-method="post" method="{{ m }}">',
            '<form data-method="post" method="{{ m }}">',
            id="other values are left alone",
        ),
        pytest.param(
            "uppercase",
            '<form {% if a %}method="get"{% else %}method="post"{% endif %}>',
            '<form {% if a %}method="GET"{% else %}method="POST"{% endif %}>',
            id="a method in each branch",
        ),
        pytest.param(
            "uppercase",
            '<form @method="post" method="get">',
            '<form @method="post" method="GET">',
            id="a binding is no method",
        ),
        pytest.param(
            "uppercase", '<form method="po\u017ft">', '<form method="po\u017ft">', id="long s"
        ),
        pytest.param("preserve", '<form method="Post">', '<form method="Post">', id="preserve"),
    ],
)
def test_formatter(case: str, source: str, expected: str) -> None:
    source, expected = f"{source}\n</form>\n", f"{expected}\n</form>\n"
    config = config_builder({"form_method_case": case})
    output = formatter(config, source)

    printer(expected, source, output)
    assert expected == output
    assert not _messages(case, output)


def _messages(case: str, source: str) -> list[str]:
    config = config_builder({"form_method_case": case})
    return [
        error["message"]
        for error in linter(config, source, "a.html", "a.html")["a.html"]
        if error["code"] == "H029"
    ]


@pytest.mark.parametrize(
    ("case", "method", "expected"),
    [
        ("lowercase", "post", []),
        ("lowercase", "POST", [_LOWERCASE_MESSAGE]),
        ("lowercase", "Post", [_LOWERCASE_MESSAGE]),
        ("uppercase", "POST", []),
        ("uppercase", "post", [_UPPERCASE_MESSAGE]),
        ("uppercase", "Post", [_UPPERCASE_MESSAGE]),
        ("preserve", "post", []),
        ("preserve", "Post", []),
    ],
)
def test_linter(case: str, method: str, expected: list[str]) -> None:
    assert _messages(case, f'<form method="{method}"></form>\n') == expected
    assert _messages(case, f"<form method={method}></form>\n") == expected


def test_a_quote_open_in_a_script_hides_no_form() -> None:
    script = "<script>\n    s = '<a title=\"';\n</script>\n"
    source = f'{script}<form method="post" class="a">\n</form>\n'
    expected = f'{script}<form method="POST" class="a">\n</form>\n'
    output = formatter(config_builder({"form_method_case": "uppercase"}), source)

    printer(expected, source, output)
    assert expected == output
    assert _messages("uppercase", source) == [_UPPERCASE_MESSAGE]


def test_linter_reports_the_method_of_a_later_branch() -> None:
    source = '<form {% if a %}method="get"{% else %}method="POST"{% endif %}></form>\n'
    assert _messages("lowercase", source) == [_LOWERCASE_MESSAGE]
    assert _messages("uppercase", source) == [_UPPERCASE_MESSAGE]


@pytest.mark.parametrize(
    "source",
    [
        '<form-x method="post"></form-x>\n',
        '<form @method="post"></form>\n',
        '<form method="POST"><p method="post"></p></form>\n',
        '<form method="POST" title=\'method="post"\'></form>\n',
        "<p title=\"<form method='post'>\"></p>\n",
        '{# djlint:off H029 #}<form method="post"></form>{# djlint:on #}\n',
    ],
)
def test_linter_reports_only_what_the_formatter_fixes(source: str) -> None:
    assert not _messages("uppercase", source)
