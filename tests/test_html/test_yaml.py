"""Test yaml front matter.

uv run pytest tests/test_html/test_yaml.py
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from djlint.reformat import formatter
from tests.conftest import config_builder, printer

if TYPE_CHECKING:
    from typing import Any

test_data = [
    pytest.param(
        ("---\n    invalid:\ninvalid:\n---\n\n\n\n<html><head></head><body></body></html>\n"),
        (
            "---\n"
            "    invalid:\n"
            "invalid:\n"
            "---\n"
            "\n"
            "<html>\n"
            "    <head></head>\n"
            "    <body></body>\n"
            "</html>\n"
        ),
        ({}),
        id="invalid",
    ),
    pytest.param(
        ("---\nhello:     world\n---\n<html><head></head><body></body></html>\n"),
        ("---\nhello:     world\n---\n\n<html>\n    <head></head>\n    <body></body>\n</html>\n"),
        ({}),
        id="valid",
    ),
    pytest.param(
        ("---\nlayout: <div><div></div></div>\n---\n<div></div>\n"),
        ("---\nlayout: <div><div></div></div>\n---\n\n<div></div>\n"),
        ({}),
        id="more",
    ),
    pytest.param(
        ("---mycustomparser\ntitle: Hello\nslug: home\n---\n<h1>\n  Hello world!</h1>\n"),
        ("---mycustomparser\ntitle: Hello\nslug: home\n---\n\n<h1>Hello world!</h1>\n"),
        ({}),
        id="custom_parser",
    ),
    pytest.param(
        ("---\n---\n<h1>\n  Hello world!</h1>\n"),
        ("---\n---\n\n<h1>Hello world!</h1>\n"),
        ({}),
        id="empty",
    ),
    pytest.param(
        ("---\n---\n<div>\n---\n</div>\n"), ("---\n---\n\n<div>---</div>\n"), ({}), id="empty_2"
    ),
    pytest.param(
        ("---\n---\n\n\n<div>\n---\n</div>\n"),
        ("---\n---\n\n<div>---</div>\n"),
        ({}),
        id="blank_lines",
    ),
    pytest.param(
        ("---\n---\n\n\n\n{{ this }}\n"), ("---\n---\n\n{{ this }}\n"), ({}), id="blank_lines_2"
    ),
    pytest.param(
        ('---\nlayout: foo\n---\nTest <a\nhref="https://djlint.com">abc</a>.\n'),
        ('---\nlayout: foo\n---\n\nTest <a href="https://djlint.com">abc</a>.\n'),
        ({}),
        id="issue_9042_no_empty_line",
    ),
    pytest.param(
        ("---\n---\n\n\n\n{{ this }}\n"),
        ("---\n---\n{{ this }}\n"),
        ({"no_line_after_yaml": True}),
        id="blank_lines_2_no_line_after_yaml",
    ),
    pytest.param(
        ("---\nlayout: foo\n--- \n<div></div>\n"),
        ("---\nlayout: foo\n---\n\n<div></div>\n"),
        ({}),
        id="spaces_after_the_closing_delimiter",
    ),
    pytest.param(
        ("---\nlayout: foo\n---\t \n\n<div></div>\n"),
        ("---\nlayout: foo\n---\n\n<div></div>\n"),
        ({}),
        id="spaces_after_the_closing_delimiter_before_a_blank_line",
    ),
    pytest.param(
        ("---\nlayout: foo\n---\t\n<div></div>\n"),
        ("---\nlayout: foo\n---\n<div></div>\n"),
        ({"no_line_after_yaml": True}),
        id="a_tab_after_the_closing_delimiter_no_line_after_yaml",
    ),
    pytest.param(
        ("---\nlayout: foo\n--- \t \n\n\n<div></div>\n"),
        ("---\nlayout: foo\n---\n\n\n<div></div>\n"),
        ({"preserve_blank_lines": True}),
        id="spaces_after_the_closing_delimiter_preserve_blank_lines",
    ),
    pytest.param(
        ("---\nlayout: foo  \n---\n\n<div></div>\n"),
        ("---\nlayout: foo  \n---\n\n<div></div>\n"),
        ({}),
        id="spaces_inside_stay",
    ),
    pytest.param(
        ("---\nlayout: foo\n---\u00a0\n<div></div>\n"),
        ("---\nlayout: foo\n---\u00a0\n\n<div></div>\n"),
        ({}),
        id="a_no_break_space_after_the_closing_delimiter_stays",
    ),
    pytest.param(
        ("---\nlayout: foo\n---\u00a0\n\n<div></div>\n"),
        ("---\nlayout: foo\n---\u00a0\n\n<div></div>\n"),
        ({}),
        id="a_no_break_space_after_the_closing_delimiter_before_a_blank_line",
    ),
    pytest.param(
        ("---\nlayout: foo\n---\f\n<div></div>\n"),
        ("---\nlayout: foo\n---\f\n\n<div></div>\n"),
        ({}),
        id="a_form_feed_after_the_closing_delimiter_stays",
    ),
    pytest.param(
        ("---\nlayout: foo\n---\t\u00a0\n<div></div>\n"),
        ("---\nlayout: foo\n---\t\u00a0\n\n<div></div>\n"),
        ({}),
        id="a_tab_before_a_no_break_space_after_the_closing_delimiter_stays",
    ),
    pytest.param(
        ("---\nlayout: foo\n---\u00a0 \t\n<div></div>\n"),
        ("---\nlayout: foo\n---\u00a0\n\n<div></div>\n"),
        ({}),
        id="spaces_after_a_no_break_space_after_the_closing_delimiter",
    ),
    pytest.param(
        ("\n \n---\nmenu:\n    main:  [a <br> b]\n---\n<div></div>\n"),
        ("---\nmenu:\n    main:  [a <br> b]\n---\n\n<div></div>\n"),
        ({}),
        id="after_blank_lines",
    ),
    pytest.param(
        ("\n---\nmenu:\n    main: a\n---\n\n<div></div>\n"),
        ("\n---\nmenu:\n    main: a\n---\n\n<div></div>\n"),
        ({"preserve_blank_lines": True}),
        id="after_a_blank_line_preserve_blank_lines",
    ),
    pytest.param(
        ("<div></div>\n---\nlayout: foo\n---\n"),
        ("<div></div>\n---\nlayout: foo\n---\n"),
        ({}),
        id="only_at_the_start_of_the_file",
    ),
    pytest.param(
        ("\u00a0\n---\nlayout: <b>foo</b><br>bar\n---\n"),
        ("\u00a0\n---\nlayout: <b>foo</b>\n<br>\nbar\n---\n"),
        ({}),
        id="a_no_break_space_before_it_is_content",
    ),
    pytest.param(
        ("---\nlayout: foo\n--- trailing\n<div></div>\n"),
        ("---\nlayout: foo\n--- trailing\n<div></div>\n"),
        ({}),
        id="closing_delimiter_alone_on_its_line",
    ),
]


@pytest.mark.parametrize(("source", "expected", "args"), test_data)
def test_base(source: str, expected: str, args: dict[str, Any]) -> None:
    output = formatter(config_builder(args), source)

    printer(expected, source, output)
    assert expected == output
