"""Test whitespace.

uv run pytest tests/test_html/test_whitespace.py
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
            "<a>Lorem</a>, ispum dolor sit <strong>amet</strong>.\n"
            "<div><a>Lorem</a>, ispum dolor sit <strong>amet</strong>.</div>\n"
            "<div><div><a>Lorem</a>, ispum dolor sit <strong>amet</strong>.</div></div>\n"
        ),
        (
            "<a>Lorem</a>, ispum dolor sit <strong>amet</strong>.\n"
            "<div><a>Lorem</a>, ispum dolor sit <strong>amet</strong>.</div>\n"
            "<div>\n"
            "    <div><a>Lorem</a>, ispum dolor sit <strong>amet</strong>.</div>\n"
            "</div>\n"
        ),
        id="break_tags",
    ),
    pytest.param(
        (
            "<button>Click here! Click here! Click here! Click here! Click here! Click here!</button>\n"
            "<button>\n"
            "Click here! Click here! Click here! Click here! Click here! Click here!\n"
            "</button>\n"
            "<div>\n"
            "<button>Click here! Click here! Click here! Click here! Click here! Click here!</button><button>Click here! Click here! Click here! Click here! Click here! Click here!</button>\n"
            "</div>\n"
            "<div>\n"
            "<button>Click here! Click here! Click here! Click here! Click here! Click here!</button>\n"
            "<button>Click here! Click here! Click here! Click here! Click here! Click here!</button>\n"
            "</div>\n"
            '<video src="brave.webm"><track kind=subtitles src=brave.en.vtt srclang=en label="English"><track kind=subtitles src=brave.en.vtt srclang=en label="English"></video>\n'
        ),
        (
            "<button>Click here! Click here! Click here! Click here! Click here! Click here!</button>\n"
            "<button>Click here! Click here! Click here! Click here! Click here! Click here!</button>\n"
            "<div>\n"
            "    <button>Click here! Click here! Click here! Click here! Click here! Click here!</button><button>Click here! Click here! Click here! Click here! Click here! Click here!</button>\n"
            "</div>\n"
            "<div>\n"
            "    <button>Click here! Click here! Click here! Click here! Click here! Click here!</button>\n"
            "    <button>Click here! Click here! Click here! Click here! Click here! Click here!</button>\n"
            "</div>\n"
            '<video src="brave.webm">\n'
            '    <track kind="subtitles" src="brave.en.vtt" srclang="en" label="English">\n'
            '    <track kind="subtitles" src="brave.en.vtt" srclang="en" label="English">\n'
            "</video>\n"
        ),
        id="display_inline_block",
    ),
    pytest.param(
        (
            '<!DOCTYPE html><HTML CLASS="no-js mY-ClAsS"><HEAD><META CHARSET="utf-8"><TITLE>My tITlE</TITLE><META NAME="description" content="My CoNtEnT"></HEAD></HTML>\n'
        ),
        (
            "<!DOCTYPE html>\n"
            '<html class="no-js mY-ClAsS">\n'
            "    <head>\n"
            '        <meta CHARSET="utf-8">\n'
            "        <title>My tITlE</title>\n"
            '        <meta NAME="description" content="My CoNtEnT">\n'
            "    </head>\n"
            "</html>\n"
        ),
        id="display_none",
    ),
    pytest.param(
        (
            "<p>\n"
            "  <img\n"
            '    src="/images/pansies.jpg"\n'
            '    alt="about fedco bottom image"\n'
            '    style="float: left;"\n'
            "  /><strong>We are a cooperative</strong>, one of the few seed companies so organized\n"
            "  in the United States. Because we do not have an individual owner or beneficiary,\n"
            "  profit is not our primary goal. Consumers own 60% of the cooperative and worker\n"
            "  members 40%. Consumer and worker members share proportionately in the cooperative&#8217;s\n"
            "  profits through our annual patronage dividends.\n"
            "</p>\n"
        ),
        (
            "<p>\n"
            '    <img src="/images/pansies.jpg"\n'
            '         alt="about fedco bottom image"\n'
            '         style="float: left" /><strong>We are a cooperative</strong>, one of the few seed companies so organized\n'
            "    in the United States. Because we do not have an individual owner or beneficiary,\n"
            "    profit is not our primary goal. Consumers own 60% of the cooperative and worker\n"
            "    members 40%. Consumer and worker members share proportionately in the cooperative’s\n"
            "    profits through our annual patronage dividends.\n"
            "</p>\n"
        ),
        id="fill",
    ),
    pytest.param(
        ("<span> 321 </span>\n\n<span> <a>321</a> </span>\n"),
        ("<span>321</span>\n<span> <a>321</a> </span>\n"),
        id="inline_leading_trailing_spaces",
    ),
    pytest.param(
        (
            "<p>Lorem ipsum dolor sit amet, consectetur adipiscing elit. Fusce cursus massa vel augue\n"
            "vestibulum facilisis in porta turpis. Ut faucibus lectus sit amet urna consectetur dignissim.\n"
            "Sam vitae neque quis ex dapibus faucibus at sed ligula. Nulla sit amet aliquet nibh.\n"
            "Vestibulum at congue mi. Suspendisse vitae odio vitae massa hendrerit mattis sed eget dui.\n"
            "Sed eu scelerisque neque. Donec <b>maximus</b> rhoncus pellentesque. Aenean purus turpis, vehicula\n"
            "euismod ante vel, ultricies eleifend dui. Class aptent taciti sociosqu ad litora torquent per\n"
            "conubia nostra, per inceptos himenaeos. Donec in ornare velit.</p>\n"
            "<p>Lorem ipsum dolor sit amet, consectetur adipiscing elit. Fusce cursus massa vel augue\n"
            "vestibulum facilisis in porta turpis. Ut faucibus lectus sit amet urna consectetur dignissim.\n"
            "Sam vitae neque quis ex dapibus faucibus at sed ligula. Nulla sit amet aliquet nibh.\n"
            "Vestibulum at congue mi. Suspendisse vitae odio vitae massa hendrerit mattis sed eget dui.\n"
            'Sed eu scelerisque neque. Donec <a href="#"><b>maximus</b></a> rhoncus pellentesque. Aenean purus turpis, vehicula\n'
            "euismod ante vel, ultricies eleifend dui. Class aptent taciti sociosqu ad litora torquent per\n"
            "conubia nostra, per inceptos himenaeos. Donec in ornare velit.</p>\n"
        ),
        (
            "<p>\n"
            "    Lorem ipsum dolor sit amet, consectetur adipiscing elit. Fusce cursus massa vel augue\n"
            "    vestibulum facilisis in porta turpis. Ut faucibus lectus sit amet urna consectetur dignissim.\n"
            "    Sam vitae neque quis ex dapibus faucibus at sed ligula. Nulla sit amet aliquet nibh.\n"
            "    Vestibulum at congue mi. Suspendisse vitae odio vitae massa hendrerit mattis sed eget dui.\n"
            "    Sed eu scelerisque neque. Donec <b>maximus</b> rhoncus pellentesque. Aenean purus turpis, vehicula\n"
            "    euismod ante vel, ultricies eleifend dui. Class aptent taciti sociosqu ad litora torquent per\n"
            "    conubia nostra, per inceptos himenaeos. Donec in ornare velit.\n"
            "</p>\n"
            "<p>\n"
            "    Lorem ipsum dolor sit amet, consectetur adipiscing elit. Fusce cursus massa vel augue\n"
            "    vestibulum facilisis in porta turpis. Ut faucibus lectus sit amet urna consectetur dignissim.\n"
            "    Sam vitae neque quis ex dapibus faucibus at sed ligula. Nulla sit amet aliquet nibh.\n"
            "    Vestibulum at congue mi. Suspendisse vitae odio vitae massa hendrerit mattis sed eget dui.\n"
            '    Sed eu scelerisque neque. Donec <a href="#"><b>maximus</b></a> rhoncus pellentesque. Aenean purus turpis, vehicula\n'
            "    euismod ante vel, ultricies eleifend dui. Class aptent taciti sociosqu ad litora torquent per\n"
            "    conubia nostra, per inceptos himenaeos. Donec in ornare velit.\n"
            "</p>\n"
        ),
        id="inline_nodes",
    ),
    pytest.param(
        (
            '    <a href="/wiki/Help:IPA/English" title="Help:IPA/English">/<span style="border-bottom:1px dotted"><span title="/ˌ/: secondary stress follows">ˌ</span\n'
            '><span title="/ɪ/: &#39;i&#39; in &#39;kit&#39;">ɪ</span\n'
            '><span title="&#39;l&#39; in &#39;lie&#39;">l</span\n'
            '><span title="/ə/: &#39;a&#39; in &#39;about&#39;">ə</span\n'
            '><span title="/ˈ/: primary stress follows">ˈ</span\n'
            '><span title="&#39;n&#39; in &#39;nigh&#39;">n</span\n'
            '><span title="/ɔɪ/: &#39;oi&#39; in &#39;choice&#39;">ɔɪ</span></span>/</a>\n'
            '<span class="word"><span class="syllable"><span class="letter vowel">i</span><span class="letter consonant">p</span></span\n'
            '><span class="syllable"><span class="letter consonant onset">s</span><span class="letter vowel">u</span><span class="letter consonant">m</span></span></span>\n'
        ),
        (
            '<a href="/wiki/Help:IPA/English" title="Help:IPA/English">/<span style="border-bottom:1px dotted"><span title="/ˌ/: secondary stress follows">ˌ</span><span title="/ɪ/: &#39;i&#39; in &#39;kit&#39;">ɪ</span><span title="&#39;l&#39; in &#39;lie&#39;">l</span><span title="/ə/: &#39;a&#39; in &#39;about&#39;">ə</span><span title="/ˈ/: primary stress follows">ˈ</span><span title="&#39;n&#39; in &#39;nigh&#39;">n</span><span title="/ɔɪ/: &#39;oi&#39; in &#39;choice&#39;">ɔɪ</span></span>/</a>\n'
            '<span class="word"><span class="syllable"><span class="letter vowel">i</span><span class="letter consonant">p</span></span><span class="syllable"><span class="letter consonant onset">s</span><span class="letter vowel">u</span><span class="letter consonant">m</span></span></span>\n'
        ),
        id="nested_inline_without_whitespace",
    ),
    pytest.param(
        (
            "<!-- normal whitespaces -->\n"
            "<span>Nihil aut odit omnis. Quam maxime est molestiae. Maxime dolorem dolores voluptas quaerat ut qui sunt vitae error.</span>\n"
            "<!-- non-breaking whitespaces -->\n"
            "<span>Nihil aut odit omnis. Quam maxime est molestiae. Maxime dolorem dolores voluptas quaerat ut qui sunt vitae error.</span>\n"
            "<!-- non-breaking narrow whitespaces -->\n"
            "<span>Prix : 32 €</span>\n"
            "    )\n"
            "\n"
            "    html_out = (\n"
            "<!-- normal whitespaces -->\n"
            "<span\n"
            "    >Nihil aut odit omnis. Quam maxime est molestiae. Maxime dolorem dolores\n"
            "    voluptas quaerat ut qui sunt vitae error.</span\n"
            ">\n"
            "<!-- non-breaking whitespaces -->\n"
            "<span\n"
            "    >Nihil aut odit omnis. Quam maxime est molestiae. Maxime dolorem dolores voluptas quaerat ut qui sunt vitae error.</span\n"
            ">\n"
            "<!-- non-breaking narrow whitespaces -->\n"
            "<span>Prix : 32 €</span>\n"
        ),
        (
            "<!-- normal whitespaces -->\n"
            "<span>Nihil aut odit omnis. Quam maxime est molestiae. Maxime dolorem dolores voluptas quaerat ut qui sunt vitae error.</span>\n"
            "<!-- non-breaking whitespaces -->\n"
            "<span>Nihil aut odit omnis. Quam maxime est molestiae. Maxime dolorem dolores voluptas quaerat ut qui sunt vitae error.</span>\n"
            "<!-- non-breaking narrow whitespaces -->\n"
            "<span>Prix : 32 €</span>\n"
            ")\n"
            "html_out = (\n"
            "<!-- normal whitespaces -->\n"
            "<span>Nihil aut odit omnis. Quam maxime est molestiae. Maxime dolorem dolores\n"
            "voluptas quaerat ut qui sunt vitae error.</span>\n"
            "<!-- non-breaking whitespaces -->\n"
            "<span>Nihil aut odit omnis. Quam maxime est molestiae. Maxime dolorem dolores voluptas quaerat ut qui sunt vitae error.</span>\n"
            "<!-- non-breaking narrow whitespaces -->\n"
            "<span>Prix : 32 €</span>\n"
        ),
        id="non_breaking_whitespace",
    ),
    pytest.param(("<div> </div>\n"), ("<div> </div>\n"), id="snippet_18"),
    pytest.param(("<div>          </div>\n"), ("<div> </div>\n"), id="snippet_19"),
    pytest.param(("<div>           </div>\n"), ("<div>  </div>\n"), id="snippet_20"),
    pytest.param(("<div>                   </div>\n"), ("<div>   </div>\n"), id="snippet_21"),
    pytest.param(
        ("<span>     </span>\n"), ("<span></span>\n"), id="issue_583_whitespace_only_span"
    ),
    pytest.param(
        ("<p><b>bold</b><span> </span><i>italic</i></p>\n"),
        ("<p><b>bold</b><span> </span><i>italic</i></p>\n"),
        id="issue_583_space_between_inline_siblings",
    ),
    pytest.param(("<span>\n</span>\n"), ("<span></span>\n"), id="issue_2343_line_break_only_span"),
    pytest.param(
        ("<div>\n    <span>\n    </span>\n</div>\n"),
        ("<div>\n    <span></span>\n</div>\n"),
        id="issue_2343_line_break_only_span_indented",
    ),
    pytest.param(
        ("<p><b>a</b><span>\n</span><i>b</i></p>\n"),
        ("<p>\n    <b>a</b><span> </span><i>b</i>\n</p>\n"),
        id="issue_2343_line_break_only_span_that_renders_a_space",
    ),
    pytest.param(
        ("<p>a<span>\n</span>b</p>\n"),
        ("<p>\n    a<span> </span>b\n</p>\n"),
        id="issue_2343_line_break_only_span_between_text",
    ),
    pytest.param(
        ("<span>\n \n</span>\n"),
        ("<span> </span>\n"),
        id="issue_2343_line_break_around_rendered_whitespace",
    ),
    pytest.param(
        ("<p>   x </p>\n"), ("<p>  x</p>\n"), id="non_collapsible_whitespace_in_a_block_is_content"
    ),
    pytest.param(
        ("   x \n"), ("  x\n"), id="non_collapsible_whitespace_at_the_file_edge_is_content"
    ),
    pytest.param(
        ("<div>     </div>\n"), ("<div></div>\n"), id="issue_583_whitespace_only_block_stays_empty"
    ),
    pytest.param(
        ("<p>a<span> x </span>b</p>\n"),
        ("<p>a<span> x </span>b</p>\n"),
        id="inline_edge_space_that_renders_is_kept",
    ),
    pytest.param(
        ("<p>x<img src=a>y</p>\n"),
        '<p>\n    x<img src="a">y\n</p>\n',
        id="no_break_between_a_replaced_element_and_the_text_it_touches",
    ),
    pytest.param(
        ("<p><img src=a><img src=b></p>\n"),
        '<p>\n    <img src="a"><img src="b">\n</p>\n',
        id="no_break_between_two_replaced_elements_that_touch",
    ),
    pytest.param(
        ("<div>123<meta attr>456</div>\n"),
        ("<div>\n    123<meta attr>456\n</div>\n"),
        id="no_break_around_a_tag_that_renders_nothing_between_text",
    ),
    pytest.param(
        ("<p>a<!-- c --><img src=x>b</p>\n"),
        '<p>\n    a<!-- c --><img src="x">b\n</p>\n',
        id="no_break_across_a_comment_between_rendered_content",
    ),
    pytest.param(
        ("<p>a<img src=x>{# c #}<img src=y>b</p>\n"),
        '<p>\n    a<img src="x">{# c #}<img src="y">b\n</p>\n',
        id="no_break_across_a_template_comment_between_rendered_content",
    ),
    pytest.param(
        ("<p>a <img src=x> b</p>\n"),
        '<p>\n    a\n    <img src="x">\n    b\n</p>\n',
        id="break_where_whitespace_already_renders_it",
    ),
    pytest.param(
        ("<div><img src=a></div>\n"),
        '<div>\n    <img src="a">\n</div>\n',
        id="break_at_a_block_edge_renders_nothing",
    ),
    pytest.param(
        ("<p>a<span>\n    x\n</span>b</p>\n"),
        ("<p>\n    a<span> x </span>b\n</p>\n"),
        id="inline_edge_line_break_that_renders_becomes_a_space",
    ),
    pytest.param(
        ("<span>a</span><span> b </span><span>c</span>\n"),
        ("<span>a</span><span> b </span><span>c</span>\n"),
        id="inline_edge_space_between_siblings_is_kept",
    ),
    pytest.param(
        ("<p>a <span> x </span> b</p>\n"),
        ("<p>a <span>x</span> b</p>\n"),
        id="inline_edge_space_the_neighbour_renders_is_dropped",
    ),
    pytest.param(
        ("<div>\n    <span>\n        x\n    </span>\n</div>\n"),
        ("<div>\n    <span>x</span>\n</div>\n"),
        id="inline_edge_line_break_that_renders_nothing_is_dropped",
    ),
    pytest.param(("<span> </span>\n"), ("<span> </span>\n"), id="snippet_22"),
    pytest.param(("<span>          </span>\n"), ("<span> </span>\n"), id="snippet_23"),
    pytest.param(("<span>           </span>\n"), ("<span>  </span>\n"), id="snippet_24"),
    pytest.param(("<span>                   </span>\n"), ("<span>   </span>\n"), id="snippet_25"),
    pytest.param(("<img/> <img/>\n"), ("<img /> <img />\n"), id="snippet_26"),
    pytest.param(("<img/>          <img/>\n"), ("<img />  \n<img />\n"), id="snippet_27"),
    pytest.param(("<img/>           <img/>\n"), ("<img />          \n<img />\n"), id="snippet_28"),
    pytest.param(
        ("<img/>                   <img/>\n"),
        ("<img />                  \n<img />\n"),
        id="snippet_29",
    ),
    pytest.param(("<i />   |   <i />\n"), ("<i />   |   <i />\n"), id="snippet_30"),
    pytest.param(
        ("<p><span>X</span>   or   <span>Y</span></p><p>X   or   Y</p>\n"),
        ("<p><span>X</span>   or   <span>Y</span></p>\n<p>X   or   Y</p>\n"),
        id="snippet_31",
    ),
    pytest.param(
        (
            "<!-- U+2005 -->\n"
            "<div>before<span> </span>afterafterafterafterafterafterafterafterafterafterafterafterafterafterafterafterafterafterafterafter</div>\n"
            "<!-- U+005F -->\n"
            "<div>before<span>_</span>afterafterafterafterafterafterafterafterafterafterafterafterafterafterafterafterafterafterafterafter</div>\n"
            "<!-- U+0020 -->\n"
            "<div>before<span> </span>afterafterafterafterafterafterafterafterafterafterafterafterafterafterafterafterafterafterafterafter</div>\n"
        ),
        (
            "<!-- U+2005 -->\n"
            "<div>before<span> </span>afterafterafterafterafterafterafterafterafterafterafterafterafterafterafterafterafterafterafterafter</div>\n"
            "<!-- U+005F -->\n"
            "<div>before<span>_</span>afterafterafterafterafterafterafterafterafterafterafterafterafterafterafterafterafterafterafterafter</div>\n"
            "<!-- U+0020 -->\n"
            "<div>before<span> </span>afterafterafterafterafterafterafterafterafterafterafterafterafterafterafterafterafterafterafterafter</div>\n"
        ),
        id="snippet_2005",
    ),
    pytest.param(
        (
            "<!-- U+2005 -->\n"
            '<script type="text/unknown" lang="unknown">\n'
            "        // comment\n"
            "          // comment\n"
            "          // comment\n"
            "          // comment\n"
            "</script>\n"
            "<!-- U+005F -->\n"
            '<script type="text/unknown" lang="unknown">\n'
            "   _    // comment\n"
            "          // comment\n"
            "          // comment\n"
            "          // comment\n"
            "</script>\n"
            "<!-- U+0020 -->\n"
            '<script type="text/unknown" lang="unknown">\n'
            "        // comment\n"
            "          // comment\n"
            "          // comment\n"
            "          // comment\n"
            "</script>\n"
        ),
        (
            "<!-- U+2005 -->\n"
            '<script type="text/unknown" lang="unknown">\n'
            "        // comment\n"
            "          // comment\n"
            "          // comment\n"
            "          // comment\n"
            "</script>\n"
            "<!-- U+005F -->\n"
            '<script type="text/unknown" lang="unknown">\n'
            "   _    // comment\n"
            "          // comment\n"
            "          // comment\n"
            "          // comment\n"
            "</script>\n"
            "<!-- U+0020 -->\n"
            '<script type="text/unknown" lang="unknown">\n'
            "        // comment\n"
            "          // comment\n"
            "          // comment\n"
            "          // comment\n"
            "</script>\n"
        ),
        id="snippet_2005_2",
    ),
    pytest.param(
        (
            "<span>123</span>\n"
            "<span>\n"
            "123</span>\n"
            "<span>123\n"
            "</span>\n"
            "<span>\n"
            "123\n"
            "</span>\n"
            "<div>123</div>\n"
            "<div>\n"
            "123</div>\n"
            "<div>123\n"
            "</div>\n"
            "<div>\n"
            "123\n"
            "</div>\n"
        ),
        (
            "<span>123</span>\n"
            "<span>123</span>\n"
            "<span>123</span>\n"
            "<span>123</span>\n"
            "<div>123</div>\n"
            "<div>123</div>\n"
            "<div>123</div>\n"
            "<div>123</div>\n"
        ),
        id="surrounding_linebreak",
    ),
    pytest.param(
        (
            "<table>\n"
            "  <thead>\n"
            "    <tr>\n"
            "      <th>A</th>\n"
            "      <th>B</th>\n"
            "      <th>C</th>\n"
            "    </tr>\n"
            "  </thead>\n"
            "</table>\n"
            "\n"
            "<table><thead><tr><th>A</th><th>B</th><th>C</th></tr></thead></table>\n"
            "\n"
            "<table> <thead> <tr> <th> A </th> <th> B </th> <th> C </th> </tr> </thead> </table>\n"
            "\n"
            "<table>\n"
            "  <thead>\n"
            "    <tr>\n"
            "    </tr>\n"
            "  </thead>\n"
            "</table>\n"
        ),
        (
            "<table>\n"
            "    <thead>\n"
            "        <tr>\n"
            "            <th>A</th>\n"
            "            <th>B</th>\n"
            "            <th>C</th>\n"
            "        </tr>\n"
            "    </thead>\n"
            "</table>\n"
            "<table>\n"
            "    <thead>\n"
            "        <tr>\n"
            "            <th>A</th>\n"
            "            <th>B</th>\n"
            "            <th>C</th>\n"
            "        </tr>\n"
            "    </thead>\n"
            "</table>\n"
            "<table>\n"
            "    <thead>\n"
            "        <tr>\n"
            "            <th>A</th>\n"
            "            <th>B</th>\n"
            "            <th>C</th>\n"
            "        </tr>\n"
            "    </thead>\n"
            "</table>\n"
            "<table>\n"
            "    <thead>\n"
            "        <tr></tr>\n"
            "    </thead>\n"
            "</table>\n"
        ),
        id="table",
    ),
    pytest.param(
        (
            "<template>\n"
            "  <template>foo</template>\n"
            "</template>\n"
            "<template>\n"
            "  <template>foooooooooooooooooooooooooooooooooooooooooooooooooooooooooooooooooo</template>\n"
            "</template>\n"
        ),
        (
            "<template>\n"
            "    <template>foo</template>\n"
            "</template>\n"
            "<template>\n"
            "    <template>foooooooooooooooooooooooooooooooooooooooooooooooooooooooooooooooooo</template>\n"
            "</template>\n"
        ),
        id="template",
    ),
]


@pytest.mark.parametrize(("source", "expected"), test_data)
def test_base(source: str, expected: str, basic_config: Config) -> None:
    output = formatter(basic_config, source)

    printer(expected, source, output)
    assert expected == output


def test_single_line_nested_html_elements_are_preserved() -> None:
    source = (
        "<ul>\n"
        '  <li><a href="test1">Test1</a></li>\n'
        '  <li><a href="test2">Test2</a></li>\n'
        '  <li><a href="test3">Test3</a></li>\n'
        "</ul>\n"
        "<p>Test <span>1</span></p>\n"
    )

    output = formatter(config_builder({"indent": 2, "profile": "jinja"}), source)

    printer(source, source, output)
    assert source == output


def test_template_block_edge_whitespace_that_renders_is_kept() -> None:
    """A template block lays out no box, so its edges run on with the text."""
    source = "<p>x{% for i in y %} {{ i }} {% endfor %}z</p>\n"
    output = formatter(config_builder({"profile": "django"}), source)

    printer(source, source, output)
    assert source == output


def test_template_block_edge_whitespace_the_neighbour_renders_is_dropped() -> None:
    source = "<p>x {% if a %} b {% endif %} y</p>\n"
    expected = "<p>x {% if a %}b{% endif %} y</p>\n"
    output = formatter(config_builder({"profile": "django"}), source)

    printer(expected, source, output)
    assert expected == output


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        pytest.param("{% if a %}{ {% endif %}\n", None, id="own_line"),
        pytest.param("<p>x {% if a %}{ {% endif %} y</p>\n", None, id="in_text"),
        pytest.param("{% with a=1 %}f() { {% endwith %}\n", None, id="after_text"),
        pytest.param("{% if a %}{ {%- endif %}\n", None, id="strip_marker"),
        pytest.param("{% if a %}{   {% endif %}\n", "{% if a %}{ {% endif %}\n", id="run"),
        pytest.param("{% if a %}{{% endif %}\n", None, id="none_authored"),
        pytest.param("{% if a %}} {% endif %}\n", "{% if a %}}{% endif %}\n", id="closing_brace"),
    ],
)
def test_brace_is_not_joined_to_the_end_tag(source: str, expected: str | None) -> None:
    """Joined to "{%", a brace makes the "{{" that opens a variable."""
    expected = source if expected is None else expected
    output = formatter(config_builder(), source)

    printer(expected, source, output)
    assert expected == output


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        pytest.param(
            "<p>\n    {% for t in tags %}<b>{{ t }}</b> {% endfor %}\n</p>\n",
            "<p>\n    {% for t in tags %}<b>{{ t }}</b> {% endfor %}\n</p>\n",
            id="end",
        ),
        pytest.param(
            "{% for t in tags %} {{ t }}{% endfor %}\n",
            "{% for t in tags %} {{ t }}{% endfor %}\n",
            id="start",
        ),
        pytest.param(
            "{% for t in tags %}  {{ t }}  {% endfor %}\n",
            "{% for t in tags %}{{ t }} {% endfor %}\n",
            id="one of two",
        ),
        pytest.param(
            "{{ a -}} {% for t in tags %} {{ t }} {% endfor %}\n",
            "{{ a -}} {% for t in tags %} {{ t }}{% endfor %}\n",
            id="the one that also renders before the loop",
        ),
        pytest.param(
            "{% for t in tags -%} {{ t }} {% endfor %}\n",
            "{% for t in tags -%}{{ t }} {% endfor %}\n",
            id="start is stripped",
        ),
        pytest.param(
            "{% for t in tags %} {{ t }} {%- endfor %}\n",
            "{% for t in tags %} {{ t }}{%- endfor %}\n",
            id="end is stripped",
        ),
        pytest.param(
            "{% for t in tags -%} {{ t }} {%- endfor %}\n",
            "{% for t in tags -%}{{ t }}{%- endfor %}\n",
            id="both are stripped",
        ),
        pytest.param(
            "{% for t in tags %}<br>{% endfor %}\n",
            "{% for t in tags %}<br>{% endfor %}\n",
            id="none",
        ),
        pytest.param(
            '{% for i in images %}<img src="{{ i }}"> {% endfor %}\n',
            '{% for i in images %}<img src="{{ i }}"> {% endfor %}\n',
            id="after a tag that gets its own line",
        ),
        pytest.param(
            '{{ a -}}\n{% for i in images %}<img src="{{ i }}">{% endfor %}\n',
            '{{ a -}}\n{% for i in images %}<img src="{{ i }}">{% endfor %}\n',
            id="none around a tag that gets its own line",
        ),
        pytest.param(
            '{%for i in images%}<img src="{{ i }}">{%endfor%}\n'
            '{% for i in images %}<img src="{{ i }}"> {% endfor %}\n'
            '{% for i in images %}<img src="{{ i }}">{% endfor %}\n',
            '{% for i in images %}<img src="{{ i }}">{% endfor %}\n'
            '{% for i in images %}<img src="{{ i }}"> {% endfor %}\n'
            '{% for i in images %}<img src="{{ i }}">{% endfor %}\n',
            id="the same loop written in different ways",
        ),
        pytest.param(
            "{% for t in tags %} {% endfor %}\n",
            "{% for t in tags %}{% endfor %}\n",
            id="blank body",
        ),
    ],
)
def test_space_between_two_runs_of_a_loop_is_kept(source: str, expected: str) -> None:
    """The body of a loop also stands beside itself."""
    output = formatter(config_builder({"profile": "jinja"}), source)

    printer(expected, source, output)
    assert expected == output
    assert expected == formatter(config_builder({"profile": "jinja"}), output)


@pytest.mark.parametrize(
    ("source", "expected", "profile"),
    [
        pytest.param(
            "{% block title %} | About{% endblock %}\n",
            "{% block title %} | About{% endblock %}\n",
            "django",
            id="block",
        ),
        pytest.param(
            "{% block name %}  b  {% endblock %}\n",
            "{% block name %} b {% endblock %}\n",
            "django",
            id="block with both",
        ),
        pytest.param(
            "{% block name %}<br>{% endblock %}\n",
            "{% block name %}<br>{% endblock %}\n",
            "django",
            id="block with none",
        ),
        pytest.param(
            "{% block separator %} {% endblock %}\n",
            "{% block separator %} {% endblock %}\n",
            "django",
            id="block with a blank body",
        ),
        pytest.param(
            "{% block content %}\n{% endblock %}\n",
            "{% block content %}{% endblock %}\n",
            "django",
            id="block with a line break",
        ),
        pytest.param(
            "{% block name %} <img> {% endblock %}\n",
            "{% block name %} <img> {% endblock %}\n",
            "django",
            id="block with a tag that gets its own line",
        ),
        pytest.param(
            "{% capture name %} b {% endcapture %}\n",
            "{% capture name %} b {% endcapture %}\n",
            "liquid",
            id="capture",
        ),
        pytest.param(
            "{% capture name %}{% endcapture %}\n",
            "{% capture name %}{% endcapture %}\n",
            "liquid",
            id="empty capture",
        ),
        pytest.param(
            "{% capture a %}{% endcapture %}\nx{% capture a %} {% endcapture %}\n"
            "{% capture a %}  {% endcapture %}\n",
            "{% capture a %}{% endcapture %}\nx{% capture a %} {% endcapture %}\n"
            "{% capture a %}  {% endcapture %}\n",
            "liquid",
            id="capture of spaces",
        ),
        pytest.param(
            "{% if a %}\n{% capture newline %}\n{% endcapture %}\n{% endif %}\n",
            "{% if a %}\n    {% capture newline %}\n{% endcapture %}\n{% endif %}\n",
            "liquid",
            id="capture of a line break",
        ),
        pytest.param(
            "{% capture name %}\n\u00a0\n{% endcapture %}\n",
            "{% capture name %}\n\u00a0\n{% endcapture %}\n",
            "liquid",
            id="capture of a no-break space",
        ),
        pytest.param(
            "{% component card() %} b {% endcomponent %}\n",
            "{% component card() %} b {% endcomponent %}\n",
            "tera",
            id="component",
        ),
    ],
)
def test_edge_whitespace_of_a_block_that_renders_elsewhere_is_kept(
    source: str, expected: str, profile: str
) -> None:
    """A parent template can put the body of a block right after a word."""
    output = formatter(config_builder({"profile": profile}), source)

    printer(expected, source, output)
    assert expected == output


@pytest.mark.parametrize("separator", ["\u2028", "\u2029", "\u0085", "\x0b", "\x0c"])
def test_non_line_ending_separators_are_content(separator: str) -> None:
    source = f'<script>var x = "a{separator}b";</script>\n'
    output = formatter(config_builder(), source)

    printer(source, source, output)
    assert source == output


@pytest.mark.parametrize("separator", ["\u2028", "\u2029", "\u0085", "\x0b", "\x0c"])
@pytest.mark.parametrize(
    "template",
    [
        '<a title="a{}b">x</a>\n',
        "<a title=\"{{{{ x ~ 'a{}b' }}}}\">x</a>\n",
        '<style>\n    a {{\n        content: "a{}b"\n    }}\n</style>\n',
    ],
)
def test_non_line_ending_separators_in_quotes_are_content(template: str, separator: str) -> None:
    source = template.format(separator)
    output = formatter(config_builder({"profile": "jinja", "format_css": True}), source)

    printer(source, source, output)
    assert source == output


@pytest.mark.parametrize("separator", ["\u0085", "\x0b", "\x0c"])
def test_non_line_ending_separators_do_not_break_a_formatted_script(separator: str) -> None:
    source = f'<script>x="a{separator}b";y=1</script>\n'
    expected = f'<script>\n    x = "a{separator}b";\n    y = 1\n</script>\n'
    output = formatter(config_builder({"format_js": True}), source)

    printer(expected, source, output)
    assert expected == output


@pytest.mark.parametrize(
    "source",
    [
        '<script>x="a{}b";y=1</script>\n',
        "<script>var r ={}/ab+c/.test(s);</script>\n",
        '<script type="application/json">{{"a":"x{}y"}}</script>\n',
        "<a onclick=\"f('a{}b');g()\">x</a>\n",
    ],
)
@pytest.mark.parametrize("separator", ["\u2028", "\u2029"])
def test_script_with_a_unicode_line_break_is_left_as_written(source: str, separator: str) -> None:
    source = source.format(separator)
    config = config_builder({
        "format_js": True,
        "format_attribute_js_json": True,
        "format_attribute_js_json_pattern": "^onclick$",
        "max_attribute_length": 0,
    })
    output = formatter(config, source)

    printer(source, source, output)
    assert source == output


@pytest.mark.parametrize("space", ["\u00a0", "\u2028", "\u3000"])
@pytest.mark.parametrize(
    ("template", "options"),
    [
        ('<a title="a{}\n{}b">x</a>\n', {}),
        ('<a class="{}a\n          b{}">x</a>\n', {"preserve_class_newlines": True}),
        ('<a style="{}a: b;\n          c: d{}">x</a>\n', {"max_attribute_length": 5}),
    ],
)
def test_space_that_html_does_not_collapse_is_kept_in_attributes(
    template: str, options: dict[str, object], space: str
) -> None:
    source = template.format(space, space)
    output = formatter(config_builder(options), source)

    printer(source, source, output)
    assert source == output


def test_crlf_line_endings_are_kept() -> None:
    source = "<div>\r\n<p>x</p>\r\n</div>\r\n"
    expected = "<div>\r\n    <p>x</p>\r\n</div>\r\n"
    output = formatter(config_builder(), source)

    printer(expected, source, output)
    assert expected == output


def test_lone_carriage_returns_are_line_endings() -> None:
    source = "<div>\r<p>x</p>\r</div>\r"
    expected = "<div>\n    <p>x</p>\n</div>\n"
    output = formatter(config_builder(), source)

    printer(expected, source, output)
    assert expected == output


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        pytest.param("\ufeff<div>\n    <p>x</p>\n</div>\n", None, id="formatted_block"),
        pytest.param(
            "\ufeff<div><p>x</p></div>\n", "\ufeff<div>\n    <p>x</p>\n</div>\n", id="block"
        ),
        pytest.param("\ufeff<p>x</p>\n", None, id="paragraph"),
        pytest.param("\ufeffhello <div>x</div>\n", "\ufeffhello\n<div>x</div>\n", id="text"),
        pytest.param(
            "\ufeff<div>\r\n<p>x</p>\r\n</div>\r\n",
            "\ufeff<div>\r\n    <p>x</p>\r\n</div>\r\n",
            id="crlf",
        ),
        pytest.param("\ufeff", None, id="only_a_byte_order_mark"),
        pytest.param(
            "\ufeff" * 2000 + "<p>x</p>\n",
            "\ufeff" * 2000 + "\n<p>x</p>\n",
            id="only_the_first_is_a_mark",
        ),
    ],
)
def test_byte_order_mark_is_not_content(source: str, expected: str | None) -> None:
    expected = source if expected is None else expected
    output = formatter(config_builder(), source)

    printer(expected, source, output)
    assert expected == output
