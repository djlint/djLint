---
title: "Линтер и форматер шаблонов Chameleon"
description: "djLint проверяет и форматирует шаблоны Chameleon и шаблоны страниц Zope и Plone. Задайте профиль chameleon, чтобы правила и форматирование подходили для них."
sidebar:
  label: "Chameleon"
---

djLint проверяет и форматирует шаблоны Chameleon и шаблоны страниц Zope и Plone. Задайте профиль `chameleon`, чтобы правила и форматирование подходили для них.

**[Что такое Chameleon?](https://chameleon.readthedocs.io/)**

С профилем chameleon линтер читает инструкции TAL, METAL и i18n и молчит там, где решает одна из них: `<img>`, у которого `alt` задан в `tal:attributes`, не попадает в отчёт, а от макроса или части страницы не требуется `<title>`. Строки внутри элемента вроде `tal:block` или `metal:slot` получают отступ, как в любом другом блоке. Код в выражении `${}`, блок `<?python ?>` и значения инструкций остаются как написано, как и script или style с синтаксисом Chameleon при `--format-js` или `--format-css`.

В папке djLint ищет файлы `.html`. Если у ваших шаблонов расширение `.pt`, укажите его в параметре [`extension`](/ru/docs/configuration/#extension).

## Через командную строку

```bash
djlint /path/to/templates --profile=chameleon --extension=pt
```

## В файле конфигурации

Настройте djLint в файле `pyproject.toml`, `djlint.toml` / `.djlint.toml` или `.djlintrc` вашего проекта.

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
