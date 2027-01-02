---
title: "Chameleon 模板代码检查与格式化工具"
description: "djLint 可以检查和格式化 Chameleon 模板以及 Zope 和 Plone 的页面模板。设置 chameleon 预设，让规则和格式化方式适合这类模板。"
sidebar:
  label: "Chameleon"
---

djLint 可以检查和格式化 Chameleon 模板以及 Zope 和 Plone 的页面模板。设置 `chameleon` 预设，让规则和格式化方式适合这类模板。

**[什么是 Chameleon？](https://chameleon.readthedocs.io/)**

使用 chameleon 预设时，代码检查会读取 TAL、METAL 和 i18n 语句，凡是由这些语句决定结果的地方都不会报告：`alt` 写在 `tal:attributes` 中的 `<img>` 不会被报告，宏或页面的一部分也不会被要求有 `<title>`。`tal:block` 或 `metal:slot` 这类元素中的行会像其他块一样缩进。`${}` 表达式中的代码、`<?python ?>` 块以及语句的值保持原样；在 `--format-js` 或 `--format-css` 下，含有 Chameleon 语法的 script 或 style 也保持原样。

在文件夹中，djLint 会查找 `.html` 文件。如果你的模板扩展名是 `.pt`，请用 [`extension`](/zh/docs/configuration/#extension) 选项指定。

## 使用命令行

```bash
djlint /path/to/templates --profile=chameleon --extension=pt
```

## 在配置文件中

在项目的 `pyproject.toml`、`djlint.toml` / `.djlint.toml` 或 `.djlintrc` 文件中配置 djLint。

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
