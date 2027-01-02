"""Test cdata.

uv run pytest tests/test_html/test_cdata.py
"""

from __future__ import annotations

import pytest

from djlint.reformat import formatter
from djlint.settings import Config
from tests.conftest import printer

test_data = [
    pytest.param(
        (
            "<span><![CDATA[<sender>John Smith</sender>]]></span>\n"
            "<span><![CDATA[1]]> a <![CDATA[2]]></span>\n"
            "<span><![CDATA[1]]> <br> <![CDATA[2]]></span>\n"
        ),
        (
            "<span><![CDATA[<sender>John Smith</sender>]]></span>\n"
            "<span><![CDATA[1]]> a <![CDATA[2]]></span>\n"
            "<span><![CDATA[1]]>\n"
            "    <br>\n"
            "<![CDATA[2]]></span>\n"
        ),
        id="cdata",
    ),
    pytest.param(
        "<div><![CDATA[  <p>  ]]></div>\n",
        "<div><![CDATA[  <p>  ]]></div>\n",
        id="cdata_spaces_and_tags_are_kept",
    ),
    pytest.param(
        "<![CDATA[\n  <p>a</p>\n     x\n]]>\n",
        "<![CDATA[\n  <p>a</p>\n     x\n]]>\n",
        id="multiline_cdata_is_kept",
    ),
    pytest.param(
        "<title><![CDATA[{{a}} {%if b%}\n  <b>{%endif%}]]></title>\n",
        "<title><![CDATA[{{a}} {%if b%}\n  <b>{%endif%}]]></title>\n",
        id="template_tags_in_cdata_are_kept",
    ),
    pytest.param(
        "<![CDATA[  <p> {# djlint:off #}  <p>  {# djlint:on #}  <p>  ]]><div><p>a</p></div>\n",
        (
            "<![CDATA[  <p> {# djlint:off #}  <p>  {# djlint:on #}  <p>  ]]>\n"
            "<div>\n"
            "    <p>a</p>\n"
            "</div>\n"
        ),
        id="djlint_off_and_on_in_cdata",
    ),
    pytest.param(
        "<![CDATA[ {# djlint:off #} ]]><div><p>a</p></div>\n",
        "<![CDATA[ {# djlint:off #} ]]><div><p>a</p></div>\n",
        id="djlint_off_that_cdata_leaves_open",
    ),
    pytest.param(
        "<pre>\n<![CDATA[ a ]]>   \n</pre>\n",
        "<pre>\n<![CDATA[ a ]]>   \n</pre>\n",
        id="spaces_after_cdata_in_pre_are_kept",
    ),
    pytest.param(
        "<![cdata[ a ]]><![CDATA[ b ]]>\n",
        "<![cdata[ a ]]><![CDATA[ b ]]>\n",
        id="lowercase_cdata_is_no_cdata",
    ),
    *(
        pytest.param(
            f"{opening}<div><p>a</p></div>{closing}\n",
            f"{opening}\n<div>\n    <p>a</p>\n</div>\n{closing}\n",
            id=f"no_cdata_in_{name}",
        )
        for name, opening, closing in (
            ("template_comment", "{# <![CDATA[ #}", "{# ]]> #}"),
            ("html_comment", "<!-- <![CDATA[ -->", "<!-- ]]> -->"),
            ("string", '{{ "<![CDATA[" }}', '{{ "]]>" }}'),
            ("attribute", '<br title="<![CDATA[">', '<br title="]]>">'),
            ("textarea", "<textarea><![CDATA[</textarea>", "<textarea>]]></textarea>"),
            ("unclosed_cdata", "<![CDATA[", "<br>"),
        )
    ),
]


@pytest.mark.parametrize(("source", "expected"), test_data)
def test_base(source: str, expected: str, basic_config: Config) -> None:
    output = formatter(basic_config, source)

    printer(expected, source, output)
    assert expected == output
    assert formatter(basic_config, output) == output


@pytest.mark.parametrize(
    ("contents", "last_block"),
    [
        ("{% block b %}", "a"),
        ("{% endblock %}{% block b %}", "b"),
        ("{% block b %}{# {% endblock %} #}", "a"),
        ("{% block b %}{% comment %}{% endblock %}{% endcomment %}", "a"),
    ],
)
def test_block_tags_in_cdata_about_what_is_around_it(contents: str, last_block: str) -> None:
    config = Config("dummy/source.html", profile="django", name_endblocks=True)
    inner_end = "    {% endblock %}\n" if last_block == "a" else ""
    source = f"{{% block a %}}\n    <![CDATA[{contents}]]>\n    text\n{inner_end}{{% endblock %}}\n"

    output = formatter(config, source)

    assert output.endswith(f"{{% endblock {last_block} %}}\n")
    assert "{% endblock b %}" in output


def test_set_in_cdata_with_a_set_block_elsewhere(jinja_config: Config) -> None:
    source = "<![CDATA[  {% set a = 1 %}  <p>  ]]>\n{% set b %}x{% endset %}\n"

    assert formatter(jinja_config, source) == source


def test_set_block_with_a_filter_that_cdata_opens(jinja_config: Config) -> None:
    source = "<![CDATA[{% set a | f(b=1) %}<p>]]>{% endset %}\n"
    no_cdata = source.replace("CDATA", "cdata")

    output = formatter(jinja_config, source)

    assert output == formatter(jinja_config, no_cdata).replace("cdata", "CDATA")


@pytest.mark.parametrize(
    ("profile", "name"),
    [("django", "blocktrans"), ("django", "blocktranslate"), ("jinja", "trans")],
)
def test_translated_text_that_cdata_opens_is_kept(profile: str, name: str) -> None:
    config = Config("dummy/source.html", profile=profile)
    source = f"<![CDATA[{{% {name} %}}]]>   \ntext   \n{{% end{name} %}}\n"

    assert formatter(config, source) == source
