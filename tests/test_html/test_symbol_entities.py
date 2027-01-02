"""Test symbol entities.

uv run pytest tests/test_html/test_symbol_entities.py
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from djlint.reformat import formatter
from tests.conftest import config_builder, printer

if TYPE_CHECKING:
    from djlint.settings import Config

test_data = [
    pytest.param(
        (
            "<p>I will display &euro;</p>\n"
            "<p>I will display &excl;</p>\n"
            "<p>I will display &#8364;</p>\n"
            "<p>I will display &#x20AC;</p>\n"
        ),
        (
            "<p>I will display €</p>\n"
            "<p>I will display !</p>\n"
            "<p>I will display €</p>\n"
            "<p>I will display €</p>\n"
        ),
        id="symbol_entities_become_the_character",
    ),
    pytest.param(
        ("<p>&lt;div&gt; &amp; &quot; &nbsp; &zwnj; &shy;</p>\n"),
        ("<p>&lt;div&gt; &amp; &quot; &nbsp; &zwnj; &shy;</p>\n"),
        id="syntax_and_invisible_entities_are_kept",
    ),
    pytest.param(
        (
            "<p>&lbrace;&lbrace; name &rbrace;&rbrace; &#123;% if a %&#125; &#x7B;# note #&#x7D; {&percnt; for x in y &#37;} {&num; c &#x23;} &dollar;{ m }</p>\n"
        ),
        (
            "<p>&lbrace;&lbrace; name &rbrace;&rbrace; &#123;% if a %&#125; &#x7B;# note #&#x7D; {&percnt; for x in y &#37;} {&num; c &#x23;} &dollar;{ m }</p>\n"
        ),
        id="template_delimiters_are_kept",
    ),
    pytest.param(
        (
            "<p>Use &#64;if for a condition and &commat;for for a loop.</p>\n"
            "<p>&#x40;else &#064;defer &#x0040;let</p>\n"
        ),
        (
            "<p>Use &#64;if for a condition and &commat;for for a loop.</p>\n"
            "<p>&#x40;else &#064;defer &#x0040;let</p>\n"
        ),
        id="the_at_sign_of_an_angular_block_is_kept",
    ),
    pytest.param(
        (
            '<p title="say &#034;hi&#034;">it&#039;s &#060;b&#062; &#x0026;lt; &#0123;&#0123; &#0160; &#08364;</p>\n'
        ),
        (
            '<p title="say &#034;hi&#034;">it&#039;s &#060;b&#062; &#x0026;lt; &#0123;&#0123; &#0160; €</p>\n'
        ),
        id="syntax_entities_with_leading_zeros_are_kept",
    ),
    pytest.param(
        (
            '<p title="one&#10;two&NewLine;three&#x9;four">a&#32;&#32;b&#13;c &#x202E;d&#8199;e&NoBreak;f &nvlt;b&nvgt;</p>\n'
            "<a title=a&#32;b>c</a>\n"
        ),
        (
            '<p title="one&#10;two&NewLine;three&#x9;four">a&#32;&#32;b&#13;c &#x202E;d&#8199;e&NoBreak;f &nvlt;b&nvgt;</p>\n'
            '<a title="a&#32;b">c</a>\n'
        ),
        id="whitespace_and_control_entities_are_kept",
    ),
    pytest.param(
        ('<p>{% trans "a &mdash; b" %} {{ x|default:"&copy;" }} &mdash;</p>\n'),
        ('<p>{% trans "a &mdash; b" %} {{ x|default:"&copy;" }} —</p>\n'),
        id="entities_inside_template_tags_are_kept",
    ),
    pytest.param(
        ("<p>&mdsah; names nothing</p>\n"),
        ("<p>&mdsah; names nothing</p>\n"),
        id="a_misspelled_entity_is_left_for_the_rule_to_report",
    ),
    pytest.param(
        ("<p>&LT;b&GT; &Lt; &Gt; &Commat; &NBSP;</p>\n"),
        ("<p>&LT;b&GT; \u226a \u226b &Commat; &NBSP;</p>\n"),
        id="the_name_of_an_entity_is_case_sensitive",
    ),
    pytest.param(
        ('<p title="&quotx;">&ltb; &#1; &semi; <a href="?a=1&copyright;">c</a></p>\n'),
        ('<p title="&quotx;">&ltb; &#1; ; <a href="?a=1&copyright;">c</a></p>\n'),
        id="an_entity_that_only_starts_with_a_known_name_is_kept",
    ),
    pytest.param(
        ("<pre>&euro;</pre>\n<script>var s = '&euro;';</script>\n"),
        ("<pre>&euro;</pre>\n<script>var s = '&euro;';</script>\n"),
        id="verbatim_and_script_bodies_are_left_alone",
    ),
]


@pytest.mark.parametrize(("source", "expected"), test_data)
def test_base(source: str, expected: str, basic_config: Config) -> None:
    output = formatter(basic_config, source)

    printer(expected, source, output)
    assert expected == output


def test_no_entity_formatting_keeps_them() -> None:
    source = "<p>I will display &euro;</p>\n"
    config = config_builder({"no_entity_formatting": True})

    assert formatter(config, source) == source
