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
            '<img src="a" tal:attributes="title string:a;;; alt b" />',
            "H013",
            False,
            id="a part after a doubled semicolon",
        ),
        pytest.param(
            '<img src="a" tal:attributes="title string:a&amp; alt b" />',
            "H013",
            True,
            id="a character reference in an expression",
        ),
        pytest.param(
            '<img src="a" tal:attributes="title string:a&amp;; alt b" />',
            "H013",
            False,
            id="a part after a character reference",
        ),
        pytest.param(
            '<img src="a" i18n:attributes="title; alt b" />',
            "H013",
            False,
            id="an attribute a translation writes",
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
        pytest.param(
            '<p metal:extend-macro="a"><img src="b" /></p>',
            "H013",
            False,
            id="an element out of the slots of an extended macro",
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
        pytest.param(
            '<html><head></head><body class="define-macro">metal:define-macro</body></html>',
            "H016",
            True,
            id="a page that only names a macro",
        ),
        pytest.param(
            '<html><head tal:content="a"></head></html>',
            "H016",
            False,
            id="a head a statement writes",
        ),
        pytest.param('<label for="a">b</label><input />', "H042", True, id="a label for no id"),
        pytest.param(
            '<label for="a">b</label><input tal:attributes="id c" />',
            "H042",
            False,
            id="a label for an id a statement writes",
        ),
        pytest.param(
            '<label for="a">b</label><input /><p tal:content="c"></p>',
            "H042",
            False,
            id="a label for an id in other markup",
        ),
        pytest.param(
            '<label for="a">b</label><input /><p>a structure</p>',
            "H042",
            True,
            id="a label next to a word of the template language",
        ),
        pytest.param(
            '<label for="a" tal:replace="c">b</label><input />',
            "H042",
            False,
            id="a label replaced",
        ),
        pytest.param('<p id="a"></p><b id="a"></b>', "H053", True, id="an id used twice"),
        pytest.param(
            '<template tal:omit-tag=""><p id="a"></p></template><p id="a"></p>',
            "H053",
            True,
            id="an id in a template that is never there",
        ),
        pytest.param(
            '<template><p id="a"></p></template><p id="a"></p>',
            "H053",
            False,
            id="an id in a template that stays",
        ),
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
        pytest.param(
            '<table><thead><tr><th tal:condition="b">a</th><td>c</td></tr></thead></table>',
            "H044",
            False,
            id="a cell next to one with a condition",
        ),
        pytest.param(
            '<table><thead><tr><th tal:repeat="a b">a</th><td>c</td></tr></thead></table>',
            "H044",
            False,
            id="a cell next to one that may be repeated no time",
        ),
        pytest.param(
            '<table><thead><tr><th tal:condition="b">a</th><th>c</th><td>d</td></tr></thead></table>',
            "H044",
            True,
            id="a cell unlike one without a condition",
        ),
        pytest.param('<a href="b"><button>a</button></a>', "H054", True, id="a button in a link"),
        pytest.param(
            '<a href="b" tal:omit-tag="c"><button>a</button></a>',
            "H054",
            False,
            id="a button in a link that may be left out",
        ),
        pytest.param(
            '<a href="b" tal:attributes="href c"><button>a</button></a>',
            "H054",
            False,
            id="a button in a link that may have no address",
        ),
        pytest.param(
            '<a href="b"><i tal:omit-tag=""><button>a</button></i></a>',
            "H054",
            True,
            id="a button in an element left out of a link",
        ),
        pytest.param(
            '<a href="b"><template tal:omit-tag=""><button>a</button></template></a>',
            "H054",
            True,
            id="a button in a template that is never there",
        ),
        pytest.param(
            '<a href="b"><template><button>a</button></template></a>',
            "H054",
            False,
            id="a button in a template that stays",
        ),
        pytest.param(
            '<a href="b"><textarea /></a>',
            "H054",
            True,
            id="an element that closes itself in a link",
        ),
        pytest.param('<script src="" />', "H056", True, id="an empty value of a closed element"),
        pytest.param(
            '<script type="text/javascript" /><p>a</p>',
            "H024",
            True,
            id="a type of a closed element",
        ),
        pytest.param(
            '<pre>a <script src="" /></pre>', "H056", False, id="a closed element in a pre"
        ),
        pytest.param(
            """<p title='${"<img src=a />"}'>b</p>""",
            "H013",
            False,
            id="a tag in an expression of an attribute",
        ),
        pytest.param(
            """<p>${"<img src='a' />"}</p>""", "H013", True, id="a tag that ends an expression"
        ),
        pytest.param(
            '<p>${ a</p><img src="a" /><p>b }</p>', "H013", True, id="braces in two texts"
        ),
        pytest.param(
            """<!-- <?python --><p>${"<img src='a' />"}</p> ?>""",
            "H013",
            True,
            id="a python block opened in a comment",
        ),
        pytest.param(
            '<p style="a: b" tal:attributes="style c">a</p>', "H021", False, id="a style written"
        ),
        pytest.param(
            '<p aria-a="b" tal:attributes="aria-a c">a</p>',
            "H048",
            False,
            id="an aria name written",
        ),
        pytest.param(
            '<p aria-a="b" tal:attributes="title c">a</p>', "H048", True, id="another name written"
        ),
        pytest.param("<video><p>a</p></video>", "H057", True, id="a video with no captions"),
        pytest.param(
            '<video><tal:x replace="structure a" /></video>',
            "H057",
            False,
            id="a video with other markup",
        ),
        pytest.param('<video tal:content="a"></video>', "H057", False, id="a video with a content"),
        pytest.param(
            '<video tal:on-error="structure a"></video>',
            "H057",
            False,
            id="a video that an error fills",
        ),
        pytest.param(
            '<html tal:content="structure a"></html>', "H016", False, id="a page with a content"
        ),
        pytest.param(
            '<html tal:content="structure a"></html>',
            "H005",
            True,
            id="a page with a content and no language",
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


@pytest.mark.parametrize(
    ("source", "code", "match"),
    [
        pytest.param('<pre class="" />', "H026", '<pre class=""', id="a closed element"),
        pytest.param(
            '<p>${x}</p><pre /><img src="\u29d8" />',
            "H013",
            '<img src="\u29d8" />',
            id="a character that stands for another",
        ),
    ],
)
def test_match_is_as_written(source: str, code: str, match: str) -> None:
    config = Config("test.html", profile="chameleon")
    (error,) = (
        error
        for error in linter(config, source, "test.html", "")["test.html"]
        if error["code"] == code
    )
    assert error["match"] == match


@pytest.mark.parametrize(
    "source",
    [
        pytest.param('<tal:x condition="a">\n' * 1500, id="elements never closed"),
        pytest.param('<p tal:attributes="a b; ' * 3000, id="statements never closed"),
        pytest.param("<b>\n" * 1500 + "</i>\n" * 5000, id="closing tags of no element"),
        pytest.param("<?python a\n" * 5000, id="python blocks never closed"),
        pytest.param("${ a\n" * 5000, id="expressions never closed"),
        pytest.param("${ # " * 10000, id="comments in expressions never closed"),
        pytest.param(
            "${ # " * 5000 + "\n" + "( " * 5000, id="brackets after many expressions in a comment"
        ),
        pytest.param("<p a='${" * 5000, id="expressions in tags never closed"),
        pytest.param("${string:" * 10000 + "}", id="expressions in expressions that are text"),
        pytest.param("<video>" * 3000 + "</video>" * 3000, id="videos in videos"),
        pytest.param('<pre a="b\n' * 4000, id="tags each opening a value"),
    ],
)
def test_time(source: str) -> None:
    started = time.perf_counter()
    _codes(source)
    assert time.perf_counter() - started < 5
