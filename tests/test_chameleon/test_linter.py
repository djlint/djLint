"""Test that the linter reads the statements of Chameleon.

uv run pytest tests/test_chameleon/test_linter.py
"""

from __future__ import annotations

import time

import pytest

from djlint.settings import Config
from tests.conftest import linter

_MACRO = '<html metal:use-macro="main"><body>'


def _codes(source: str, profile: str = "chameleon") -> set[str]:
    filename = "test.html"
    config = Config(filename, profile=profile)
    return {error["code"] for error in linter(config, source, filename, filename)[filename]}


@pytest.mark.parametrize(
    ("source", "code", "reported"),
    [
        pytest.param('<img src="a" />', "H013", True, id="an attribute that is missing"),
        pytest.param(
            '<img src="a" tal:attributes="title b; alt c" />',
            "H013",
            False,
            id="an attribute a statement writes",
        ),
        pytest.param(
            '<img src="a" tal:attributes="title string:a;; alt b" />',
            "H013",
            True,
            id="a doubled semicolon is part of the expression",
        ),
        pytest.param(
            '<img src="a" tal:attributes="attrs" />', "H013", False, id="a dict of attributes"
        ),
        pytest.param('<img tal:replace="a" />', "H013", False, id="an element that is replaced"),
        pytest.param(
            '<a href="/" tal:content="a"><img src="a" /></a>',
            "H013",
            False,
            id="an element that is only an example",
        ),
        pytest.param(
            '<tal:x content="a"><img src="a" /></tal:x>',
            "H013",
            False,
            id="a statement without a prefix",
        ),
        pytest.param(
            '<b tal:content="a">b</b><img src="a" />',
            "H013",
            True,
            id="an element after an example",
        ),
        pytest.param(
            f'{_MACRO}<metal:x fill-slot="a"><img src="a" /></metal:x></body></html>',
            "H013",
            True,
            id="an element in a slot",
        ),
        pytest.param(
            f'{_MACRO}<img src="a" /></body></html>',
            "H013",
            False,
            id="an element out of the slots",
        ),
        pytest.param('<img src="" tal:attributes="src a" />', "H056", False, id="an empty value"),
        pytest.param(
            '<a href="http://a.b" tal:attributes="href c">a</a>',
            "H022",
            False,
            id="an example link",
        ),
        pytest.param("<html><head></head></html>", "H016", True, id="a page with no title"),
        pytest.param("<html><head></head></html>", "H005", True, id="a page with no language"),
        pytest.param(
            '<html tal:attributes="lang a"></html>',
            "H005",
            False,
            id="a language a statement writes",
        ),
        *(
            pytest.param(source, code, False, id=f"{name} for {code}")
            for name, source in (
                ("a page a macro writes", f"{_MACRO}</body></html>"),
                ("an html tag left out", '<html tal:omit-tag=""><p>a</p></html>'),
                ("a file of macros", '<html><body><p metal:define-macro="a"></p></body></html>'),
            )
            for code in ("H005", "H007", "H016", "H030")
        ),
        *(
            pytest.param(f"<html><head>{head}</head></html>", "H030", reported, id=name)
            for name, head, reported in (
                ("a slot in the head", '<metal:x define-slot="a" />', False),
                ("an expression in the head", "${a}", False),
                ("markup in the head", '<tal:x replace="structure a" />', False),
                ("a title a statement writes", '<title tal:content="structure a" />', True),
                ("an expression in a link", '<link rel="a" href="${b}" />', True),
            )
        ),
        pytest.param('<label for="a">b</label><input />', "H042", True, id="a label for no id"),
        pytest.param(
            '<label for="a">b</label><input tal:attributes="id c" />',
            "H042",
            False,
            id="a label for an id a statement writes",
        ),
        pytest.param(
            '<label for="a">b</label><input /><p tal:content="structure c"></p>',
            "H042",
            False,
            id="a label for an id in other markup",
        ),
        pytest.param('<p id="a"></p><b id="a"></b>', "H053", True, id="an id used twice"),
        pytest.param(
            '<p tal:condition="c" id="a"></p><b tal:condition="not c" id="a"></b>',
            "H053",
            False,
            id="ids with conditions of their own",
        ),
        pytest.param(
            '<p id="a"></p><tal:x condition="c"><b id="a"></b></tal:x>',
            "H053",
            True,
            id="an id with a condition and one without",
        ),
        pytest.param(
            '<div tal:condition="c"><p id="a"></p><b id="a"></b></div>',
            "H053",
            True,
            id="ids with the same condition",
        ),
        pytest.param(
            '<img tal:condition="c" id="a" /><b tal:condition="d" id="a"></b>',
            "H053",
            False,
            id="a condition on an element with no end tag",
        ),
        pytest.param(
            '<p id="a"></p><b id="a" tal:attributes="id c"></b>',
            "H053",
            False,
            id="an id a statement replaces",
        ),
        pytest.param(
            '<table><thead><tr><th>a</th><td tal:condition="b">c</td></tr></thead></table>',
            "H044",
            False,
            id="a cell with a condition",
        ),
        pytest.param('<a href="b"><button>a</button></a>', "H054", True, id="a button in a link"),
        pytest.param(
            '<a href="b" tal:omit-tag="c"><button>a</button></a>',
            "H054",
            False,
            id="a button in a link that may be left out",
        ),
        pytest.param(
            '<div><pre tal:content="a" /><p>b</p></div>',
            "H025",
            False,
            id="an element that closes itself",
        ),
        pytest.param('<div><?python a = "<p>" ?></div>', "H025", False, id="a tag in python code"),
        pytest.param(
            '<form method="POST"></form>', "H029", True, id="a rule without statements to read"
        ),
    ],
)
def test_finding(source: str, code: str, reported: bool) -> None:
    assert (code in _codes(source)) is reported


def test_statements_are_read_only_in_chameleon() -> None:
    assert "H013" in _codes('<img src="a" tal:attributes="alt b" />', "html")


def test_match_is_as_written() -> None:
    config = Config("test.html", profile="chameleon")
    (error,) = (
        error
        for error in linter(config, '<pre class="" />', "test.html", "")["test.html"]
        if error["code"] == "H026"
    )
    assert error["match"] == '<pre class=""'


@pytest.mark.parametrize(
    "source",
    [
        pytest.param('<tal:x condition="a">\n' * 1500, id="elements never closed"),
        pytest.param('<p tal:attributes="a b; ' * 3000, id="statements never closed"),
        pytest.param("<b>\n" * 1500 + "</i>\n" * 5000, id="closing tags of no element"),
        pytest.param("<?python a\n" * 5000, id="python blocks never closed"),
        pytest.param('<pre a="b\n' * 4000, id="tags each opening a value"),
    ],
)
def test_time(source: str) -> None:
    started = time.perf_counter()
    _codes(source)
    assert time.perf_counter() - started < 5
