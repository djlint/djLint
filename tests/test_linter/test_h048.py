"""Test linter code H048.

uv run pytest tests/test_linter/test_h048.py
"""

from __future__ import annotations

import pytest

from djlint.settings import Config
from tests.conftest import linter

test_data = [
    pytest.param(('<div aria-lable="x">y</div>'), (True), id="a misspelled name does nothing"),
    pytest.param(
        ('<div aria-hidden-thing="x">y</div>'), (True), id="and neither does an invented one"
    ),
    pytest.param(('<div aria-label="x">y</div>'), (False), id="a name the specification defines"),
    pytest.param(('<div aria-description="x">y</div>'), (False), id="including the newer ones"),
    pytest.param(
        ('<div :aria-label="x">y</div>'), (False), id="a vue binding is not a plain aria name"
    ),
    pytest.param(('<div [attr.aria-label]="x">y</div>'), (False), id="nor is an angular one"),
    pytest.param(('<div data-aria-lable="x">y</div>'), (False), id="nor is a data attribute"),
    pytest.param(
        ('<!-- djlint:off --><div aria-lable="x">y</div><!-- djlint:on -->'),
        (False),
        id="inside a djlint:off region",
    ),
    pytest.param(
        ('<div aria-{{ state }}="true">y</div>'), (False), id="a name a template tag ends"
    ),
    pytest.param(
        ('<div aria-{% if a %}label{% else %}labelledby{% endif %}="x">y</div>'),
        (False),
        id="a name a condition ends",
    ),
    pytest.param(
        ('<div {% if a %}aria-lable="x"{% endif %}>y</div>'),
        (True),
        id="an attribute written by a template branch",
    ),
    pytest.param(
        ('<div {# aria-lable="x" #}>y</div>'), (False), id="an attribute that is commented out"
    ),
    pytest.param(
        ('<div {% comment %}aria-lable="x"{% endcomment %}>y</div>'),
        (False),
        id="in a comment block inside the tag",
    ),
]


@pytest.mark.parametrize(("source", "reported"), test_data)
def test_h048(source: str, reported: bool) -> None:
    filename = "test.html"
    config = Config(filename, profile="django")

    findings = linter(config, source, filename, filename)[filename]
    codes = [error["code"] for error in findings]

    assert ("H048" in codes) is reported
