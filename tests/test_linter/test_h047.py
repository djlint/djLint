"""Test linter code H047.

uv run pytest tests/test_linter/test_h047.py
"""

from __future__ import annotations

import pytest

from djlint.settings import Config
from tests.conftest import linter

test_data = [
    pytest.param(('<button aria-hidden="true">x</button>'), (True), id="a button takes focus"),
    pytest.param(
        ('<a href="/x" aria-hidden="true">x</a>'), (True), id="a link with an href takes focus"
    ),
    pytest.param(
        ('<div tabindex="0" aria-hidden="true">x</div>'), (True), id="so does a tabindex of zero"
    ),
    pytest.param(
        ('<div contenteditable aria-hidden="true">x</div>'),
        (True),
        id="and so does contenteditable",
    ),
    pytest.param(
        ('<span aria-hidden="true">x</span>'),
        (False),
        id="hiding a decorative icon is the ordinary use",
    ),
    pytest.param(
        ('<i class="fa" aria-hidden="true"></i>'), (False), id="the same icon written as an i"
    ),
    pytest.param(
        ('<a aria-hidden="true">x</a>'), (False), id="a link with no href is not focusable"
    ),
    pytest.param(
        ('<button disabled aria-hidden="true">x</button>'),
        (False),
        id="a disabled control is out of the order",
    ),
    pytest.param(
        ('<button tabindex="-1" aria-hidden="true">x</button>'),
        (False),
        id="and so is one taken out by hand",
    ),
    pytest.param(
        ('<input type="hidden" aria-hidden="true">'), (False), id="a hidden input is not focusable"
    ),
    pytest.param(
        ('<button disabled tabindex="0" aria-hidden="true">x</button>'),
        (False),
        id="a disabled control stays out of the order whatever its tabindex",
    ),
    pytest.param(
        ('<input type="hidden" tabindex="0" aria-hidden="true">'),
        (False),
        id="and so does a hidden input",
    ),
    pytest.param(
        ('<div tabindex="-0" aria-hidden="true">x</div>'),
        (True),
        id="a tabindex of minus zero is zero",
    ),
    pytest.param(
        (f'<div tabindex="{"0" * 4301}" aria-hidden="true">x</div>'),
        (True),
        id="a tabindex past the integer conversion limit is still judged",
    ),
    pytest.param(
        (f'<div tabindex="-{"0" * 4300}1" aria-hidden="true">x</div>'),
        (False),
        id="and a long negative one is still out of the order",
    ),
    pytest.param(
        ('<a href="/x" disabled aria-hidden="true">x</a>'),
        (True),
        id="disabled does nothing to a link",
    ),
    pytest.param(
        ('<fieldset disabled tabindex="0" aria-hidden="true">x</fieldset>'),
        (True),
        id="or to a fieldset's own tabindex",
    ),
    pytest.param(
        ('<button hidden aria-hidden="true">x</button>'),
        (False),
        id="a hidden button is not rendered",
    ),
    pytest.param(
        ('<div hidden="until-found" tabindex="0" aria-hidden="true">x</div>'),
        (True),
        id="one hidden until found still takes focus",
    ),
    pytest.param(
        ('<div inert tabindex="0" aria-hidden="true">x</div>'),
        (False),
        id="an inert element does not",
    ),
    pytest.param(('<input aria-hidden="true">'), (True), id="an input without a type takes focus"),
    pytest.param(
        ('<input type="{{ type }}" aria-hidden="true">'),
        (False),
        id="an input whose type a template tag writes could be hidden",
    ),
    pytest.param(
        ('<input type="${type}" aria-hidden="true">'),
        (False),
        id="and so could one written by a mako expression",
    ),
    pytest.param(
        ('<button tabindex="-1" tabindex="0" aria-hidden="true">x</button>'),
        (False),
        id="the first of two tabindexes counts",
    ),
    pytest.param(
        ('<div contenteditable="inherit" aria-hidden="true">x</div>'),
        (False),
        id="contenteditable with another value does not make it editable",
    ),
    pytest.param(
        ('<div contenteditable="plaintext-only" aria-hidden="true">x</div>'),
        (True),
        id="plaintext-only does",
    ),
    pytest.param(
        ('<button aria-hidden="false">x</button>'), (False), id="only true hides the element"
    ),
    pytest.param(
        ('<video controls aria-hidden="true"></video>'),
        (True),
        id="a video with controls takes focus",
    ),
    pytest.param(
        ('<video aria-hidden="true"></video>'), (False), id="a video without controls does not"
    ),
    pytest.param(
        ('<!-- djlint:off --><button aria-hidden="true">x</button><!-- djlint:on -->'),
        (False),
        id="inside a djlint:off region",
    ),
]


@pytest.mark.parametrize(("source", "reported"), test_data)
def test_h047(source: str, reported: bool) -> None:
    filename = "test.html"
    config = Config(filename, profile="django")

    findings = linter(config, source, filename, filename)[filename]
    codes = [error["code"] for error in findings]

    assert ("H047" in codes) is reported
