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
        '<button aria-hidden="true" tabindex="{% if a %}0{% else %}-1{% endif %}">x</button>',
        False,
        id="a tabindex a template tag writes could be negative",
    ),
    pytest.param(
        '<button aria-hidden="true" {% if a %}disabled{% endif %}>x</button>',
        False,
        id="an attribute in a condition may be there",
    ),
    pytest.param(
        '<input aria-hidden="true" {% if a %}type="{% if b %}hidden{% else %}text{% endif %}"{% endif %}>',
        False,
        id="and so may a type in one",
    ),
    pytest.param(
        '<button {% if a %}class="b"{% else %}class="c"{% endif %} aria-hidden="true">x</button>',
        True,
        id="a condition that writes only a class changes nothing",
    ),
    pytest.param(
        '<button {% if a %}type="submit"{% endif %} aria-hidden="true">x</button>',
        True,
        id="and neither does the type of a button",
    ),
    pytest.param(
        '<button class{% if a %}="b"{% endif %} aria-hidden="true">x</button>',
        True,
        id="or a condition around the value of a class",
    ),
    pytest.param(
        '<button tabindex{% if a %}="-1"{% endif %} aria-hidden="true">x</button>',
        False,
        id="around the value of a tabindex it does",
    ),
    pytest.param(
        '<button {%\n  if a %}class="b"{% endif %} aria-hidden="true">x</button>',
        True,
        id="a condition whose name is on the next line",
    ),
    pytest.param(
        '<button aria-hidden="true" {% comment %}disabled{% endcomment %}>x</button>',
        True,
        id="an attribute in a comment block is not there",
    ),
    pytest.param(
        '<input type="hid{% comment %}note{% endcomment %}den" aria-hidden="true">',
        False,
        id="nor does the block leave a space",
    ),
    pytest.param(
        '<button {# {% comment %} #} disabled {# {% endcomment %} #} aria-hidden="true">x</button>',
        False,
        id="a comment block in template comments is none",
    ),
    pytest.param(
        '<button class=a{% if b %}c {% endif %} aria-hidden="true">x</button>',
        True,
        id="a condition that starts in a class without quotes",
    ),
    pytest.param(
        '<button {% if a %}class=b{% endif %} aria-hidden="true">x</button>',
        True,
        id="or ends in it",
    ),
    pytest.param(
        '<button {% if a %}data-b{% endif %} aria-hidden="true">x</button>',
        True,
        id="or ends in a name",
    ),
    pytest.param(
        '<button aria-hidden="true" {% if a %}class=b{% else %}disabled{% endif %}>x</button>',
        False,
        id="an attribute after a class without quotes in another branch",
    ),
    pytest.param(
        '<button aria-hidden="true" {% if a %}data-b{% else %}disabled{% endif %}>x</button>',
        False,
        id="or after a name in one",
    ),
    pytest.param(
        '<button aria-hidden="true" {% if a %}class={% else %}{% endif %}disabled>x</button>',
        False,
        id="or after the condition ends",
    ),
    pytest.param(
        '<button aria-hidden="true" tabindex="0{# note #}">x</button>',
        True,
        id="a comment in a value writes nothing",
    ),
    pytest.param(
        '<button aria-hidden="true" tabindex{% if a %} class="b"{% else %}c{% endif %} tabindex="-1">x</button>',
        False,
        id="a name that a condition may go on with",
    ),
    pytest.param(
        '<input type="hid {#- note -#}den" aria-hidden="true">',
        False,
        id="a comment that takes the space before it",
    ),
    pytest.param(
        '<button aria-hidden="true" tabindex="0{{!-- note --}}">x</button>',
        True,
        id="the dashes of a Handlebars comment take none",
    ),
    pytest.param(
        '<button aria-hidden="true" tabindex="0{{! note -}}">x</button>',
        True,
        id="nor does a dash at its end",
    ),
    pytest.param(
        '<button aria-hidden="true" tabindex="- {{/* note */ -}} 1">x</button>',
        False,
        id="but that of a Go comment does",
    ),
    pytest.param(
        '<button aria-hidden="true" {% block attrs %}{% endblock %}>x</button>',
        False,
        id="a block another template may fill with any attribute",
    ),
    pytest.param(
        '<button aria-hidden="true" {%- block attrs %}class="b"{% endblock %}>x</button>',
        False,
        id="also when it has a class by default",
    ),
    pytest.param(
        '<button aria-hidden="true" tabindex="0" {% if a %}tabindex="-1"{% endif %}>x</button>',
        True,
        id="a second tabindex counts for nothing in a condition either",
    ),
    pytest.param(
        '<button aria-hidden="true" {{ attrs }}>x</button>',
        False,
        id="a template tag may write any attribute",
    ),
    pytest.param(
        '<button {# note #} aria-hidden="true">x</button>', True, id="but a comment writes none"
    ),
    pytest.param(
        '<button aria-hidden="true" data-{{ key }}="x">x</button>',
        True,
        id="and neither does a name that starts otherwise",
    ),
    pytest.param(
        '<button aria-{{ key }}="true" aria-hidden="true">x</button>',
        False,
        id="a name a template tag ends could be one the rule reads",
    ),
    pytest.param(
        """<a title="{# " href #}" aria-hidden="true">x</a>""",
        False,
        id="a name in a comment in a value is not an attribute",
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
