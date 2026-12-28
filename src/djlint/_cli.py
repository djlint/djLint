"""The command line: `djlint` and `python -m djlint`."""

from __future__ import annotations

import contextlib
import errno
import io
import os
import sys
from functools import partial, wraps
from pathlib import Path
from typing import TYPE_CHECKING, final

import click
from click import echo, style

if sys.version_info >= (3, 13):  # pragma: >=3.13 cover
    from os import process_cpu_count
else:  # pragma: <3.13 cover
    from os import cpu_count as process_cpu_count

if sys.version_info >= (3, 12):  # pragma: >=3.12 cover
    from typing import override
else:  # pragma: <3.12 cover
    from typing_extensions import override

if TYPE_CHECKING:
    from collections.abc import Callable
    from typing import Any, Final, TextIO

    from djlint.settings import Config
    from djlint.types import ProcessResult

_WINDOWS_MAX_PROCESSES: Final = 61
# A worker process takes about as long to start as formatting and linting
# this many bytes of templates, 25 files of the openedx ones, so less work
# than that is done in the main process.
_BYTES_PER_WORKER: Final = 64 * 1024


_keep_mypyc_wheels_from_crashing = partial


def _drop_stdout_so_the_exit_flush_cannot_fail() -> None:
    """Replace stdout when the consumer is gone.

    The interpreter flushes stdout once more on the way out, and that flush
    failing against the same dead pipe would replace the exit code with 120.
    """
    sys.stdout = io.StringIO()


def _read_stdin_as_utf8_keeping_line_endings() -> str:
    """Read stdin as utf-8, verbatim.

    ``--reformat`` hands this text straight back to whatever piped it in, so
    a replacement character would corrupt the buffer that gets saved, and
    universal newlines would hand the formatter LF for a CRLF buffer and
    rewrite every line of it.
    """
    try:
        sys.stdin.reconfigure(  # type: ignore[union-attr]
            encoding="utf-8", errors="strict", newline=""
        )
    except Exception:
        pass

    try:
        return sys.stdin.read()
    except UnicodeDecodeError as e:
        msg = f"Input on stdin is not valid UTF-8: {e}"
        raise click.UsageError(msg) from None


def _use_utf8(stream: TextIO) -> None:
    """Retune a std stream to utf-8, whatever codepage the locale hands us.

    Windows consoles and Git Bash arrive on the locale codepage, which cannot
    hold the report's rules or a template's own text. Naming the error handler
    is not decoration: passing an encoding alone silently resets it to strict,
    and a stream carrying diagnostics must never abort the run reporting them.
    """
    try:
        stream.reconfigure(  # type: ignore[attr-defined]
            encoding="utf-8", errors="backslashreplace"
        )
    except Exception:
        pass


def _consumer_hung_up(error: Exception) -> bool:
    """Whether the failure is just the other end of the pipe closing.

    `djlint . | head -1` leaves djLint writing into a pipe nobody is
    reading. POSIX reports that as BrokenPipeError; Windows raises a plain
    OSError with EINVAL out of the flush that follows. EINVAL is broader
    than the case at hand, so the cost of guessing wrong is weighed rather
    than avoided: a mistaken match loses a traceback, never an exit code.
    """
    if isinstance(error, BrokenPipeError):
        return True
    return isinstance(error, OSError) and error.errno in {errno.EINVAL, errno.EPIPE}


