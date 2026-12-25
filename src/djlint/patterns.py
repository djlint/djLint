"""Compile regular expressions, and keep the compiled ones between runs.

regex compiles a pattern in Python, which on a small template takes longer than
everything else djLint does. What it compiles to can be saved, as pickling a
pattern does, and a pattern made from that is ready almost at once.
"""

from __future__ import annotations

import contextlib
import copyreg
import marshal
import os
import sys
from binascii import crc32
from functools import lru_cache
from pathlib import Path
from typing import TYPE_CHECKING
from weakref import WeakValueDictionary

import regex as re

if TYPE_CHECKING:
    from collections.abc import Callable
    from typing import Any, Final


def _supports_cache_pattern() -> bool:
    r"""Whether the installed ``regex`` accepts ``compile(cache_pattern=...)``.

    The parameter landed in regex 2022.6.2. Before that, ``compile`` read an
    unrecognized keyword as a named list for ``\L<name>`` and raised
    ``ValueError`` for the ones no pattern asked for.
    """
    try:
        re.compile(r"", cache_pattern=False)
    except (TypeError, ValueError):
        return False
    return True


_CACHE_PATTERN_SUPPORTED: Final = _supports_cache_pattern()
# How regex pickles a pattern: the function that makes it again, and what from.
_reduce: Final[Any] = copyreg.dispatch_table[re.Pattern]
_restore: Final[Callable[..., re.Pattern[str]]] = _reduce(re.compile(r""))[0]

# Python keeps its own compiled code there, under the same tag, so whoever can
# change the file can change djLint itself.
_FILE: Final = (
    Path(__file__).parent / "__pycache__" / f"patterns.{sys.implementation.cache_tag}.bin"
)
# What another regex compiled may not run on this one.
_MADE_BY: Final = (re.__version__, int(re.DEFAULT_VERSION), sys.byteorder)
# A run needs around 300. Settings that keep changing add to them.
_MAX_SAVED: Final = 2000
_CHECKSUM_SIZE: Final = 4


def _checksum(data: bytes) -> bytes:
    return crc32(data).to_bytes(_CHECKSUM_SIZE, "little")


def _load() -> dict[tuple[str, int], tuple[Any, ...]]:
    try:
        content = _FILE.read_bytes()
    except OSError:
        return {}
    # regex trusts what it makes a pattern from, and a damaged one can crash Python.
    checksum, data = content[:_CHECKSUM_SIZE], content[_CHECKSUM_SIZE:]
    if checksum != _checksum(data):
        return {}
    try:
        made_by, patterns = marshal.loads(data)  # noqa: S302
    except (EOFError, TypeError, ValueError):
        return {}
    return patterns if made_by == _MADE_BY else {}


_saved: Final = _load()
_unsaved: Final[WeakValueDictionary[tuple[str, int], re.Pattern[str]]] = WeakValueDictionary()


# Room for the patterns of the modules, which nothing asks for twice, and for
# those that a few configurations put together.
@lru_cache(maxsize=1024)
def compile_pattern(pattern: str, flags: int = 0, /) -> re.Pattern[str]:
    """Compile a pattern once per process, or make it from what a run before saved.

    Every Config asks for its patterns again, and the language server builds one
    on every change. This cache holds them instead of regex's, which on a regex
    too old for ``cache_pattern`` holds them too.

    A pattern is found again only if the next run asks for the same text, so one
    joined from a set is joined in sorted order. One made from the template, such
    as with a marker put into it, is for ``regex.sub`` and the like: no other run
    asks for it, and here it would only fill the file.
    """
    # A regex flag hashes by its name, so it finds nothing among the saved.
    key = (pattern, int(flags))
    if saved := _saved.pop(key, None):
        return _restore(*saved)
    compiled: re.Pattern[str]
    if _CACHE_PATTERN_SUPPORTED:
        compiled = re.compile(pattern, flags, cache_pattern=False)
    else:
        compiled = re.compile(pattern, flags)
    _unsaved[key] = compiled
    return compiled


def save_patterns() -> None:
    """Keep what this run compiled for the next one, where Python may write."""
    if not _unsaved or sys.dont_write_bytecode or sys.pycache_prefix:
        return
    # Another process may have saved some since, and the ones made from what was
    # loaded are gone from it.
    patterns = _load()
    unsaved = {key: _reduce(pattern)[1] for key, pattern in list(_unsaved.items())[:_MAX_SAVED]}
    # Even if the write below fails: the language server would try again, and
    # fail again, after every message.
    _unsaved.clear()
    if len(patterns) + len(unsaved) > _MAX_SAVED:
        patterns.clear()
    patterns.update(unsaved)
    # Replacing the file at once keeps another process from reading half of it.
    temporary = _FILE.with_name(f"{_FILE.name}.{os.urandom(8).hex()}")
    # ValueError: a regex may compile to something that can't be saved.
    with contextlib.suppress(OSError, ValueError):
        data = marshal.dumps((_MADE_BY, patterns))
        try:
            _FILE.parent.mkdir(exist_ok=True)
            temporary.write_bytes(_checksum(data) + data)
            temporary.replace(_FILE)
        except OSError:
            temporary.unlink(missing_ok=True)
            raise
