# djLint

A linter and formatter for HTML templates: Django, Jinja, Nunjucks, Twig, Handlebars, Go, Liquid and others. Python, compiled with mypyc for the releases. The default branch is `master`.

## Commands

```sh
uv run pytest                                      # all tests, in parallel
uv run pytest -n0 tests/test_linter/test_h046.py   # one file
uvx prek run --all-files                           # linters, formatters and mypy
uv run djlint --check --lint --profile=django page.html   # exits with 1 if it finds anything
# After a change to JavaScript or TypeScript
npm ci && (cd docs && npm ci --ignore-scripts && npx astro sync) && npm run lint
# After a change in docs/ (docs/readme.md explains how the site is built)
cd docs && npm ci --ignore-scripts && npm run build && npx astro check && npm test
```

CI's `pytest (3.15, ubuntu-26.04)` job runs the tests on the mypyc build, which `uv run` doesn't use. If only that job fails, look for code that mypyc compiles differently, such as a cached nested function called from a returned lambda.

## Where things are

- `src/djlint/reformat.py` runs the formatter's steps, which are in `src/djlint/formatter/`.
- `src/djlint/rules.yaml` lists the linter rules. A rule is a pattern there or a module in `src/djlint/rules/`. A module needs its entry in `rules.yaml` too, and reads HTML tags with `tokenize_markup` from `src/djlint/helpers.py`, which skips the text of `<script>` and the like.
- `tests/test_linter/` has a file for most rules. The older ones share `test_linter.py`, `test_django_linter.py` and `test_jinja_linter.py`. The other `tests/test_*/` folders test the formatter by template language or option. Most tests are `pytest.param` cases of input, output and arguments: add yours to the file that already covers the tag, rule or option.

## What a change must not break

- **The page.** Formatting must not change what the template renders: text, visible spaces, attribute values, strings in template tags.
- **The second run.** Formatting the output again must change nothing.
- **Text that only looks like tags.** Try your case in a comment, `<script>`, `<pre>`, `{% raw %}` or `{% verbatim %}`, an attribute value and a string in a template tag. Try it in every template language your change reaches, and with tags that span lines or are never closed. That's where most review findings come from.
- **Speed on bad input.** Time has to grow linearly with thousands of tags that are never closed. `tests/test_unclosed_*.py` allow 1 to 5 seconds a case, and CI is about 3 times slower than a desktop.
- **Certainty.** A rule reports only what is wrong whatever the template renders. If a template tag can change the answer, stay silent.

For a change to the formatter or to a rule, also compare `master` with your branch on real templates: copy those of a package such as Django or Wagtail to a folder, run `uv run djlint --check --lint --profile django` on it from both, and explain every difference in the pull request. Use the profile that fits the templates, and add `--include CODE` for a rule that is off by default.

## Conventions

- Compile regular expressions with `djlint.patterns.compile_pattern`, at module level when they're constant. Join a pattern from `sorted(...)`, never from a bare set. A pattern with text from the template in it stays with `regex` calls.
- Module constants are `Final`.
- Without a profile, the formatter works as `all` and the linter uses the rules of `html`. That's on purpose.
- The checklist in the pull request template names the files that go with a new option or rule. For a new profile, `git grep -il askama` shows every place that names one.
- `docs/src/data/configuration.json` describes each option in every language. `docs/public/schema/djlint.json` has the English text word for word, and `--help` says the same in a line or two.
- When `--help` changes, update `docs/src/data/cli-help.txt`, which a test compares with it: `uv run python -c "from djlint import main; main(prog_name='djlint', terminal_width=80)" --help > docs/src/data/cli-help.txt`.
- `CHANGELOG.md` entries go under `[Unreleased]`, in `### Bug fixes` or another heading that earlier releases use. Say what users see now and what happened before, with a short example.

On a pull request from a fork, the `Workers Builds: djlint` check never reports. That's expected.

## Code

- Match the code around it. Names of variables, functions, files, branches and tests are in English.
- Write the least code that solves the problem. First look for what you need in this repository, the standard library and the installed dependencies. Add no options, layers or dependencies nobody asked for.
- Fix the cause in the code that all callers share, not the one case from the report.
- Comments and docstrings describe the code as it is. What it used to do and why you changed it go in the pull request.
- Where the repository has tests, a fix comes with one that fails without it.
- Never get a check green by weakening it: no skipped tests, loosened assertions, suppression comments or lowered limits.
- `prek` skips files Git doesn't track yet and fixes some problems in place. `git add` new files before you run it, and its fixes after.
- Leave out reformatting, renames and version bumps that the change doesn't need. Renovate updates the dependencies.

## Pull requests

