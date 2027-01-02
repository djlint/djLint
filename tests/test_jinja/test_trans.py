"""Test jinja trans tags.

uv run pytest tests/test_jinja/test_trans.py
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from djlint.reformat import formatter
from tests.conftest import config_builder, printer

if TYPE_CHECKING:
    from typing import Any

    from djlint.settings import Config

test_data = [
    pytest.param(
        ("<div>\n    {% trans %}\n    <p>content</p>\n    {% endtrans %}\n</div>"),
        ("<div>\n    {% trans %}\n    <p>content</p>\n    {% endtrans %}\n</div>\n"),
        id="endtrans_keeps_indent_level",
    ),
    pytest.param(
        (
            "<section>\n"
            "    <div>\n"
            "        {% trans count=counter %}\n"
            "        text here\n"
            "        {% endtrans %}\n"
            "    </div>\n"
            "    <p>after</p>\n"
            "</section>"
        ),
        (
            "<section>\n"
            "    <div>\n"
            "        {% trans count=counter %}\n"
            "        text here\n"
            "        {% endtrans %}\n"
            "    </div>\n"
            "    <p>after</p>\n"
            "</section>\n"
        ),
        id="endtrans_does_not_shift_following_tags",
    ),
]


@pytest.mark.parametrize(("source", "expected"), test_data)
def test_base(source: str, expected: str, jinja_config: Config) -> None:
    output = formatter(jinja_config, source)

    printer(expected, source, output)
    assert expected == output


# A translation is looked up by the text of its block, so none of it may change.
kept = [
    pytest.param(
        "<div>\n<p>\n{% trans %}\nHello\n  world\n{% endtrans %}\n</p>\n</div>\n",
        ("<div>\n    <p>\n        {% trans %}\nHello\n  world\n{% endtrans %}\n    </p>\n</div>\n"),
        {},
        id="lines",
    ),
    pytest.param(
        "<div>\n<p>{% trans %}Hello\nworld{% endtrans %}</p>\n</div>\n",
        "<div>\n    <p>{% trans %}Hello\nworld{% endtrans %}</p>\n</div>\n",
        {},
        id="lines beside the tags",
    ),
    pytest.param(
        "<p>{% trans %}a<br/>b <a href='c'  id=d>&copy; e</a>{% endtrans %}</p>\n",
        "<p>{% trans %}a<br/>b <a href='c'  id=d>&copy; e</a>{% endtrans %}</p>\n",
        {},
        id="markup",
    ),
    pytest.param(
        "<div>\n{% trans count=n %}\n{{count}} item\n{% pluralize %}\n{{count}} items\n{% endtrans %}\n</div>\n",
        (
            "<div>\n"
            "    {% trans count=n %}\n"
            "{{count}} item\n"
            "{% pluralize %}\n"
            "{{count}} items\n"
            "{% endtrans %}\n"
            "</div>\n"
        ),
        {},
        id="plural",
    ),
    pytest.param(
        '<div>\n{% trans "a" %}\n<br/>\n{%- trans "b" -%}\nc<br/>\n{%- endtrans -%}\n</div>\n',
        (
            "<div>\n"
            '    {% trans "a" %}\n'
            "    <br />\n"
            '    {%- trans "b" -%}\n'
            "c<br/>\n"
            "{%- endtrans -%}\n"
            "</div>\n"
        ),
        {},
        id="after a tag without a block",
    ),
    pytest.param(
        (
            '<input title="{% trans %}a &copy;{% endtrans %}"'
            ' alt="{% trans %}b &copy;{% endtrans %}">\n'
        ),
        (
            '<input alt="{% trans %}b &copy;{% endtrans %}"'
            ' title="{% trans %}a &copy;{% endtrans %}">\n'
        ),
        {"sort_attributes": True, "max_attribute_length": 100},
        id="sorted attributes",
    ),
    pytest.param(
        "<p title='{% trans %}say \"hi\" now{% endtrans %}'>x</p>\n",
        "<p title='{% trans %}say \"hi\" now{% endtrans %}'>x</p>\n",
        {},
        id="quotes of the other kind in an attribute",
    ),
    pytest.param(
        "<p>{% trans %}a<br/>{% endtrans %}</p>\n<title>a <div> b</title>\n<p>c</p>\n",
        "<p>{% trans %}a<br/>{% endtrans %}</p>\n<title>a <div> b</title>\n<p>c</p>\n",
        {},
        id="a tag in a title after it is still text",
    ),
    pytest.param(
        (
            "<p>{% trans %}a <!-- djlint:off -->{% endtrans %}</p>\n"
            "<div   class=x></div>\n<!-- djlint:on -->\n<div   class=y></div>\n"
        ),
        (
            "<p>{% trans %}a <!-- djlint:off -->{% endtrans %}</p>\n"
            '<div   class=x></div>\n<!-- djlint:on -->\n    <div class="y"></div>\n'
        ),
        {},
        id="djlint:off inside it reaches past its end",
    ),
    pytest.param(
        (
            "<!-- djlint:off -->\n<div   class=x></div>\n"
            "<p>{% trans %}a<br/><!-- djlint:on -->{% endtrans %}</p>\n<div   class=y></div>\n"
        ),
        (
            "<!-- djlint:off -->\n<div   class=x></div>\n"
            "<p>{% trans %}a<br/><!-- djlint:on -->{% endtrans %}</p>\n"
            '<div class="y"></div>\n'
        ),
        {},
        id="djlint:on inside it ends what came before",
    ),
    pytest.param(
        (
            "<p>{% trans %}a<br/> <!-- djlint:off -->b<br/><!-- djlint:on --> c<br/>"
            "{% endtrans %}</p>\n<div   class=y></div>\n"
        ),
        (
            "<p>{% trans %}a<br/> <!-- djlint:off -->b<br/><!-- djlint:on --> c<br/>"
            '{% endtrans %}</p>\n<div class="y"></div>\n'
        ),
        {},
        id="a djlint:off and its djlint:on inside it",
    ),
    pytest.param(
        "<p>{% trans %}a {# {% endtrans %} #} b<br/>{% endtrans %}</p>\n",
        "<p>{% trans %}a {# {% endtrans %} #} b<br/>{% endtrans %}</p>\n",
        {},
        id="an end tag in a comment does not end it",
    ),
    pytest.param(
        "<p>{% trans trimmed=x, s='trimmed' %}a<br/>{% endtrans %}</p>\n",
        "<p>{% trans trimmed=x, s='trimmed' %}a<br/>{% endtrans %}</p>\n",
        {},
        id="a variable or a string of the name trimmed",
    ),
    pytest.param(
        (
            "<div>{% trans %}<script>f( )</script>{% endtrans %}"
            "{% blocktrans %}<script>f( )</script>{% endblocktrans %}</div>\n"
        ),
        (
            "<div>\n    {% trans %}<script>f( )</script>{% endtrans %}"
            "{% blocktrans %}<script>f( )</script>{% endblocktrans %}\n</div>\n"
        ),
        {"format_js": True},
        id="a script",
    ),
    pytest.param(
        "<div>\n{%~ trans %}\n   a\n     b\n{%~ endtrans %}\n</div>\n",
        "<div>\n    {%~ trans %}\n   a\n     b\n{%~ endtrans %}\n</div>\n",
        {"profile": "html"},
        id="whitespace control of Twig",
    ),
    pytest.param(
        "<div>\n{% trans %}a<br/>\n   b{% endtrans\n%}\n<p>c</p>\n</div>\n",
        "<div>\n    {% trans %}a<br/>\n   b{% endtrans\n%}\n    <p>c</p>\n</div>\n",
        {},
        id="end tag over two lines",
    ),
    pytest.param(
        "<p>{% trans n=trimmed, m=x.trimmed %}a<br/>{% endtrans %}</p>\n",
        "<p>{% trans n=trimmed, m=x.trimmed %}a<br/>{% endtrans %}</p>\n",
        {},
        id="trimmed as the value of a variable",
    ),
    pytest.param(
        (
            '<p class="{% trans %}a   b\n c{% endtrans %}"'
            ' style="{% trans %}a: b;  c: d;{% endtrans %}">x</p>\n'
        ),
        (
            '<p class="{% trans %}a   b\n c{% endtrans %}"\n'
            '   style="{% trans %}a: b;  c: d;{% endtrans %}">x</p>\n'
        ),
        {},
        id="class and style",
    ),
    pytest.param(
        """<p onclick="f('{% trans %}a &quot;b&quot;  c{% endtrans %}' )">x</p>\n""",
        """<p onclick="f('{% trans %}a &quot;b&quot;  c{% endtrans %}' )">x</p>\n""",
        {"format_attribute_js_json": True},
        id="script in an attribute",
    ),
    pytest.param(
        (
            "<div>\n{% trans\n n=n %}<b  id=z>{{n}}</b>{% endtrans %}<b  id=z>u</b>\n"
            "{% blocktrans\n n=n %}<b  id=z>{{n}}</b>{% endblocktrans %}\n<p>c</p>\n</div>\n"
        ),
        (
            "<div>\n    {% trans\n        n=n %}<b  id=z>{{n}}</b>{% endtrans %}"
            '<b id="z">u</b>\n'
            "    {% blocktrans\n        n=n %}<b  id=z>{{n}}</b>{% endblocktrans %}\n"
            "    <p>c</p>\n</div>\n"
        ),
        {"max_attribute_length": 3},
        id="markup after an opening tag over several lines",
    ),
    pytest.param(
        "<p>{% trans %}a\n\n  </p>{% endtrans %}</p>\n",
        "<p>{% trans %}a\n\n  </p>{% endtrans %}\n</p>\n",
        {},
        id="an end tag that closes an element from outside",
    ),
    pytest.param(
        "<script>f( '{% trans %}a  b( ){% endtrans %}' );{% trans %}g( );{% endtrans %}</script>\n",
        (
            "<script>\n    f('{% trans %}a  b( ){% endtrans %}');\n"
            "    {% trans %}g( );{% endtrans %}\n</script>\n"
        ),
        {"format_js": True},
        id="in a script",
    ),
    pytest.param(
        '<p>{{ f("\\ufdd2\\ufdd3") }}</p>\n',
        '<p>{{ f("\\ufdd2\\ufdd3") }}</p>\n',
        {},
        id="escapes of what stands for a letter of the tags",
    ),
    pytest.param(
        "<div>\n{% trans trimmed %}\na<br/>\n{% endtrans %}\n</div>\n",
        "<div>\n    {% trans trimmed %}\n    a\n    <br />\n    {% endtrans %}\n</div>\n",
        {},
        id="trimmed is laid out",
    ),
    pytest.param(
        "<div>\n{% trans %}\na\n{% endtrans %}\n</div>\n",
        "<div>\n    {% trans %}\n        a\n    {% endtrans %}\n</div>\n",
        {"custom_blocks": "trans"},
        id="custom block is laid out",
    ),
    pytest.param(
        "<div>\n{% trans %}\na\n{% endtrans %}\n</div>\n",
        "<div>\n    {% trans %}\n        a\n    {% endtrans %}\n</div>\n",
        {"custom_blocks": "TRANS"},
        id="custom block in another case is laid out",
    ),
]


@pytest.mark.parametrize(("source", "expected", "options"), kept)
def test_text(source: str, expected: str, options: dict[str, Any]) -> None:
    config = config_builder({"profile": "jinja", **options})
    output = formatter(config, source)

    printer(expected, source, output)
    assert expected == output
    assert formatter(config, output) == output
