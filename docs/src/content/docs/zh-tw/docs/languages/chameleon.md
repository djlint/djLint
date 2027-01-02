---
title: "Chameleon 範本 Linter 與格式化工具"
description: "djLint 可以 lint 並格式化 Chameleon 範本以及 Zope 和 Plone 的頁面範本。設定 chameleon profile，讓規則與格式化方式符合這類範本。"
sidebar:
  label: "Chameleon"
---

djLint 可以 lint 並格式化 Chameleon 範本以及 Zope 和 Plone 的頁面範本。設定 `chameleon` profile，讓規則與格式化方式符合這類範本。

**[什麼是 Chameleon？](https://chameleon.readthedocs.io/)**

使用 chameleon profile 時，linter 會讀取 TAL、METAL 和 i18n 陳述式，凡是由這些陳述式決定結果的地方都不會回報：`alt` 寫在 `tal:attributes` 中的 `<img>` 不會被回報，巨集或頁面的一部分也不會被要求有 `<title>`。`tal:block` 或 `metal:slot` 這類元素中的行會像其他區塊一樣縮排。`${}` 運算式中的程式碼、`<?python ?>` 區塊以及陳述式的值保持原樣；在 `--format-js` 或 `--format-css` 下，含有 Chameleon 語法的 script 或 style 也會保持原樣。

在資料夾中，djLint 會尋找 `.html` 檔案。如果你的範本副檔名是 `.pt`，請用 [`extension`](/zh-tw/docs/configuration/#extension) 選項指定。

## 使用命令列

```bash
djlint /path/to/templates --profile=chameleon --extension=pt
```

## 在設定檔中

在專案的 `pyproject.toml`、`djlint.toml` / `.djlint.toml` 或 `.djlintrc` 檔案中設定 djLint。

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
