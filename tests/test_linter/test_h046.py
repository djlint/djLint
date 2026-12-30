"""Test linter code H046.

uv run pytest tests/test_linter/test_h046.py
"""

from __future__ import annotations

import pytest

from djlint.settings import Config
from tests.conftest import linter

test_data = [
    pytest.param(('<input tabindex="1">'), (True), id="a positive value jumps the tab order"),
    pytest.param(("<input tabindex=3>"), (True), id="an unquoted value counts too"),
    pytest.param(('<div\n     tabindex="2">x</div>'), (True), id="the attribute may start a line"),
    pytest.param(
        ('<input tabindex="01">'), (True), id="a leading zero does not hide a positive value"
    ),
    pytest.param(('<input tabindex="+0002">'), (True), id="a sign and leading zeros still count"),
    pytest.param(("<input tabindex=01>"), (True), id="an unquoted leading zero counts too"),
    pytest.param(('<input tabindex="0">'), (False), id="zero keeps the document order"),
    pytest.param(('<input tabindex="00">'), (False), id="zeros alone are still zero"),
    pytest.param(('<input tabindex="-1">'), (False), id="minus one leaves the tab order"),
    pytest.param(
        ('<div data-tabindex="1">x</div>'), (False), id="a name that merely ends in tabindex"
    ),
    pytest.param(
        ('<div tabindex="{{ i }}">x</div>'), (False), id="a value written by a template tag"
    ),
    pytest.param(
        ('<div title="tabindex=1">x</div>'), (False), id="text inside a value is not an attribute"
    ),
    pytest.param(
        ('<div title="press tabindex=1">x</div>'),
        (False),
        id="spaced text inside a value is not an attribute either",
    ),
    pytest.param(("<p>set tabindex=1 on it</p>"), (False), id="text between tags"),
    pytest.param(('<div :tabindex="1">x</div>'), (False), id="a framework binding"),
    pytest.param(
        ('<li {% if active %} tabindex="1" {% endif %}>x</li>'),
        (True),
        id="an attribute written by a template branch",
    ),
    pytest.param(('<div tabindex =\n"1">x</div>'), (True), id="spaced across a line"),
    pytest.param(
        ('<a title=don\'t>x</a>\n<div tabindex="3">x</div>'),
        (True),
        id="after a tag that leaves a quote open",
    ),
    pytest.param(
        ('<b tabindex="-1" tabindex="1">x</b>'), (False), id="the browser keeps the first of two"
    ),
    pytest.param(
        ('<b {% if a %}tabindex="0"{% else %}tabindex="1"{% endif %}>x</b>'),
        (True),
        id="either branch may be the one that counts",
    ),
    pytest.param(("<a href=/search?tabindex=1>x</a>"), (False), id="text inside an unquoted value"),
    pytest.param(
        ('<a title=don\'t tabindex="1">x</a>'), (True), id="after a quote in an unquoted value"
    ),
    pytest.param(
        ('<b class="{{ c }}" tabindex="-1" tabindex="1">x</b>'),
        (False),
        id="a template tag in a value does not make the first conditional",
    ),
    pytest.param(
        ('<b {% if a %}tabindex="-1"{% endif %} tabindex="1">x</b>'),
        (True),
        id="the first may not be written",
    ),
    pytest.param(('<b {# tabindex="1" #}>x</b>'), (False), id="commented out"),
    pytest.param(
        ('<b {% comment %}tabindex="1"{% endcomment %}>x</b>'),
        (False),
        id="in a comment block inside the tag",
    ),
    pytest.param(
        ('<b {# djlint:off #}tabindex="1"{# djlint:on #}>x</b>'),
        (False),
        id="in a djlint:off region inside the tag",
    ),
    pytest.param(
        ('<b data-options={} tabindex="1">x</b>'), (True), id="after braces in an unquoted value"
    ),
    pytest.param(
        ('<b data-{{ name }}tabindex="1">x</b>'), (False), id="a name a template tag begins"
    ),
]


@pytest.mark.parametrize(("source", "reported"), test_data)
def test_h046(source: str, reported: bool) -> None:
    filename = "test.html"
    config = Config(filename, profile="django")

    findings = linter(config, source, filename, filename)[filename]
    codes = [error["code"] for error in findings]

    assert ("H046" in codes) is reported
