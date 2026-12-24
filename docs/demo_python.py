"""Make the Python the online demo downloads smaller.

demo-lock.mjs runs this in Pyodide, with npm/minify_python.py beside it. It
packs djLint and the packages it depends on into one archive with their
modules minified, and, with them installed, cuts Pyodide's standard library
down to what the demo can import and minifies that too.

The demo runs none of its users' code, so the library keeps:

- the modules Pyodide has loaded once it starts, and all of `pyodide` and
  `_pyodide`;
- what demo_worker.py, the module the demo runs djLint with, imports, and
  djLint's rules, which it imports by the names in rules.yaml;
- every module these import, imports inside functions included, as
  modulefinder finds them, but for the ones in `_UNREACHABLE`;
- the codecs any of these can look up by a name written in its code or in an
  encoding declaration, and the module sysconfig looks up by a name it builds.

Both archives are written stored, not deflated: the site sends them
brotli-compressed, which does better across the whole archive than deflate
does file by file.
"""

from __future__ import annotations

import base64
import csv
import hashlib
import io
import modulefinder
import re
import sys
import sysconfig
import zipfile
from encodings import normalize_encoding
from encodings.aliases import aliases
from pathlib import Path, PurePosixPath
from typing import TYPE_CHECKING

from minify_python import minify

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator
    from types import CodeType
    from typing import Final

# What the modules the demo loads refer to but never run in a web worker: the
# interactive help, console and debugger, test frameworks, other processes and
# interpreters, network clients and servers, and what only runs on Windows.
_UNREACHABLE: Final = (
    "_pyrepl",
    "asyncio.windows_events",
    "asyncio.windows_utils",
    "concurrent.futures.interpreter",
    "concurrent.futures.process",
    "concurrent.interpreters",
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


def _record(record: bytes, files: dict[str, bytes], changed: dict[str, bytes]) -> bytes:
    rows = [row for row in csv.reader(io.StringIO(record.decode())) if row[0] in files]
    for row in rows:
        data = changed.get(row[0])
        if data is not None:
            digest = base64.urlsafe_b64encode(hashlib.sha256(data).digest()).rstrip(b"=")
            row[1:] = [f"sha256={digest.decode()}", str(len(data))]
    out = io.StringIO()
    csv.writer(out, lineterminator="\n").writerows(rows)
    return out.getvalue().encode()


def bundle(wheels: Iterable[str], worker: str, out: str) -> None:
    """Pack the files of the wheels and the worker's module into one archive, minified.

    The demo unpacks it into site-packages, as installing each wheel would.
    The test suites some of them ship stay out, and a file that more than one
    wheel ships goes in once (cssbeautifier ships all of jsbeautifier). Each
    wheel's RECORD lists what's left, with the new hashes and sizes.
    """
    packed: dict[str, bytes] = {}
    with zipfile.ZipFile(out, "w") as archive:
        for path in wheels:
            with zipfile.ZipFile(path) as wheel:
                entries = [
                    entry
                    for entry in wheel.infolist()
                    if "tests" not in PurePosixPath(entry.filename).parent.parts
                ]
                files = {entry.filename: wheel.read(entry) for entry in entries}
            changed = {name: minify(data) for name, data in files.items() if name.endswith(".py")}
            records = [name for name in files if name.endswith(".dist-info/RECORD")]
            if len(records) != 1:
                msg = f"{path} has {len(records)} RECORD files"
                raise ValueError(msg)
            files |= changed
            files[records[0]] = _record(files[records[0]], files, changed)
            for entry in entries:
                data = files[entry.filename]
                if entry.filename in packed:
                    if packed[entry.filename] != data:
                        msg = f"{path} and an earlier wheel ship different {entry.filename}"
                        raise ValueError(msg)
                    continue
                packed[entry.filename] = data
                archive.writestr(entry, data, zipfile.ZIP_STORED)
        name = PurePosixPath(worker).name
        if name in packed:
            msg = f"a wheel ships {name}"
            raise ValueError(msg)
        # A ZipInfo of its own, so the archive doesn't carry the time it was built.
        archive.writestr(zipfile.ZipInfo(name), minify(Path(worker).read_bytes()))


def add_patterns(out: str) -> str:
    """Add the patterns djLint has compiled here to the archive of the wheels.

    Compiling them takes half the time djLint needs to start in the demo.
    regex puts some of what it compiles to in another order each time, so
    the same patterns give another archive in every build.

    Returns:
        A hash of the archive that depends on which patterns it has, but not
        on that order.
    """
    from djlint.patterns import _FILE, _load, save_patterns  # noqa: PLC0415, PLC2701

    # Pyodide turns it on, and djLint then saves nothing.
    sys.dont_write_bytecode = False
    save_patterns()
    digest = hashlib.sha256(Path(out).read_bytes())
    digest.update(repr(sorted(_load())).encode())
    with zipfile.ZipFile(out, "a") as archive:
        name = f"djlint/__pycache__/{_FILE.name}"
        archive.writestr(zipfile.ZipInfo(name), _FILE.read_bytes())
    return digest.hexdigest()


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


def trim(boot: Iterable[str], worker: str, out: str) -> list[str]:
    """Write the part of the standard library the demo can import, minified, to `out`.

    `boot` names the modules Pyodide has loaded once it starts, and `worker`
    is the module the demo runs djLint with.

    Returns:
        The modules it keeps.
    """
    stdlib = next(path for path in sys.path if path.endswith(".zip"))
    extracted = "/tmp/stdlib"  # noqa: S108
    with zipfile.ZipFile(stdlib) as archive:
        archive.extractall(extracted)
        entries = archive.infolist()
    modules = {_module(PurePosixPath(e.filename)) for e in entries if e.filename.endswith(".py")}
    roots = set(boot) & modules
    roots.update(
        module
        for module in modules
        if module.split(".")[0] in {"pyodide", "_pyodide"} or module.startswith("_sysconfigdata")
    )

    finder = modulefinder.ModuleFinder(
        [extracted, sysconfig.get_path("purelib")], excludes=list(_UNREACHABLE)
    )
    finder.run_script(worker)
    finder.import_hook("djlint.rules", fromlist=["*"])
    while new := roots - finder.modules.keys():
        for name in sorted(new):
            finder.import_hook(name)
        roots |= _codecs(_encoding_names(finder)) & modules

    kept = finder.modules.keys() & modules
    packages = {name for name in kept if getattr(finder.modules[name], "__path__", None)}
    with zipfile.ZipFile(stdlib) as archive, zipfile.ZipFile(out, "w") as trimmed:
        for entry in entries:
            path = PurePosixPath(entry.filename)
            if entry.filename.endswith(".py"):
                if _module(path) in kept:
                    trimmed.writestr(entry, minify(archive.read(entry)), zipfile.ZIP_STORED)
            elif entry.is_dir() and _module(path) in packages:
                trimmed.writestr(entry, b"", zipfile.ZIP_STORED)
            elif path.parent.name and _module(path.parent) in packages:
                # A data file of a package.
                trimmed.writestr(entry, archive.read(entry), zipfile.ZIP_STORED)
    return sorted(kept)
