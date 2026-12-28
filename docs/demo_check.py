"""Run the demo on a template with each profile and with every formatter.

demo-lock.mjs runs this in a Pyodide that loads what the site serves, as the
browser does, so a module these runs need fails the build and not the demo if
it's left out or raises once minified. The output isn't compared with
anything.
"""

from __future__ import annotations

import json
from pathlib import Path

import yaml
from demo_worker import run

import djlint
from djlint.settings import _PROFILES  # noqa: PLC2701

TEMPLATE = """---
title: demo
---
<!DOCTYPE html>
<html lang="en">
<head><meta charset="utf-8"><title>{{ title }}</title>
<style>body{margin:0;color:red}</style>
<script>var a={b:1,c:[1,2]};function f(){return a}</script></head>
<body class="{% if x %}a{% endif %}" data-x='{"a": 1, "b": 2}' onclick="f({a: 1, b: 2})">
{% load static %}{% block content %}{# note #}<!-- note --><p>&nbsp;&copy;{{ a|upper }}</p>
{% endblock %}{{#if b}}<br>{{/if}}{{ if .c }}<img src="a.png">{{ end }}
</body></html>
"""
RULES = yaml.safe_load(Path(djlint.__file__).with_name("rules.yaml").read_text(encoding="utf-8"))
EVERYTHING = {
    "close_void_tags": True,
    "custom_blocks": "toc",
    "form_method_case": "uppercase",
    "format_attribute_js_json": True,
    "format_attribute_template_tags": True,
    "format_css": True,
    "format_js": True,
    "ignore": "H000",
    "include": ",".join(rule["name"] for entry in RULES for rule in entry.values()),
    "max_line_length": 40,
    "name_endblocks": True,
    "preserve_blank_lines": True,
    "quote_style": "single",
    "sort_attributes": True,
    "sort_load_tags": True,
}

# close_void_tags turns H018 off, so that rule gets a run without it.
RUNS = (EVERYTHING, {"include": "H018"}, *({"profile": name} for name in sorted(_PROFILES)))

for options in RUNS:
    run(TEMPLATE, json.dumps(options))
