"""Test that a tag shown in a title or an attribute value opens nothing.

uv run pytest tests/test_tags_in_text.py
"""

from __future__ import annotations

import time

import pytest

from djlint.formatter.template_strings import hold_text
from djlint.lint import linter
from djlint.reformat import formatter
from tests.conftest import config_builder, lint_printer, printer

_PROFILES = ("all", "django", "handlebars", "html", "jinja")

# Formatted as it stands, with nothing to report.
kept = [
    pytest.param('<title><img src="x"></title>\n<p>a</p>\n', id="void_tag"),
    pytest.param("<title>How to use <div></title>\n<p>a</p>\n", id="opening_tag"),
    pytest.param("<title>a</div></title>\n<p>a</p>\n", id="closing_tag"),
    pytest.param("<title>a<br/>b <b CLASS=x>c</b></title>\n<p>a</p>\n", id="untidy_tags"),
    pytest.param("<title>a <!-- b</title>\n<p>a</p>\n<!-- c -->\n", id="comment"),
    pytest.param("<title>The <script> tag</title>\n<p>a</p>\n<script>b</script>\n", id="script"),
    pytest.param("<title>a <DIV> b</title>\n<p>a</p>\n", id="case"),
    pytest.param(
        "<title>{% block title %}{{ a }} <div>{% endblock %}</title>\n<p>a</p>\n", id="in_a_block"
    ),
    pytest.param('<p id="box29d8">#10712</p>\n<title>a <div></title>\n', id="a_number"),
    pytest.param(
        '<p title="The <script> tag">a</p>\n<p>b</p>\n<script>c</script>\n', id="script_in_a_value"
    ),
    pytest.param(
        "<p title='The \"<pre>\" tag'>a</p>\n<p>b</p>\n<pre>c</pre>\n", id="pre_in_single_quotes"
    ),
    pytest.param(
        '<p title="<title>">a</p>\n<p>b</p>\n<svg>\n    <title>c</title>\n</svg>\n',
        id="title_in_a_value",
    ),
]


@pytest.mark.parametrize("profile", _PROFILES)
@pytest.mark.parametrize("source", kept)
def test_kept(source: str, profile: str) -> None:
    config = config_builder({"profile": profile})
    output = formatter(config, source)

    printer(source, source, output)
    assert source == output

    findings = linter(config, source, "-", "-")["-"]
    lint_printer(source, [], findings)
    assert not findings


formatted = [
    pytest.param("<title>{{a}} <b></title>\n", "<title>{{ a }} <b></title>\n", id="template_tag"),
    pytest.param("<title>\n  a <b>\n</title>\n", "<title>a <b></title>\n", id="lines"),
    pytest.param(
        "<svg><title><p>a</p></title></svg>\n",
        "<svg>\n    <title>\n        <p>a</p>\n    </title>\n</svg>\n",
        id="svg",
    ),
    pytest.param(
        "{# <title> #}<div><p>a</p></div>\n<title>b</title>\n",
        "{# <title> #}\n<div>\n    <p>a</p>\n</div>\n<title>b</title>\n",
        id="title_in_a_comment",
    ),
    pytest.param(
        '<p title="<script>">a</p><div><p>b</p></div>\n<script>c</script>\n',
        '<p title="<script>">a</p>\n<div>\n    <p>b</p>\n</div>\n<script>c</script>\n',
        id="after_an_attribute_value",
    ),
    *(
        pytest.param(
            f"<{name}-x><div><p>a</p></div></{name}-x>\n<{name}>b</{name}>\n",
            f"<{name}-x>\n    <div>\n        <p>a</p>\n    </div>\n</{name}-x>\n<{name}>b</{name}>\n",
            id=f"{name}_custom_element",
        )
        for name in ("pre", "script", "style", "textarea", "title")
    ),
]


@pytest.mark.parametrize(("source", "expected"), formatted)
def test_formatted(source: str, expected: str) -> None:
    config = config_builder({"profile": "django"})
    output = formatter(config, source)

    printer(expected, source, output)
    assert expected == output
    assert formatter(config, output) == output


reported = [
    pytest.param("<title>{{a}} <b></title>\n", ["T001"], id="template_tag_in_a_title"),
    pytest.param("<title CLASS='a'>b <img></title>\n", ["H008", "H010"], id="title_tag"),
    pytest.param('<svg><title><img src="a"></title></svg>\n', ["H013"], id="svg"),
    pytest.param(
        "<svg><foreignObject><title><img></title></foreignObject><title><img></title></svg>\n",
        ["H013"],
        id="html_in_an_svg",
    ),
    pytest.param(
        '<p title="<script>">a</p><img src="b"><script>c</script>\n',
        ["H013"],
        id="after_an_attribute_value",
    ),
    pytest.param("<title>a<img>\n<title>b</title>\n", ["H013", "H025"], id="title_never_closed"),
    pytest.param(
        "{% if a %}<svg>{% else %}<svg id='b'>{% endif %}</svg>\n<title><img></title>\n",
        ["H008"],
        id="svg_opened_in_branches",
    ),
]


@pytest.mark.parametrize(("source", "expected"), reported)
def test_reported(source: str, expected: list[str]) -> None:
    findings = linter(config_builder({"profile": "django"}), source, "-", "-")["-"]

    assert [error["code"] for error in findings] == expected


def test_a_finding_shows_the_tag_as_written() -> None:
    config = config_builder({"include": "H025"})
    findings = linter(config, '<p title="<pre>">\n', "-", "-")["-"]

    assert [error["match"] for error in findings] == ['<p title="<pre>">']


@pytest.mark.parametrize(
    "source",
    [
        "<title>\u29d8 <b></title>",
        "<title>&#x29d8; <b></title>",
        "<title>&#10712; <b></title>",
        r"<title>{{ '\u29d8' }} <b></title>",
        r"<title>{{ '\u{29d8}' }} <b></title>",
        "<title>a < b <!-- djlint:off --></title>",
        "<title>a<title><b>",
        "{# <title><b></title> #}",
        "<script>'<title><b></title>'</script>",
    ],
)
def test_nothing_is_swapped(source: str) -> None:
    assert hold_text(source) == (source, False)


@pytest.mark.parametrize(
    "unit",
    [
        "<title><b>",
        "<title>{# ",
        '<p title="<script>"><script>',
        "<p title='<title>",
        "<svg><title><b>",
        '<p title="<pre>"><!-- ',
        "<title><b><? ",
        "<title><b><% ",
    ],
)
def test_unclosed_run_is_read_in_linear_time(unit: str) -> None:
    source = unit * 20000

    started = time.perf_counter()
    held, _ = hold_text(source)

    assert time.perf_counter() - started < 5
    assert len(held) == len(source)
