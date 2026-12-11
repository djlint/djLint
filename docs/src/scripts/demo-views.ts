// The languages of the demo's views other than the formatted output. They load
// apart from the editors, only once a view may be picked.
import { StreamLanguage } from "@codemirror/language";
import { json } from "@codemirror/legacy-modes/mode/javascript";
import { shell } from "@codemirror/legacy-modes/mode/shell";
import { toml } from "@codemirror/legacy-modes/mode/toml";
import type { Extension } from "@codemirror/state";
import { EditorView } from "@codemirror/view";

const tomlLanguage = StreamLanguage.define(toml);

export const viewLanguages = {
  ".djlintrc": StreamLanguage.define(json),
  // The commands get long, so they wrap.
  cli: [StreamLanguage.define(shell), EditorView.lineWrapping],
  "djlint.toml": tomlLanguage,
  "pyproject.toml": tomlLanguage,
} satisfies Record<string, Extension>;
