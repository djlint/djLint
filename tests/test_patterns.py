"""Test that djLint compiles its patterns right, and saves them for the next run.

uv run pytest tests/test_patterns.py
"""

from __future__ import annotations

import marshal
import os
import shutil
import subprocess
import sys
from binascii import crc32
from importlib.metadata import files
from pathlib import Path
from typing import TYPE_CHECKING

import pytest
import regex as re

import djlint
from djlint import helpers, patterns

if TYPE_CHECKING:
    from typing import Any, Final


def _regex_accepts_cache_pattern() -> bool:
    try:
        re.compile(r"", cache_pattern=False)
    except (TypeError, ValueError):
        return False
    return True


_SOURCE_ROOT: Final = Path("src/djlint")
_SHIM_FILE: Final = _SOURCE_ROOT / "patterns.py"
_PATTERNS: Final = (
    (r"a(b)c", 0),
    (r"a(b)c", re.I),
    (r"a (b) c  # a comment the x flag drops", helpers.RE_FLAGS_IX),
    (r"^a.c$", helpers.RE_FLAGS_IMSX),
)


@pytest.mark.parametrize(("pattern", "flags"), _PATTERNS)
def test_compile_pattern_compiles_what_regex_compile_would(pattern: str, flags: int) -> None:
    compiled = patterns.compile_pattern.__wrapped__(pattern, flags)
    expected = re.compile(pattern, flags)

    assert compiled.pattern == expected.pattern
    assert compiled.flags == expected.flags


@pytest.mark.parametrize(("pattern", "flags"), _PATTERNS)
def test_compile_pattern_compiles_the_same_on_an_older_regex(
    pattern: str, flags: int, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A regex without ``cache_pattern`` gets the same pattern, cached."""
    monkeypatch.setattr(patterns, "_CACHE_PATTERN_SUPPORTED", False)

    compiled = patterns.compile_pattern.__wrapped__(pattern, flags)
    expected = re.compile(pattern, flags)

    assert compiled.pattern == expected.pattern
    assert compiled.flags == expected.flags


@pytest.mark.skipif(
    not _regex_accepts_cache_pattern(), reason="the installed regex predates cache_pattern"
)
def test_compile_pattern_leaves_the_regex_cache_alone() -> None:
    """What the shim is for, when the installed regex can do it."""
    assert re.compile(r"cached\b") is re.compile(r"cached\b")
    assert patterns.compile_pattern(r"uncached\b") is not re.compile(r"uncached\b")


def test_only_the_shim_names_cache_pattern() -> None:
    """Everything else compiles through it, so an old regex still runs."""
    assert [
        str(path)
        for path in sorted(_SOURCE_ROOT.rglob("*.py"))
        if path != _SHIM_FILE and "cache_pattern" in path.read_text(encoding="utf-8")
    ] == []


_TEMPLATE: Final = "<div><p class='a'>{% if a %}{{ b }}{% endif %}</p>\n<img></div>\n"


@pytest.fixture
def package(tmp_path: Path) -> Path:
    """A copy of djLint, so that what a run saves is this test's own."""
    copy = tmp_path / "djlint"
    shutil.copytree(
        Path(djlint.__file__).parent, copy, ignore=shutil.ignore_patterns("__pycache__")
    )
    # A compiled djLint has its code in a library beside the package, and takes
    # its modules to be where that is.
    for file in files("djlint") or ():
        if "__mypyc" in file.name:
            shutil.copy(str(file.locate()), tmp_path)
    return copy


def _with_checksum(content: tuple[Any, ...]) -> bytes:
    data = marshal.dumps(content)
    return crc32(data).to_bytes(4, "little") + data


def _saved_file(package: Path) -> Path:
    return package / "__pycache__" / f"patterns.{sys.implementation.cache_tag}.bin"


def _run(
    package: Path, *python_options: str, seed: int = 0, program: tuple[str, ...] = ("-m", "djlint")
) -> tuple[int, str]:
    env = {
        name: value
        for name, value in os.environ.items()
        if name not in {"GITHUB_ACTIONS", "PYTHONDONTWRITEBYTECODE", "PYTHONPYCACHEPREFIX"}
    }
    env |= {"PYTHONPATH": str(package.parent), "PYTHONHASHSEED": str(seed), "PYTHONUTF8": "1"}
    result = subprocess.run(  # noqa: S603
        [sys.executable, *python_options, *program, "--lint", "--check", "-"],
        input=_TEMPLATE,
        capture_output=True,
        check=False,
        cwd=package.parent,
        encoding="utf-8",
        env=env,
    )
    assert "Traceback" not in result.stderr
    return result.returncode, result.stdout


# djLint, failing on the first pattern it would compile.
_COMPILES_NOTHING: Final = """
import runpy
from unittest.mock import patch

from djlint import patterns

with patch.object(patterns.re, "compile", side_effect=AssertionError):
    runpy.run_module("djlint", run_name="__main__")
"""


def test_the_next_run_compiles_nothing(package: Path) -> None:
    first = _run(package, seed=1)
    saved = _saved_file(package).read_bytes()
    assert saved

    # A set has another order under another seed, and a pattern made of one
    # would be compiled and saved again.
    assert _run(package, seed=2, program=("-c", _COMPILES_NOTHING)) == first
    assert _saved_file(package).read_bytes() == saved
    assert [path.name for path in _saved_file(package).parent.glob("patterns.*.bin*")] == [
        _saved_file(package).name
    ]


def test_a_saved_pattern_is_the_compiled_one(package: Path) -> None:
    _run(package)
    _, saved = marshal.loads(_saved_file(package).read_bytes()[4:])  # noqa: S302
    assert saved
    for (pattern, flags), arguments in saved.items():
        restored = patterns._restore(*arguments)  # noqa: SLF001
        compiled = re.compile(pattern, flags)
        assert (restored.pattern, restored.flags) == (compiled.pattern, compiled.flags)
        assert restored.groupindex == compiled.groupindex
        assert [match.span() for match in restored.finditer(_TEMPLATE)] == [
            match.span() for match in compiled.finditer(_TEMPLATE)
        ]


@pytest.mark.parametrize(
    "content",
    [
        b"",
        b"not marshal",
        bytes(4),
        _with_checksum((("another regex", 0, sys.byteorder), {("a", 0): ("b",)})),
    ],
    ids=("empty", "garbage", "zeros", "another regex"),
)
def test_a_file_that_cannot_be_used_is_replaced(package: Path, content: bytes) -> None:
    first = _run(package)
    saved = _saved_file(package).read_bytes()

    _saved_file(package).write_bytes(content)

    assert _run(package) == first
    assert len(_saved_file(package).read_bytes()) == len(saved)


@pytest.mark.parametrize("where", [0.1, 0.5, 0.9])
def test_a_damaged_file_is_replaced(package: Path, where: float) -> None:
    first = _run(package)
    saved = _saved_file(package).read_bytes()

    start = int(len(saved) * where)
    _saved_file(package).write_bytes(saved[:start] + bytes(64) + saved[start + 64 :])
    assert _run(package) == first
    assert len(_saved_file(package).read_bytes()) == len(saved)

    _saved_file(package).write_bytes(saved[:start])
    assert _run(package) == first
    assert len(_saved_file(package).read_bytes()) == len(saved)


def test_runs_where_nothing_can_be_saved(package: Path) -> None:
    first = _run(package, "-B")
    assert not _saved_file(package).exists()

    shutil.rmtree(package / "__pycache__", ignore_errors=True)
    (package / "__pycache__").write_text("in the way", encoding="utf-8")
    assert _run(package) == first