- Before you start, look for an open issue or pull request about the same thing. Reproduce the problem on the latest default branch, and check the docs, the tests and the history to see that it isn't intended.
- One problem per pull request.
- The title follows Conventional Commits, as in `fix: keep the last line`. It becomes the title of the one commit your pull request is squashed into.
- Fill in `.github/pull_request_template.md`. Say how you tested the change and what came out, and claim only what you ran. If a tool for one of the commands above is missing, say which checks you skipped.
- Your work ends when the pull request is merged, not when it's opened. If you have to stop earlier, tell the person you work for what is still unanswered. Deal with the reviews of your open pull requests before you open another one.
- Open it from a fork on a personal account and leave "Allow edits by maintainers" on: the maintainer may finish the change in your branch. An organization's fork can't allow that. Fetch before you push, and never force-push over someone else's commits.
- If CI fails, read the log. When your change isn't the cause, say so in a comment with the line that shows it, and don't touch unrelated code to get it green.

## CodeRabbit review

CodeRabbit reviews the pull requests here. Every finding needs a fix or an answer from you, small ones included. If the maintainer has already answered one, that settles it.

1. **Wait for the review.** The `CodeRabbit` check on your last commit usually takes 2 to 15 minutes. Only the title `Finished` means it reviewed that commit, and `No files to review` that there's nothing to wait for. A skipped, paused or rate-limited review doesn't fail the check, so read the title. To ask for the missing review, post a comment with nothing in it but `@coderabbitai review`. After a rate limit, wait first: CodeRabbit's comment says how long. Drafts get no review until they're marked ready.
2. **Read every finding.** Most are inline threads, which `gh pr view --comments` leaves out. Others are only in the text of the review: "Additional comments", architecture, security and lines outside the diff. Those have no thread and are easy to miss.
3. **Check each one against the code.** CodeRabbit is often right and sometimes wrong, so reproduce the problem before you change anything. If it's right, fix the cause, add a test and look for the same mistake in the rest of your change. If it's wrong or not worth it, leave the code alone and have a reason ready.
4. **Push the fixes of one round together.** Every push starts a new review, and after about five of them CodeRabbit pauses.
5. **Reply in every thread, in English.** Say what you changed and in which commit, or why you leave it as it is. Answer the findings without a thread in one pull request comment that starts with `@coderabbitai`. CodeRabbit resolves the thread, argues back, or accepts your reason and leaves the thread open. Only a new argument needs a new answer. Leave the resolving to CodeRabbit, and never post `@coderabbitai resolve`: it closes every thread, answered or not.
6. **Start again from step 1.** The pull request is ready to merge when the review of your last commit is over with nothing new, every finding is fixed or answered, and CI is green.

The commands below need Bash and the [GitHub CLI](https://cli.github.com), signed in. If you don't have them, use the GitHub tools you do have, or read `commits/SHA/check-runs?check_name=CodeRabbit`, `pulls/NUMBER/reviews` and `pulls/NUMBER/comments` under `https://api.github.com/repos/djlint/djLint/`. That works without signing in, up to 60 requests an hour, but doesn't show which threads are resolved. Reviews and comments come 30 to a page: add `?per_page=100` and follow the `Link` header. If you can't post replies, give them to the person you work for to post.

```sh
PR=123
# Step 1: the state and title of the check on the last commit
SHA=$(gh pr view $PR -R djlint/djLint --json headRefOid --jq .headRefOid)
gh api "repos/djlint/djLint/commits/$SHA/check-runs?check_name=CodeRabbit" --jq '.check_runs[] | .status + ": " + .output.title'
# Step 2: the text of each review, with the commit it's about. CLEAN drops most of CodeRabbit's HTML and the blank lines, but not in code
CLEAN='gsub("(?s)(?<code>`{4}.*?`{4}|`{3}.*?`{3}|~{3}.*?~{3}|`[^`\\n]+`)|<!--.*?-->|</?(?:a|br|dd|details|dl|img|li|ol|picture|source|strong|sub|summary)\\b[^>]*>"; .code // "") | gsub("(?s)(?<code>`{4}.*?`{4}|`{3}.*?`{3}|~{3}.*?~{3})|\\n\\s*\\n"; .code // "\n")'
gh api --paginate repos/djlint/djLint/pulls/$PR/reviews \
  --jq '.[] | select(.user.login == "coderabbitai[bot]" and .body != "") | "=== " + .commit_id[:8] + (.body | sub("(?s)^(?<text>.*)Review info</summary>.*"; .text) | '"$CLEAN"')'
# Step 2: the open threads
gh api graphql --paginate -f url=https://github.com/djlint/djLint/pull/$PR -f query='query($url: URI!, $endCursor: String) { resource(url: $url) { ... on PullRequest {
  reviewThreads(first: 100, after: $endCursor) { pageInfo { hasNextPage endCursor }
    nodes { isResolved path line comments(first: 100) { nodes { databaseId author { login } body } } } } } } }' \
  --jq '.data.resource.reviewThreads.nodes[] | select(.isResolved | not) | "=== \(.path):\(.line)", (.comments.nodes[] | "[\(.databaseId)] \(.author.login): " + (.body | '"$CLEAN"'))'
# Step 5: reply in a thread, with the number of its first comment
gh api repos/djlint/djLint/pulls/$PR/comments/NUMBER/replies -f body='Fixed in 1a2b3c4: ...'
```

If a command prints an error, run it again. Its empty output doesn't mean there are no findings.
