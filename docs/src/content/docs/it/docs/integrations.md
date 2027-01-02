---
title: "Integrazioni"
description: "Usa djLint nel tuo editor ed eseguilo con pre-commit."
---

Qualunque editor tu usi, installa djLint dove l'editor può trovarlo, idealmente nell'ambiente virtuale del progetto, e avvia l'editor da lì oppure indicagli il `djlint` di quell'ambiente. In questo modo l'editor esegue la versione fissata dal progetto, con gli stessi risultati del tuo hook di pre-commit o della CI.

Se il progetto installa djLint con [npm](/it/docs/getting-started/#installazione), il suo comando è `node_modules/.bin/djlint` nel progetto, oppure `node_modules/.bin/djlint.cmd` su Windows. Le versioni di djLint su npm precedenti alla 1.54.0 non lo hanno. Dove un editor qui sotto esegue `djlint`, indicagli quel percorso. Il percorso è relativo: se l'editor esegue djLint da una cartella diversa da quella con `node_modules`, indica il percorso completo. Le estensioni per VS Code e Zed lo trovano da sole.

## Visual Studio Code

Installa l'[estensione djLint](https://marketplace.visualstudio.com/items?itemName=monosans.djlint) dal Visual Studio Marketplace. Cursor, Windsurf, VSCodium e gli altri editor basati su VS Code installano [la stessa estensione da Open VSX](https://open-vsx.org/extension/monosans/djlint). Trova djLint nel tuo ambiente, in mancanza usa una copia inclusa nell'estensione e usa il server di linguaggio quando il tuo djLint lo offre.

Il suo [README](https://github.com/djlint/djlint-vscode#readme) descrive le impostazioni e quale djLint esegue.

## Zed

L'[estensione djLint](https://github.com/djlint/djlint-zed) esegue il [server di linguaggio](#server-di-linguaggio) in HTML e nei linguaggi delle estensioni per i template, come Django, Jinja e Twig. Non è ancora nel registro delle estensioni di Zed. Il suo [README](https://github.com/djlint/djlint-zed#readme) spiega come installarla come estensione di sviluppo, quale djLint esegue e come configurarla.

## Neovim

Neovim non assegna un filetype ad alcune estensioni dei template. Qualunque opzione qui sotto usi, registrale prima:

```lua
vim.filetype.add({
  extension = {
    gohtml = "gotmpl", gotmpl = "gotmpl", handlebars = "handlebars",
    j2 = "jinja", jinja2 = "jinja", mako = "mako", njk = "nunjucks",
  },
})
```

### Client LSP integrato (consigliato)

Neovim 0.11 o successivo può comunicare direttamente con il [server di linguaggio](#server-di-linguaggio) di djLint, senza plugin. Così ottieni le segnalazioni mentre scrivi, con gli intervalli sottolineati, e `vim.lsp.buf.format()` per la formattazione.

[nvim-lspconfig](https://github.com/neovim/nvim-lspconfig) dalla v2.13.0 in poi include la configurazione di djLint, quindi con esso basta una riga:

```lua
vim.lsp.enable("djlint")
```

Per djLint installato con npm nel progetto, metti `vim.lsp.config("djlint", { cmd = { "node_modules/.bin/djlint", "--lsp" } })` prima di quella riga, con `"node_modules/.bin/djlint.cmd"` su Windows.

Senza nvim-lspconfig, o con una versione precedente, definisci tu la configurazione:

```lua
vim.lsp.config("djlint", {
  cmd = { "djlint", "--lsp" },
  filetypes = {
    "html", "htmldjango", "htmlangular", "jinja", "jinja.html", "nunjucks",
    "twig", "handlebars", "mustache", "liquid", "gotmpl", "tera", "mako",
  },
  root_markers = { "pyproject.toml", "djlint.toml", ".djlint.toml", ".djlintrc", ".git" },
})
vim.lsp.enable("djlint")
```

In entrambi i casi Neovim non formatta da solo al salvataggio. Per farlo, aggiungi anche questo alla configurazione:

```lua
local group = vim.api.nvim_create_augroup("djlint_format", {})
vim.api.nvim_create_autocmd("LspAttach", {
  callback = function(args)
    if vim.lsp.get_client_by_id(args.data.client_id).name ~= "djlint" then
      return
    end
    vim.api.nvim_clear_autocmds({ group = group, buffer = args.buf })
    vim.api.nvim_create_autocmd("BufWritePre", {
      group = group,
      buffer = args.buf,
      callback = function()
        vim.lsp.buf.format({ bufnr = args.buf, name = "djlint" })
      end,
    })
  end,
})
```

Vedi [Impostazioni](#impostazioni).

### conform.nvim e nvim-lint

[conform.nvim](https://github.com/stevearc/conform.nvim) formatta e [nvim-lint](https://github.com/mfussenegger/nvim-lint) esegue il lint, avviando djLint come comando. Le segnalazioni non hanno un intervallo sottolineato e arrivano solo quando chiedi a nvim-lint di eseguire il lint. Il profilo viene dalla [configurazione](/it/docs/configuration/#profile) del progetto, come da riga di comando. Questo esempio richiede djLint 1.49 o successivo.

```lua
local formatters, linters = {}, {}
for _, filetype in ipairs({
  "html", "htmldjango", "htmlangular", "jinja", "jinja.html", "nunjucks",
  "twig", "handlebars", "mustache", "liquid", "gotmpl", "tera", "mako",
}) do
  formatters[filetype] = { "djlint" }
  linters[filetype] = { "djlint" }
end
require("conform").setup({
  formatters_by_ft = formatters,
  formatters = { djlint = { prepend_args = { "--stdin-filename", "$FILENAME" } } },
})
local lint = require("lint")
lint.linters_by_ft = linters
vim.list_extend(lint.linters.djlint.args, {
  "--stdin-filename",
  function()
    return vim.api.nvim_buf_get_name(0)
  end,
})
```

### none-ls

- [Repository GitHub](https://github.com/nvimtools/none-ls.nvim)
- [Lint](https://github.com/nvimtools/none-ls.nvim/blob/main/doc/BUILTINS.md#djlint)
- [Formattazione](https://github.com/nvimtools/none-ls.nvim/blob/main/doc/BUILTINS.md#djlint-1)

### coc.nvim

- [Pacchetto npm](https://www.npmjs.com/package/coc-htmldjango)

## IDE JetBrains

In PyCharm e negli altri IDE basati su IntelliJ, usa il plugin gratuito [LSP4IJ](https://plugins.jetbrains.com/plugin/23257-lsp4ij):

1. Installa LSP4IJ dal Marketplace.
1. Apri la finestra degli strumenti LSP Consoles e aggiungi un nuovo server di linguaggio.
1. Nella scheda **Server**, imposta il nome su `djLint` e il comando su `djlint --lsp`, con il percorso completo del `djlint` presente nell'ambiente virtuale del progetto se non è nel PATH.
1. Nella scheda **Mappings**, aggiungi i pattern di nomi di file dei tuoi template. Se la configurazione del progetto non ha un [profilo](/it/docs/configuration/#profile), lo sceglie l'ID del linguaggio di ciascun pattern:

   | Pattern                               | ID del linguaggio                 |
   | ------------------------------------- | --------------------------------- |
   | `*.html`, `*.htm`                     | `html`, o `htmldjango` con Django |
   | `*.jinja`, `*.jinja2`, `*.j2`         | `jinja`                           |
   | `*.njk`, `*.twig`                     | `nunjucks`                        |
   | `*.hbs`, `*.handlebars`, `*.mustache` | `handlebars`                      |
   | `*.liquid`                            | `liquid`                          |
   | `*.gotmpl`, `*.gohtml`                | `gotmpl`                          |
   | `*.tera`                              | `tera`                            |
   | `*.mako`                              | `mako`                            |
   | `*.pt`, `*.zpt`                       | `chameleon`                       |

1. Nella scheda **Configuration** puoi indicare le [impostazioni](#impostazioni) in JSON, sotto una chiave `djlint`.

Le segnalazioni compaiono nell'editor e **Reformat Code** può usare il server per i file mappati.

## Sublime Text

### LSP (consigliato)

Il pacchetto [LSP](https://packagecontrol.io/packages/LSP) esegue il [server di linguaggio](#server-di-linguaggio), che fornisce le segnalazioni mentre scrivi e la formattazione.

Esegui **Preferences: LSP Server Configurations** e aggiungi:

```json
{ "djlint": { "enabled": true, "command": ["djlint", "--lsp"], "selector": "text.html" } }
```

### SublimeLinter

Installa SublimeLinter e [SublimeLinter-contrib-djlint](https://packagecontrol.io/packages/SublimeLinter-contrib-djlint) con Package Control. djLint deve trovarsi nel PATH che vede Sublime Text.

## Helix

Helix può eseguire il [server di linguaggio](#server-di-linguaggio) da `languages.toml`. Un elenco `language-servers` sostituisce quello che Helix ha per quel linguaggio, quindi tieni i suoi server dopo `djlint`:

```toml
[language-server.djlint]
command = "djlint"
args = ["--lsp"]

[[language]]
name = "html"
language-servers = ["djlint", "vscode-html-language-server", "superhtml"]

[[language]]
name = "htmldjango"
language-servers = ["djlint", "djlsp", "vscode-html-language-server", "superhtml"]

[[language]]
name = "gotmpl"
language-servers = ["djlint", "gopls"]

[[language]]
name = "jinja"
language-servers = ["djlint"]

[[language]]
name = "nunjucks"
language-servers = ["djlint"]

[[language]]
name = "twig"
language-servers = ["djlint"]

[[language]]
name = "tera"
language-servers = ["djlint"]
```

Helix da solo non apre nessun file come `htmldjango`. In un progetto Django, aggiungi `file-types = ["html"]` a quella voce nel `.helix/languages.toml` del progetto.

## Emacs

Eglot, incluso in Emacs 29 e versioni successive:

```elisp
(with-eval-after-load 'eglot
  (dolist (mode '(html-mode mhtml-mode web-mode jinja2-mode twig-mode
                  handlebars-mode mustache-mode))
    (add-to-list 'eglot-server-programs `(,mode . ("djlint" "--lsp")))))
```

Poi esegui `M-x eglot` in un template. `eglot-format-buffer` lo formatta. `html-mode`, `mhtml-mode` e `web-mode` non indicano alcun linguaggio di template, quindi lì il profilo viene dalla [configurazione](/it/docs/configuration/#profile) del progetto.

## Agenti di programmazione

I [plugin di djLint](https://github.com/djlint/agent-plugins) passano a Claude Code, Codex, GitHub Copilot CLI, Gemini CLI e OpenCode le segnalazioni sui template che modificano, così l'agente le corregge prima di andare avanti. Il loro [README](https://github.com/djlint/agent-plugins#readme) spiega come installarli e aggiornarli in ciascun agente, e come configurare Crush, Aider e gli agenti che leggono le Agent Skills.

Un agente che lavora nel tuo editor, come quelli di Cursor, Windsurf o Zed, o Copilot in VS Code, vede invece le segnalazioni dell'estensione djLint dell'editor.

## Server di linguaggio

`djlint --lsp` esegue djLint come server di linguaggio su stdio. Resta in esecuzione, così un editor riceve le segnalazioni mentre scrivi e formatta un documento senza avviare ogni volta un processo.

Fornisce le segnalazioni e formatta documenti interi. Non richiede pacchetti aggiuntivi. Qualsiasi altro editor che supporta LSP può eseguirlo con lo stesso comando.

### Impostazioni

Il server legge la [configurazione](/it/docs/configuration/) del progetto come fa la riga di comando, risalendo dalla cartella di ciascun file. Le impostazioni dell'editor hanno la precedenza su di essa ma, come sulla riga di comando, possono solo attivare un'opzione o impostare un valore: `false` non disattiva ciò che il progetto attiva. Usano i nomi delle [opzioni della riga di comando](/it/docs/configuration/), con i trattini bassi o in camelCase, e per i valori separati da virgole si possono usare delle liste:

```lua
vim.lsp.config("djlint", {
  settings = { djlint = { profile = "django", ignore = { "H013", "H016" } } },
})
```

Il server richiede la sezione `djlint` con `workspace/configuration`. Un editor che non può rispondere può inviare le stesse chiavi in `initializationOptions`.

Due impostazioni non hanno un'opzione della riga di comando:

- `use_editor_indentation`: formatta con la dimensione della tabulazione dell'editor, invece di `indent`.
- `python_rules`: impostala su `false` per saltare le regole personalizzate con un `python_module`, così il codice del progetto non viene eseguito.

djLint prende il `profile` dalla prima di queste fonti che ne indica uno:

1. Le impostazioni dell'editor.
1. La configurazione del progetto.
1. Il linguaggio del documento: `htmldjango` esegue il profilo `django`, ad esempio.

Se nessuna lo indica, djLint viene eseguito senza profilo, come sulla riga di comando. Un `profile` nella configurazione del progetto è la scelta più semplice: funziona in ogni editor, senza dover impostare alcun ID di linguaggio.

### Cosa fa

- Le segnalazioni arrivano dopo una breve pausa nella digitazione. Un editor con diagnostica pull le richiede, a qualsiasi altro vengono inviate in push.
- `exclude`, `extend_exclude` e `use_gitignore` si applicano ai documenti aperti. Un documento escluso non ha segnalazioni e non viene formattato.
- Ricarica la configurazione quando cambiano `pyproject.toml`, `djlint.toml`, `.djlint.toml`, `.djlintrc`, `.djlint_rules.yaml`, `.editorconfig` o `.gitignore`, se l'editor è in grado di monitorare i file, e altrimenti quando un documento viene aperto o salvato. I file indicati da `configuration` o `rules` vengono riletti quando un documento viene aperto o salvato. Una modifica al codice del `python_module` di una regola personalizzata richiede un riavvio.
- Una regola lenta fa attendere ciò che viene dopo, perché il server fa una cosa alla volta.

## GitHub Actions

In un workflow di GitHub Actions djLint riporta ogni segnalazione come annotazione, che compare quindi inline nel diff di una pull request. Non serve alcuna configurazione: djLint rileva il workflow e cambia automaticamente l'output.

Salva questo come `.github/workflows/djlint.yml`, con il tuo branch e il tuo [profilo](/it/docs/configuration/#profile):

```yaml
name: djLint
on:
  push:
    branches: [main]
  pull_request:
permissions:
  contents: read
jobs:
  djlint:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v7
      - run: pipx run djlint . --check --lint --profile django
```

Il job fallisce quando djLint trova un problema o un file va formattato. Togli `--check` se non formatti con djLint. Per evitare che una nuova versione lo faccia fallire, fissa la versione, ad esempio `pipx run djlint==1.55.6`. I runner di GitHub hanno già pipx, quindi non serve aggiungere un'action separata. In un job che ha [uv](https://docs.astral.sh/uv/), `uvx djlint` al posto di `pipx run djlint` parte più in fretta.

In una cartella djLint legge solo i file `.html`. Se i tuoi template hanno un'altra [estensione](/it/docs/configuration/#extension), indicala, ad esempio `--extension hbs`, ed esegui djLint una volta per ognuna.

Usa `--no-github-output` per ottenere invece il normale output della console, oppure `--github-output` per forzare le annotazioni al di fuori di Actions.

Le annotazioni restano legate a una singola pull request. Per conservare le segnalazioni nella scheda Security del repository, con la cronologia tra un'esecuzione e l'altra, scrivile in formato SARIF e carica il file:

```yaml
- run: pipx run djlint . --lint --sarif > djlint.sarif
  continue-on-error: true
- uses: github/codeql-action/upload-sarif@v4
  with:
    sarif_file: djlint.sarif
```

Il passaggio di caricamento richiede il permesso `security-events: write` sul job o sul workflow.

`--sarif` scrive su stdout un documento SARIF 2.1.0 e nient'altro, quindi può essere reindirizzato come sopra. Ogni regola attiva è elencata con un link alla sua documentazione, ogni segnalazione riporta la sua riga e colonna e, con `--check`, un file che verrebbe riformattato viene segnalato sotto una regola `formatting`.

## pre-commit

djLint può essere usato come hook di [pre-commit](https://pre-commit.com), sia come linter sia come formattatore.

Ognuno di questi profili ha un hook che esegue il lint, elencato qui, e uno che formatta, con lo stesso nome più `reformat`: `djlint-reformat-django` per `djlint-django`. Impostano `--profile` e i file che pre-commit passa. `angular` non ha hook propri: aggiungi `args: [--profile=angular]` a `djlint` o `djlint-reformat`.

| Hook                | Profilo    | File                                 |
| ------------------- | ---------- | ------------------------------------ |
| `djlint`            | nessuno    | `.html`, `.htm`, `.xhtml`            |
| `djlint-django`     | django     | `.html`, `.htm`, `.xhtml`            |
| `djlint-jinja`      | jinja      | `.j2`, `.jinja`, `.jinja2`           |
| `djlint-nunjucks`   | nunjucks   | `.njk`                               |
| `djlint-handlebars` | handlebars | `.hbs`, `.handlebars`, `.mustache`   |
| `djlint-liquid`     | liquid     | `.html`, `.htm`, `.xhtml`, `.liquid` |
| `djlint-golang`     | golang     | `.gotmpl`                            |
| `djlint-tera`       | tera       | `.html`, `.htm`, `.xhtml`            |
| `djlint-askama`     | askama     | `.html`, `.htm`, `.xhtml`            |
| `djlint-mako`       | mako       | `.html`, `.htm`, `.xhtml`            |
| `djlint-chameleon`  | chameleon  | `.pt`, `.zpt`, `.cpt`                |

Per template con altre estensioni, sovrascrivi `files` nella tua configurazione, e anche `types_or` dove l'hook lo imposta, perché pre-commit richiede che corrispondano entrambi. Vedi la [documentazione di pre-commit](https://pre-commit.com/#pre-commit-configyaml---hooks).

### Esempio predefinito per Django

Con `args: [--lint]` l'hook che formatta esegue anche il lint dei file formattati, quindi un solo hook fa entrambe le cose:

```yaml
repos:
  - repo: https://github.com/djlint/djLint
    rev: v{{ djlint_version }}
    hooks:
      - id: djlint-reformat-django
        args: [--lint]
```

### Handlebars con estensione .html invece di .hbs

```yaml
repos:
  - repo: https://github.com/djlint/djLint
    rev: v{{ djlint_version }}
    hooks:
      - id: djlint-reformat-handlebars
        args: [--lint]
        files: "\\.html"
        types_or: ["html"]
```

Puoi usare i parametri `files` o `exclude` per limitare ciascun hook alla propria directory, così da supportare più linguaggi di template nello stesso repository.

## MegaLinter

[MegaLinter](https://megalinter.io) include djLint. Esegui `npx mega-linter-runner --install` per configurarlo e consulta [la sua pagina su djLint](https://megalinter.io/latest/descriptors/html_djlint/) per le opzioni.