def _fail_with_usage_code(func: Callable[..., None]) -> Callable[..., None]:
    """Keep djLint failing apart from djLint finding things.

    Left to reach the interpreter, an unhandled error exits 1, the same code
    as "found lint errors" or "would reformat", and a pipeline cannot tell a
    crash from a normal failing run: a template that trips a bug looks
    exactly like a template djLint disliked. So failures exit 2 instead,
    alongside the usage errors click already exits 2 for, while click's own
    control flow, including --help, is re-raised untouched. The traceback is
    still printed, so bug reports lose nothing. Ctrl+C exits 130.
    """

    @wraps(func)
    def wrapper(*args: object, **kwargs: object) -> None:
        try:
            func(*args, **kwargs)
        except (click.ClickException, click.exceptions.Exit, click.Abort):
            raise
        except KeyboardInterrupt:
            # Click would exit 1, which reads as "found something". 130 is
            # what a shell reports for a command stopped with Ctrl+C.
            echo("Aborted!", err=True)
            sys.exit(130)
        except Exception as error:
            if _consumer_hung_up(error):
                _drop_stdout_so_the_exit_flush_cannot_fail()
                sys.exit(2)

            import traceback  # noqa: PLC0415

            traceback.print_exc()
            echo(
                style(
                    "djLint failed and did not finish checking. This is not a"
                    " clean run. Please report unexpected failures at"
                    " https://github.com/djlint/djLint/issues",
                    fg="red",
                    bold=True,
                ),
                err=True,
            )
            sys.exit(2)

    return wrapper


def _run_language_server(
    _ctx: click.Context,
    _param: click.Parameter,
    value: bool,  # noqa: FBT001
) -> None:
    if value:
        from djlint.server import serve  # noqa: PLC0415

        serve()


# The sections --help lists the options in, by what they are for.
_HELP_SECTIONS: Final = (
    ("Modes", ("lint", "reformat", "check", "lsp")),
    (
        "Files",
        (
            "extension",
            "exclude",
            "extend_exclude",
            "use_gitignore",
            "require_pragma",
            "stdin_filename",
            "allow_empty_input",
        ),
    ),
    ("Configuration", ("profile", "configuration", "prefer_configuration")),
    ("Linter", ("ignore", "include", "per_file_ignores", "rules")),
    ("Output", ("quiet", "warn", "statistics", "linter_output_format", "github_output", "sarif")),
    (
        "Layout",
        (
            "indent",
            "max_line_length",
            "max_attribute_length",
            "single_attribute_per_line",
            "line_break_after_multiline_tag",
            "no_indent_inner_html",
            "keep_br_inline",
            "custom_blocks",
            "custom_html",
            "ignore_blocks",
            "blank_line_after_tag",
            "blank_line_before_tag",
            "max_blank_lines",
            "preserve_blank_lines",
            "preserve_leading_space",
            "no_line_after_yaml",
        ),
    ),
    (
        "Rewrites",
        (
            "close_void_tags",
            "ignore_case",
            "form_method_case",
            "sort_attributes",
            "sort_load_tags",
            "name_endblocks",
            "quote_style",
            "no_entity_formatting",
            "no_function_formatting",
            "no_set_formatting",
            "preserve_class_newlines",
            "format_attribute_template_tags",
        ),
    ),
    (
        "CSS and JavaScript",
        (
            "format_css",
            "indent_css",
            "format_js",
            "indent_js",
            "format_attribute_js_json",
            "format_attribute_js_json_pattern",
            "format_attribute_js_json_min_props",
        ),
    ),
)
# Listed last, with any option the sections above leave out.
_HELP_OTHER: Final = ("version", "help")
# click lines the help up after the longest option up to this width, and
# puts a longer one on a line of its own. Padding each section's options to
# it lines all of the sections up the same way.
_HELP_OPTION_WIDTH: Final = 30


@final
class _SectionedHelpCommand(click.Command):
    """A command whose --help lists the options in sections, not one list."""

    @override
    def format_options(self, ctx: click.Context, formatter: click.HelpFormatter) -> None:
        records = {
            param.name: record
            for param in self.get_params(ctx)
            if isinstance(param, click.Option)
            and param.name
            and (record := param.get_help_record(ctx))
        }
        listed = {*_HELP_OTHER, *(name for _, names in _HELP_SECTIONS for name in names)}
        other = (*_HELP_OTHER, *(name for name in records if name not in listed))
        for title, names in (*_HELP_SECTIONS, ("Other", other)):
            rows = [
                (option.ljust(_HELP_OPTION_WIDTH), text)
                for option, text in (records[name] for name in names if name in records)
            ]
            if rows:
                with formatter.section(title):
                    formatter.write_dl(rows, col_max=_HELP_OPTION_WIDTH)


