# mdv

[![Release](https://img.shields.io/github/v/release/j-raghavan/mdv?sort=semver&label=release)](https://github.com/j-raghavan/mdv/releases/latest)
[![CI](https://github.com/j-raghavan/mdv/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/j-raghavan/mdv/actions/workflows/ci.yml)
[![Coverage: 97% or more](https://img.shields.io/badge/coverage-97%25%2B-brightgreen)](pyproject.toml)
[![Python 3.12 to 3.14](https://img.shields.io/badge/python-3.12%20to%203.14-blue?logo=python&logoColor=white)](pyproject.toml)
[![Licence: Apache 2.0](https://img.shields.io/badge/licence-Apache--2.0-blue)](LICENSE)

Read Markdown in the terminal. mdv lays a file out with colours, tables and highlighted code, and opens a pager only
when the result does not fit on the screen.

I wrote it because my usual viewer lost letters from headings in the foot terminal. mdv's rule is that no text goes
missing: what it cannot draw, it shows as it was written.

## Install

You need Python 3.12 or later and [uv](https://docs.astral.sh/uv/).

```sh
uv tool install git+https://github.com/j-raghavan/mdv
```

The `mdv` package on PyPI is a different project.

## Use

```sh
mdv README.md            # opens a pager only if the file is taller than the screen
mdv README.md | cat      # plain text when piped
curl -s "$URL" | mdv     # reads a pipe
```

| Option | What it does |
| --- | --- |
| `-w`, `--width N` | Use N columns, or as many as the terminal has if that is fewer. The default is 100. |
| `-P`, `--no-pager` | Never open a pager. |
| `--update` | Install the latest release. |
| `--color WHEN` | `auto`, `always` or `never`. `NO_COLOR` is respected too. |

The pager is `$MDV_PAGER`, then `$PAGER`, then `less`. In `less`, use space and `b` to move by a page, `/` to search
and `q` to leave.

## Updates

When a new release is out, mdv says so in one line after the document. To install it:

```sh
mdv --update
```

Nothing is installed unless you run that. To know about releases, mdv asks GitHub for the latest version number in the
background, at most once a day and only when it prints to a terminal. Set `MDV_NO_UPDATE_CHECK=1` to turn that off.

## What it shows

- **GitHub's Markdown:** tables, task lists, strikethrough, autolinks, footnotes, alerts such as `> [!NOTE]`, emoji
  such as `:rocket:`, front matter, and the HTML that GitHub allows, such as `<kbd>`, `<sub>` and `<details>`.
- **Common extras:** `==highlights==` and definition lists.
- **Mermaid diagrams:** flowcharts, sequence diagrams, pie charts and more, drawn with text characters by
  [termaid](https://pypi.org/project/termaid/), so they scroll in the pager and survive a pipe.
- **Maths:** `$...$`, `$$...$$` and `math` blocks as Unicode, so `\frac{a+b}{2}` becomes `(a+b)/2`. A command mdv does
  not know stays as TeX.

Links are clickable in terminals that support it. When the output is piped, their addresses are written out instead. So is the address of a link that is not safe to open with a click.

## Limits

- Comments, scripts, style sheets and footnotes that nothing refers to are left out, as they are on GitHub.
- Images are shown as a labelled link.
- A Mermaid diagram that is too large, too wide for the terminal or of an unsupported type is shown as source.
- The layout is fixed when the pager opens, so it does not follow a resized window.
- A table too wide for the terminal is shown as a list of its rows.

## Development

```sh
uv sync
uv run ruff check .
uv run pytest -q         # fails below 97% coverage
```

Commits follow [Conventional Commits](https://www.conventionalcommits.org/). CI checks that, and runs the tests on
Python 3.12 to 3.14.

To release, set `version` in `pyproject.toml`, run `uv lock`, and push a matching tag such as `v0.2.0` from `main`. The
release workflow checks the tag, runs the tests and publishes the release.

## Licence

[Apache 2.0](LICENSE)
