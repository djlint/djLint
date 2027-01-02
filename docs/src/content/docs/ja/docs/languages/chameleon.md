---
title: "Chameleon テンプレートのリンターとフォーマッター"
description: "djLint で Chameleon テンプレートと、Zope や Plone のページテンプレートをリント・フォーマットできます。ルールとフォーマットがテンプレートに合うよう、chameleon プロファイルを設定してください。"
sidebar:
  label: "Chameleon"
---

djLint で Chameleon テンプレートと、Zope や Plone のページテンプレートをリント・フォーマットできます。ルールとフォーマットがテンプレートに合うよう、`chameleon` プロファイルを設定してください。

**[Chameleon とは？](https://chameleon.readthedocs.io/)**

chameleon プロファイルでは、リンターは TAL、METAL、i18n の文を読み取り、そのどれかが結果を左右する箇所では何も報告しません。`alt` を `tal:attributes` に書いた `<img>` は報告されず、マクロやページの一部に `<title>` を求めることもありません。`tal:block` や `metal:slot` のような要素の中の行は、ほかのブロックと同じようにインデントされます。`${}` 式のコード、`<?python ?>` ブロック、文の値は書かれたまま残り、`--format-js` や `--format-css` を使っても Chameleon の構文を含む script や style はそのまま残ります。

フォルダーを指定すると、djLint は `.html` ファイルを探します。テンプレートの拡張子が `.pt` の場合は、[`extension`](/ja/docs/configuration/#extension) オプションで指定してください。

## コマンドラインを使う

```bash
djlint /path/to/templates --profile=chameleon --extension=pt
```

## 設定ファイルで

プロジェクトの `pyproject.toml`、`djlint.toml` / `.djlint.toml`、または `.djlintrc` ファイルで djLint を設定します。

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
