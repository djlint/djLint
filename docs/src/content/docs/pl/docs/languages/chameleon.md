---
title: "Linter i formater szablonów Chameleon"
description: "djLint lintuje i formatuje szablony Chameleon oraz szablony stron Zope i Plone. Ustaw profil chameleon, aby reguły i formatowanie były do nich dopasowane."
sidebar:
  label: "Chameleon"
---

djLint lintuje i formatuje szablony Chameleon oraz szablony stron Zope i Plone. Ustaw profil `chameleon`, aby reguły i formatowanie były do nich dopasowane.

**[Czym jest Chameleon?](https://chameleon.readthedocs.io/)**

W profilu chameleon linter czyta instrukcje TAL, METAL i i18n i milczy tam, gdzie decyduje jedna z nich: `<img>` z atrybutem `alt` w `tal:attributes` nie jest zgłaszany, a od makra lub części strony nie wymaga się `<title>`. Wiersze w elemencie takim jak `tal:block` lub `metal:slot` są wcinane jak każdy inny blok. Kod w wyrażeniu `${}`, blok `<?python ?>` i wartości instrukcji zostają w zapisanej postaci, podobnie jak script lub style ze składnią Chameleon przy `--format-js` lub `--format-css`.

W folderze djLint szuka plików `.html`. Jeśli Twoje szablony mają rozszerzenie `.pt`, podaj je w opcji [`extension`](/pl/docs/configuration/#extension).

## Z wiersza poleceń

```bash
djlint /path/to/templates --profile=chameleon --extension=pt
```

## W pliku konfiguracyjnym

Skonfiguruj djLint w pliku `pyproject.toml`, `djlint.toml` / `.djlint.toml` lub `.djlintrc` swojego projektu.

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