@click.command(
    "main",
    cls=_SectionedHelpCommand,
    context_settings={"help_option_names": ["-h", "--help"]},
    help="djLint · HTML template linter and formatter.",
)
@click.argument(
    "src",
    type=click.Path(exists=True, file_okay=True, dir_okay=True, readable=True, allow_dash=True),
    nargs=-1,
    required=True,
    metavar="SRC ...",
)
@click.version_option(package_name="djlint")
@click.option(
    "--lsp",
    is_flag=True,
    is_eager=True,
    expose_value=False,
    callback=_run_language_server,
    help="Run as a language server over stdio, for editors.",
)
@click.option(
    "-e",
    "--extension",
    type=str,
    default="",
    metavar="EXT",
    help="Extension of the files to look for in folders. [default: html]",
    show_default=False,
)
@click.option(
    "-i",
    "--ignore",
    type=str,
    default="",
    metavar="CODES",
    help="Linter codes to skip, comma-separated, for example H014,H017.",
    show_default=False,
)
@click.option("--reformat", is_flag=True, help="Format the files in place.")
@click.option(
    "--check", is_flag=True, help="Show what formatting would change, without changing the files."
)
@click.option(
    "--stdin-filename",
    type=str,
    default=None,
    metavar="PATH",
    help="Path that stands for stdin in messages, excludes and per-file ignores. [default: -]",
    show_default=False,
)
@click.option(
    "--indent",
    type=int,
    metavar="N",
    help="Spaces per indent level. [default: 4, or indent_size from .editorconfig]",
    show_default=False,
)
@click.option("--quiet", is_flag=True, help="Do not print diffs, the progress bar or the summary.")
@click.option(
    "--profile",
    type=str,
    metavar="NAME",
    help=(
        "Template language: html, django, jinja, nunjucks, handlebars, liquid, golang,"
        " angular, tera, askama, mako or all. It decides which linter rules run and how"
        " template syntax is formatted. Without one, formatting follows all and the"
        " linter runs the rules of html."
    ),
)
@click.option(
    "--require-pragma",
    is_flag=True,
    help="Only format or lint files whose first line is a djlint:on comment.",
)
@click.option(
    "--lint",
    is_flag=True,
    help="Lint the files. This is the default when neither --reformat nor --check is given.",
)
@click.option(
    "--use-gitignore",
    is_flag=True,
    help="Also skip the paths that the .gitignore in the project root lists.",
)
@click.option(
    "--allow-empty-input",
    is_flag=True,
    help="Exit with 0 instead of 2 when the given paths match no files.",
)
@click.option(
    "--warn",
    is_flag=True,
    help="Exit with 0 instead of 1 when there are lint errors or files to reformat.",
)
@click.option(
    "--preserve-leading-space",
    is_flag=True,
    help="Keep the leading spaces of text lines where possible.",
)
@click.option("--preserve-blank-lines", is_flag=True, help="Keep blank lines where possible.")
@click.option(
    "--preserve-class-newlines",
    is_flag=True,
    help="Keep the line breaks in class attributes written across lines.",
)
@click.option(
    "--format-css",
    is_flag=True,
    help="Also format the contents of <style> tags, with css-beautify.",
)
@click.option(
    "--format-js",
    is_flag=True,
    help="Also format JavaScript and JSON in <script> tags, with js-beautify.",
)
@click.option(
    "--format-attribute-js-json",
    is_flag=True,
    help="Also format JavaScript and JSON in attributes such as onclick and x-data.",
)
@click.option(
    "--format-attribute-js-json-pattern",
    type=str,
    default="",
    metavar="REGEX",
    help=(
        "Regex for the names of the attributes to format as JavaScript or JSON. [default: on*"
        " event handlers and Alpine, Vue, Angular and Aurelia bindings]"
    ),
    show_default=False,
)
@click.option(
    "--format-attribute-js-json-min-props",
    type=int,
    metavar="N",
    help="Format an object only when it has at least this many properties. [default: 2]",
    show_default=False,
)
@click.option(
    "--configuration",
    type=click.Path(
        exists=True,
        file_okay=True,
        dir_okay=False,
        readable=True,
        resolve_path=True,
        allow_dash=True,
        path_type=Path,
    ),
    help=(
        "Global config file: a pyproject.toml, djlint.toml or .djlintrc. The project's own"
        " config file wins where both set an option."
    ),
)
@click.option(
    "--prefer-configuration",
    is_flag=True,
    help="Let the --configuration file win over the project's own config file.",
)
@click.option(
    "--rules",
    type=click.Path(
        exists=True,
        file_okay=True,
        dir_okay=False,
        readable=True,
        resolve_path=True,
        path_type=Path,
    ),
    help="Custom linter rules, in the .djlint_rules.yaml format.",
)
@click.option(
    "--statistics", is_flag=True, help="After linting, print how many times each code was found."
)
@click.option(
    "--include",
    type=str,
    default="",
    metavar="CODES",
    help=(
        "Linter codes to turn on, comma-separated, for example H017. Works for rules that"
        " are off by default and for rules the profile leaves out."
    ),
    show_default=False,
)
@click.option("--ignore-case", is_flag=True, help="Do not fix the case of known HTML tags.")
@click.option(
    "--ignore-blocks",
    type=str,
    default="",
    metavar="TAGS",
    help="Template blocks that do not indent their contents, comma-separated.",
)
@click.option(
    "--blank-line-after-tag",
    type=str,
    default="",
    metavar="TAGS",
    help="Template tags to follow with a blank line, comma-separated, for example load,extends.",
)
@click.option(
    "--blank-line-before-tag",
    type=str,
    default="",
    metavar="TAGS",
    help="Template tags to precede with a blank line, comma-separated, for example load,extends.",
)
@click.option(
    "--line-break-after-multiline-tag",
    is_flag=True,
    help="When a tag's attributes are spread over lines, start its content on a new line.",
)
@click.option(
    "--custom-blocks",
    type=str,
    default="",
    metavar="TAGS",
    help="Names of the custom template blocks to indent, comma-separated, for example toc.",
)
@click.option(
    "--custom-html",
    type=str,
    default="",
    metavar="TAGS",
    help="Names of the custom HTML tags to indent, comma-separated, for example mjml.",
)
@click.option(
    "--exclude",
    type=str,
    default="",
    metavar="PATHS",
    help="Regexes of the paths to skip, comma-separated, in place of the default list.",
)
@click.option(
    "--extend-exclude",
    type=str,
    default="",
    metavar="PATHS",
    help="Regexes of the paths to skip on top of the exclude list, comma-separated.",
)
@click.option(
    "--linter-output-format",
    type=str,
    default="",
    metavar="FORMAT",
    help=(
        "Layout of each lint message, from {filename}, {line}, {end}, {code}, {message}"
        " and {match}. [default: {code} {line} {message} {match}]"
    ),
)
@click.option(
    "--max-line-length",
    type=int,
    metavar="N",
    help=(
        "Join tags onto one line only when the line fits within this length. [default:"
        " 120, or max_line_length from .editorconfig]"
    ),
    show_default=False,
)
@click.option(
    "--max-attribute-length",
    type=int,
    metavar="N",
    help="Spread a tag's attributes over lines once they are longer than this. [default: 70]",
    show_default=False,
)
@click.option(
    "--format-attribute-template-tags",
    is_flag=True,
    help="Format template syntax inside tag attributes.",
)
@click.option(
    "--single-attribute-per-line",
    is_flag=True,
    help="When an opening tag wraps, put each attribute on its own line.",
)
@click.option(
    "--per-file-ignores",
    type=(str, str),
    multiple=True,
    metavar="<PATTERN CODES>...",
    help="Skip linter codes in the files whose path matches a regex. Can be repeated.",
)
@click.option(
    "--indent-css",
    type=int,
    metavar="N",
    help="Indent width inside <style> tags, for --format-css. [default: 4]",
    show_default=False,
)
@click.option(
    "--indent-js",
    type=int,
    metavar="N",
    help="Indent width inside <script> tags, for --format-js. [default: 4]",
    show_default=False,
)
@click.option(
    "--close-void-tags",
    is_flag=True,
    help="Close void tags with a slash, so <img> becomes <img />.",
)
@click.option(
    "--no-line-after-yaml", is_flag=True, help="Do not add a blank line after YAML front matter."
)
@click.option(
    "--name-endblocks",
    is_flag=True,
    help="Name the block in its {% endblock %} when the block spans lines.",
)
@click.option(
    "--sort-attributes",
    is_flag=True,
    help="Sort attributes by name, with id first and class second.",
)
@click.option(
    "--sort-load-tags",
    is_flag=True,
    help="Sort the libraries in {% load %} tags and drop repeated ones.",
)
@click.option(
    "--no-indent-inner-html", is_flag=True, help="Do not indent <head> and <body> inside <html>."
)
@click.option(
    "--no-function-formatting",
    is_flag=True,
    help="Do not format the arguments of function calls inside {{ }}.",
)
@click.option(
    "--no-set-formatting", is_flag=True, help="Do not format the contents of {% set %} tags."
)
@click.option("--keep-br-inline", is_flag=True, help="Keep <br> on the line of the text it breaks.")
@click.option(
    "--no-entity-formatting",
    is_flag=True,
    help="Do not rewrite entity references such as &copy; as the characters they name.",
)
@click.option(
    "--form-method-case",
    type=click.Choice(("lowercase", "uppercase", "preserve")),
    help="Case of a form's method. [default: lowercase]",
    show_default=False,
)
@click.option(
    "--quote-style",
    type=click.Choice(("double", "single")),
    help="Quotes for strings inside template tags. [default: double]",
    show_default=False,
)
@click.option(
    "--max-blank-lines",
    type=int,
    metavar="N",
    help=(
        "Keep at most this many blank lines in a row. Has no effect with"
        " --preserve-blank-lines. [default: 0]"
    ),
    show_default=False,
)
@click.option(
    "--github-output/--no-github-output",
    is_flag=True,
    default=None,
    help="Print results as GitHub Actions annotations. On by default inside GitHub Actions.",
)
@click.option(
    "--sarif",
    is_flag=True,
    help="Print findings as a SARIF 2.1.0 JSON document, for GitHub code scanning and other tools.",
)
@_keep_mypyc_wheels_from_crashing
@_fail_with_usage_code
def main(
    *,
    src: tuple[str, ...],
    extension: str,
    ignore: str,
    reformat: bool,
    indent: int | None,
    check: bool,
    stdin_filename: str | None,
    quiet: bool,
    profile: str | None,
    require_pragma: bool,
    lint: bool,
    use_gitignore: bool,
    allow_empty_input: bool,
    warn: bool,
    preserve_leading_space: bool,
    preserve_blank_lines: bool,
    preserve_class_newlines: bool,
    format_css: bool,
    format_js: bool,
    configuration: Path | None,
    prefer_configuration: bool,
    rules: Path | None,
    statistics: bool,
    include: str,
    ignore_case: bool,
    ignore_blocks: str,
    blank_line_after_tag: str,
    blank_line_before_tag: str,
    line_break_after_multiline_tag: bool,
    custom_blocks: str,
    custom_html: str,
    exclude: str,
    extend_exclude: str,
    linter_output_format: str,
    max_line_length: int | None,
    max_attribute_length: int | None,
    format_attribute_template_tags: bool,
    single_attribute_per_line: bool,
    format_attribute_js_json: bool,
    format_attribute_js_json_pattern: str,
    format_attribute_js_json_min_props: int | None,
    per_file_ignores: tuple[tuple[str, str], ...],
    indent_css: int | None,
    indent_js: int | None,
    close_void_tags: bool,
    no_line_after_yaml: bool,
    no_indent_inner_html: bool,
    sort_attributes: bool,
    sort_load_tags: bool,
    name_endblocks: bool,
    no_function_formatting: bool,
    no_set_formatting: bool,
    no_entity_formatting: bool,
    keep_br_inline: bool,
    quote_style: str | None,
    form_method_case: str | None,
    max_blank_lines: int | None,
    github_output: bool | None = None,
    sarif: bool = False,
) -> None:
    """djLint · HTML template linter and formatter."""
    _use_utf8(sys.stdout)
    _use_utf8(sys.stderr)

    from djlint.patterns import save_patterns  # noqa: PLC0415
    from djlint.settings import Config  # noqa: PLC0415
    from djlint.src import get_src, has_pragma, is_excluded, print_no_files_to_check  # noqa: PLC0415

    if os.getenv("NO_COLOR") is not None:
        click.get_current_context().color = False
    click.get_current_context().call_on_close(save_patterns)

    if github_output is None:
        github_output = bool(os.getenv("GITHUB_ACTIONS"))

    options: dict[str, Any] = {
        "extension": extension,
        "ignore": ignore,
        "indent": indent,
        "quiet": quiet,
        "profile": profile,
        "require_pragma": require_pragma,
        "lint": lint or not (reformat or check),
        "reformat": reformat,
        "check": check,
        "stdin_filename": stdin_filename,
        "use_gitignore": use_gitignore,
        "allow_empty_input": allow_empty_input,
        "warn": warn,
        "preserve_leading_space": preserve_leading_space,
        "preserve_blank_lines": preserve_blank_lines,
        "preserve_class_newlines": preserve_class_newlines,
        "format_css": format_css,
        "format_js": format_js,
        "configuration": configuration,
        "prefer_configuration": prefer_configuration,
        "rules": rules,
        "statistics": statistics,
        "include": include,
        "ignore_case": ignore_case,
        "ignore_blocks": ignore_blocks,
        "blank_line_after_tag": blank_line_after_tag,
        "blank_line_before_tag": blank_line_before_tag,
        "line_break_after_multiline_tag": line_break_after_multiline_tag,
        "custom_blocks": custom_blocks,
        "custom_html": custom_html,
        "exclude": exclude,
        "extend_exclude": extend_exclude,
        "linter_output_format": linter_output_format,
        "max_line_length": max_line_length,
        "max_attribute_length": max_attribute_length,
        "format_attribute_template_tags": format_attribute_template_tags,
        "single_attribute_per_line": single_attribute_per_line,
        "format_attribute_js_json": format_attribute_js_json,
        "format_attribute_js_json_pattern": format_attribute_js_json_pattern,
        "format_attribute_js_json_min_props": format_attribute_js_json_min_props,
        "per_file_ignores": per_file_ignores,
        "indent_css": indent_css,
        "indent_js": indent_js,
        "close_void_tags": close_void_tags,
        "no_line_after_yaml": no_line_after_yaml,
        "no_indent_inner_html": no_indent_inner_html,
        "sort_attributes": sort_attributes,
        "sort_load_tags": sort_load_tags,
        "name_endblocks": name_endblocks,
        "no_function_formatting": no_function_formatting,
        "no_set_formatting": no_set_formatting,
        "no_entity_formatting": no_entity_formatting,
        "keep_br_inline": keep_br_inline,
        "quote_style": quote_style,
        "form_method_case": form_method_case,
        "max_blank_lines": max_blank_lines,
        "github_output": github_output,
        "sarif": sarif,
        "stdin": "-" in src,
    }
    config = Config(src[0], **options)

    if "-" in src and (not config.files or stdin_filename is not None):
        stdin_text = _read_stdin_as_utf8_keeping_line_endings()

        if (stdin_filename is not None and is_excluded(config, Path(stdin_filename))) or (
            config.require_pragma and not has_pragma(config, stdin_text.split("\n", 1)[0])
        ):
            _echo_unchanged_stdin(config, stdin_text)
            return

        file_error, formatted_code = process_stdin(config, stdin_text)
        file_errors = [file_error]
        unreadable: list[tuple[str, str]] = []
        files_count = 1

        if config.reformat or config.check:
            echo((formatted_code or "").encode("utf-8"), nl=False)

    else:
        file_src = config.files if "-" in src and config.files else src
        file_list, excluded = get_src((Path(x) for x in file_src), config)
        if not file_list:
            print_no_files_to_check(excluded=excluded)
            if excluded or config.allow_empty_input:
                return
            sys.exit(2)

        if config.check:
            message = "Checking"
        elif config.reformat:
            message = "Reformatting"
        else:
            message = ""

        if config.lint:
            if message:
                message += " and "
            message += "Linting"

        if not config.quiet and not config.github_output and not config.sarif:
            echo()

        files_count = len(file_list)
        max_workers = max(
            1,
            min(
                process_cpu_count() or 1,
                files_count,
                sum(map(_file_size, file_list)) // _BYTES_PER_WORKER,
            ),
        )

        outcomes: list[ProcessResult | tuple[str, str]] = []
        progress_label = click.style(
            f"{message} {files_count}/{files_count} files", fg="blue", bold=True
        )
        progress_template = (
            click.style(f"{message} %(info)s files", fg="blue", bold=True)
            + " "
            + click.style("[%(bar)s]", fg="blue")
        )
        with click.progressbar(
            length=files_count,
            label=progress_label,
            show_eta=False,
            show_percent=False,
            show_pos=True,
            bar_template=progress_template,
            file=sys.stderr,
            hidden=config.github_output or config.sarif or config.quiet,
        ) as bar:
            if max_workers == 1:
                for this_file in file_list:
                    outcomes.append(_process_or_report(config, this_file))
                    bar.update(1)
            else:
                import concurrent.futures  # noqa: PLC0415

                if _is_free_threaded_python():
                    exe: concurrent.futures.Executor = concurrent.futures.ThreadPoolExecutor(
                        max_workers
                    )
                    results = exe.map(partial(_process_or_report, config), file_list)
                else:
                    if sys.platform == "win32":  # pragma: win32 cover
                        max_workers = min(max_workers, _WINDOWS_MAX_PROCESSES)
                    exe = concurrent.futures.ProcessPoolExecutor(
                        max_workers, initializer=_start_worker, initargs=(src[0], options)
                    )
                    results = exe.map(
                        _process_in_worker,
                        file_list,
                        chunksize=max(1, files_count // (max_workers * 4)),
                    )
                with exe:
                    for result in results:
                        outcomes.append(result)
                        bar.update(1)

        file_errors = [x for x in outcomes if not isinstance(x, tuple)]
        unreadable = [x for x in outcomes if isinstance(x, tuple)]
        files_count = len(file_errors)

    if config.sarif:
        from djlint.sarif_output import print_sarif_output  # noqa: PLC0415

        found = print_sarif_output(config, file_errors, files_count, unreadable)
    elif config.github_output:
        from djlint.github_output import print_github_output  # noqa: PLC0415

        found = print_github_output(config, file_errors, files_count, unreadable)
    else:
        from djlint.output import print_output  # noqa: PLC0415

        found = print_output(config, file_errors, files_count, unreadable)

    # These files went unchecked, which --warn does not make a pass.
    if unreadable:
        sys.exit(2)
    if found and not config.warn:
        sys.exit(1)


def _echo_unchanged_stdin(config: Config, stdin_text: str) -> None:
    """Hand stdin back byte for byte when its pragma opt-in is missing.

    An editor piping a buffer through djLint writes whatever lands on
    stdout back to the file, so input skipped on purpose has to come back
    exactly as it went in.
    """
    from djlint.src import print_no_files_to_check  # noqa: PLC0415

    print_no_files_to_check(excluded=True)
    if config.reformat or config.check:
        echo(stdin_text.encode("utf-8"), nl=False)


def _file_size(path: Path) -> int:
    try:
        return path.stat().st_size
    except OSError:
        return 0


def _is_free_threaded_python() -> bool:
    is_gil_enabled = getattr(sys, "_is_gil_enabled", None)
    if not callable(is_gil_enabled):  # pragma: <3.13 cover
        return False
    return not bool(is_gil_enabled())  # pragma: >=3.13 cover


_worker_config: Config | None = None


def _start_worker(src: str, options: dict[str, Any]) -> None:
    """Build the configuration of the run in a worker process.

    A spawned worker reads its arguments only once it is running, so handing
    it the parent's Config would hold up the start of each worker until the
    one before had read it, and unpickling one compiles its patterns again
    anyway. Its warnings were shown by the parent already.
    """
    from djlint.settings import Config  # noqa: PLC0415

    global _worker_config  # noqa: PLW0603
    with contextlib.redirect_stderr(io.StringIO()):
        _worker_config = Config(src, **options)


def _process_in_worker(this_file: Path) -> ProcessResult | tuple[str, str]:
    """Process a file with the configuration the worker was started with."""
    if _worker_config is None:
        msg = "The worker was started without a configuration."
        raise RuntimeError(msg)
    outcome = _process_or_report(_worker_config, this_file)
    # A worker exits without a chance to. Past its first files, there is
    # nothing new to save.
    from djlint.patterns import save_patterns  # noqa: PLC0415

    save_patterns()
    return outcome


def _process_or_report(config: Config, this_file: Path) -> ProcessResult | tuple[str, str]:
    """Run linter or formatter, or give the file and why it could not be processed.

    A template that is not utf-8, or one the system will not let djLint
    open or write, is a problem with that file rather than a djLint failure,
    as bad input on stdin is. So it is named, without a traceback, and the
    files after it are still checked. A file is read in full before anything
    is written to it, so a failed read leaves it as it was.
    """
    try:
        return process(config, this_file)
    except (UnicodeDecodeError, OSError) as e:
        if isinstance(e, UnicodeDecodeError):
            return str(this_file), f"not valid UTF-8: {e}"
        return str(this_file), e.strerror or str(e)


def process(config: Config, this_file: Path) -> ProcessResult:
    """Run linter or formatter."""
    output: ProcessResult = {}
    config = config.for_file(this_file)
    if config.reformat or config.check:
        from djlint.reformat import reformat_file  # noqa: PLC0415

        output["format_message"] = reformat_file(config, this_file)

    if config.lint:
        from djlint.lint import lint_file  # noqa: PLC0415

        output["lint_message"] = lint_file(config, this_file)

    return output


def process_stdin(config: Config, stdin_text: str) -> tuple[ProcessResult, str | None]:
    """Run linter or formatter on stdin.

    As lint_file() does, per_file_ignores is matched against a posix path.
    """
    output: ProcessResult = {}
    html = stdin_text
    formatted_code = None
    stdin_filename = config.stdin_filename or "-"
    if config.stdin_filename:
        config = config.for_file(Path(config.stdin_filename))

    if config.reformat or config.check:
        from djlint.reformat import reformat_string  # noqa: PLC0415

        output["format_message"], formatted_code = reformat_string(
            config, stdin_text, stdin_filename
        )
        html = formatted_code

    if config.lint:
        from djlint.lint import linter  # noqa: PLC0415

        # As reading a file does, or a rule on blank lines misses `\r\n`.
        output["lint_message"] = linter(
            config, html.replace("\r\n", "\n"), stdin_filename, Path(stdin_filename).as_posix()
        )

    return output, formatted_code
