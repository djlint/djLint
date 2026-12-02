"""Cut Pyodide's standard library down to what the online demo can import.

demo-lock.mjs runs this in Pyodide, with djLint and its dependencies
installed. The demo runs none of its users' code, so the library keeps:

- the modules Pyodide has loaded once it starts, and all of `pyodide` and
  `_pyodide`;
- djlint.api, which the demo runs djLint with, and importlib.metadata, which
  it reads djLint's version with;
- every module these import, imports inside functions included, as
  modulefinder finds them, but for the ones in `_UNREACHABLE`;
- the codecs any of these can look up by a name written in its code or in an
  encoding declaration, and the module sysconfig looks up by a name it builds.
"""

from __future__ import annotations

import modulefinder
import re
import sys
import sysconfig
import zipfile
from encodings import normalize_encoding
from encodings.aliases import aliases
from pathlib import Path, PurePosixPath
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator
    from types import CodeType
    from typing import Final

# What the modules the demo loads refer to but never run in a web worker: the
# interactive help, console and debugger, test frameworks, other processes,
# and network clients and servers.
_UNREACHABLE: Final = (
    "_pyrepl",
    "concurrent.futures.process",
    "doctest",
    "ftplib",
    "http.client",
    "http.server",
    "multiprocessing",
    "pdb",
    "pydoc",
    "unittest",
    "urllib.request",
    "xmlrpc",
)
# Tables of encoding names that look none of them up.
_NAME_TABLES: Final = frozenset({"encodings.aliases", "locale"})
# An encoding declaration, as PEP 263 defines it.
_CODING: Final = re.compile(rb"^[ \t\f]*#.*?coding[:=][ \t]*([-\w.]+)", re.MULTILINE)


def _module(path: PurePosixPath) -> str:
    parts = path.with_suffix("").parts
    return ".".join(parts[:-1] if parts[-1] == "__init__" else parts)


def _strings(code: CodeType) -> Iterator[str]:
    for const in code.co_consts:
        if isinstance(const, str):
            yield const
        elif hasattr(const, "co_consts"):
            yield from _strings(const)


def _codecs(names: Iterable[str]) -> set[str]:
    """Name the encodings modules that `codecs.lookup` of the names imports."""
    found: set[str] = set()
    for name in names:
        normalized = normalize_encoding(name.lower())
        alias = aliases.get(normalized) or aliases.get(normalized.replace(".", "_"))
        found.update(f"encodings.{module}" for module in (alias, normalized) if module)
    return found


def _encoding_names(finder: modulefinder.ModuleFinder) -> set[str]:
    names: set[str] = set()
    for name, module in finder.modules.items():
        # Typeshed leaves out the attributes modulefinder gives a module.
        code: CodeType | None = getattr(module, "__code__", None)
        path: str | None = getattr(module, "__file__", None)
        if code and name not in _NAME_TABLES:
            names.update(_strings(code))
        if path and path.endswith(".py"):
            with Path(path).open("rb") as file:
                head = file.readline() + file.readline()
            names.update(cookie.decode() for cookie in _CODING.findall(head))
    return names


def trim(boot: Iterable[str], out: str) -> list[str]:
    """Write the part of the standard library the demo can import to `out`.

    `boot` names the modules Pyodide has loaded once it starts.

    Returns:
        The modules it keeps.
    """
    stdlib = next(path for path in sys.path if path.endswith(".zip"))
    extracted = "/tmp/stdlib"  # noqa: S108
    with zipfile.ZipFile(stdlib) as archive:
        archive.extractall(extracted)
        entries = archive.infolist()
    modules = {_module(PurePosixPath(e.filename)) for e in entries if e.filename.endswith(".py")}
    roots = (set(boot) & modules) | {"djlint.api", "importlib.metadata"}
    roots.update(
        module
        for module in modules
        if module.split(".")[0] in {"pyodide", "_pyodide"} or module.startswith("_sysconfigdata")
    )

    finder = modulefinder.ModuleFinder(
        [extracted, sysconfig.get_path("purelib")], excludes=list(_UNREACHABLE)
    )
    while new := roots - finder.modules.keys():
        for name in sorted(new):
            finder.import_hook(name)
        roots |= _codecs(_encoding_names(finder)) & modules

    kept = finder.modules.keys() & modules
    packages = {name for name in kept if getattr(finder.modules[name], "__path__", None)}
    with (
        zipfile.ZipFile(stdlib) as archive,
        zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as trimmed,
    ):
        for entry in entries:
            path = PurePosixPath(entry.filename)
            if entry.filename.endswith(".py"):
                keep = _module(path) in kept
            elif entry.is_dir():
                keep = _module(path) in packages
            else:
                # A data file of a package.
                keep = bool(path.parent.name) and _module(path.parent) in packages
            if keep:
                trimmed.writestr(entry, archive.read(entry), compresslevel=9)
    return sorted(kept)
