"""Test that the published json schema still describes djLint's options.

uv run pytest tests/test_schema.py
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import TYPE_CHECKING

from djlint.settings import _FORM_METHOD_CASES, _PROFILES, _QUOTE_STYLES  # noqa: PLC2701

if TYPE_CHECKING:
    from typing import Any

_SCHEMA = Path("docs/public/schema/djlint.json")
_CONFIGURATION_DATA = Path("docs/src/data/configuration.json")
_SETTINGS = Path("src/djlint/settings.py")
_CONFIG_KEY_PATTERN = re.compile(
    r"""(?:djlint_settings\.get|setting_bool|setting_int)\(\s*["']([\w-]+)["']"""
)


def _schema() -> dict[str, Any]:
    schema: dict[str, Any] = json.loads(_SCHEMA.read_text(encoding="utf-8"))
    return schema


def _configured_keys() -> set[str]:
    """Every key djLint reads out of a configuration file."""
    return set(_CONFIG_KEY_PATTERN.findall(_SETTINGS.read_text(encoding="utf-8")))


def test_the_schema_covers_every_configuration_option() -> None:
    """An option missing here is one an editor calls a mistake."""
    keys = _configured_keys()

    assert keys
    assert set(_schema()["properties"]) - {"$schema"} == keys


def test_every_schema_property_says_what_it_does() -> None:
    assert [
        name for name, entry in _schema()["properties"].items() if not entry.get("description")
    ] == []


def test_the_schema_turns_away_what_djlint_would() -> None:
    assert _schema()["additionalProperties"] is False


def test_the_schema_passes_any_option_to_the_beautifiers() -> None:
    """Strict validators, such as tombi's, read a missing one as false."""
    definitions = _schema()["definitions"]

    assert definitions["css-beautify"]["additionalProperties"] is True
    assert definitions["js-beautify"]["additionalProperties"] is True


def test_the_schema_offers_the_values_djlint_accepts() -> None:
    """The schema and djLint agree on what a value may be.

    A value missing here is one an editor calls a mistake; one too many is
    a value it offers that djLint then refuses.
    """
    properties = _schema()["properties"]

    assert properties["profile"]["enum"] == sorted(_PROFILES)
    assert sorted(properties["form_method_case"]["enum"]) == sorted(_FORM_METHOD_CASES)
    assert properties["quote_style"]["enum"] == sorted(_QUOTE_STYLES)


def test_the_schema_accepts_lists_where_djlint_does() -> None:
    """An option djLint joins from a list may be written as one."""
    keys = set(
        re.findall(
            r"""(?:_as_comma_separated\(|build_exclude\(\s*\w+ or)\s*djlint_settings\.get\(\s*["']([\w-]+)["']""",
            _SETTINGS.read_text(encoding="utf-8"),
        )
    )
    list_ref = "#/definitions/comma-separated-list"

    assert keys
    assert {
        name for name, entry in _schema()["properties"].items() if entry.get("$ref") == list_ref
    } == keys


def test_the_schema_describes_options_as_the_docs_do() -> None:
    """Editors show these descriptions on hover, so they say what the docs say."""
    docs = {
        option["name"]: option["description"]["en"]
        for option in json.loads(_CONFIGURATION_DATA.read_text(encoding="utf-8"))
    }

    # The schema spells per-file-ignores with hyphens, as the config file does.
    schema = {
        name.replace("-", "_"): entry.get("description")
        for name, entry in _schema()["properties"].items()
    }

    assert [name for name, text in docs.items() if name in schema and schema[name] != text] == []
