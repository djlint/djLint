---
title: "Linter e formattatore per template Chameleon"
description: "djLint analizza e formatta i template Chameleon e i page template di Zope e Plone. Imposta il profilo chameleon per adattare le regole e la formattazione a questi template."
sidebar:
  label: "Chameleon"
---

djLint analizza e formatta i template Chameleon e i page template di Zope e Plone. Imposta il profilo `chameleon` per adattare le regole e la formattazione a questi template.

**[Che cos'è Chameleon?](https://chameleon.readthedocs.io/)**

Con il profilo chameleon, il linter legge le istruzioni TAL, METAL e i18n e tace dove è una di esse a decidere: un `<img>` con il suo `alt` in `tal:attributes` non viene segnalato, e a una macro o a una parte di pagina non viene chiesto un `<title>`. Le righe in un elemento come `tal:block` o `metal:slot` vengono indentate come qualsiasi altro blocco. Il codice di un'espressione `${}`, un blocco `<?python ?>` e i valori delle istruzioni restano come sono scritti, e lo stesso vale per uno script o uno style che contiene sintassi Chameleon con `--format-js` o `--format-css`.

In una cartella djLint cerca i file `.html`. Se i tuoi template finiscono in `.pt`, indicalo con l'opzione [`extension`](/it/docs/configuration/#extension).

## Uso dalla riga di comando

```bash
djlint /path/to/templates --profile=chameleon --extension=pt
```

## In un file di configurazione

Configura djLint nel file `pyproject.toml`, `djlint.toml` / `.djlint.toml` o `.djlintrc` del tuo progetto.

```toml title="pyproject.toml"
[tool.djlint]
profile = "chameleon"
extension = "pt"
```

```toml title="djlint.toml / .djlint.toml"
profile = "chameleon"
extension = "pt"
```

```json title=".djlintrc"
{ "profile": "chameleon", "extension": "pt" }
```
