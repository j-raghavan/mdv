# mdv

[![Release](https://img.shields.io/github/v/release/j-raghavan/mdv?sort=semver&label=release)](https://github.com/j-raghavan/mdv/releases/latest)
[![CI](https://github.com/j-raghavan/mdv/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/j-raghavan/mdv/actions/workflows/ci.yml)
[![Coverage: 97% or more](https://img.shields.io/badge/coverage-97%25%2B-brightgreen)](pyproject.toml)
[![Python 3.12 to 3.14](https://img.shields.io/badge/python-3.12%20to%203.14-blue?logo=python&logoColor=white)](pyproject.toml)
[![Licence: Apache 2.0](https://img.shields.io/badge/licence-Apache--2.0-blue)](LICENSE)

Read Markdown in the terminal. mdv lays a file out with colours, tables, maths and **Mermaid diagrams**, and opens a
pager only when the result does not fit on the screen.

![A document in mdv, with an alert, a task list, a table, Python code and a flowchart](docs/demo.png)

That is [docs/demo.md](docs/demo.md) in the foot terminal. mdv uses your terminal's own colours, so it follows your theme.

## Why another viewer?

My usual viewer lost letters from headings, so I wrote mdv with one rule: **no text goes missing**. What it cannot draw,
it shows as it was written.

I ran the same file through [glow](https://github.com/charmbracelet/glow) 3.1.1, [bat](https://github.com/sharkdp/bat)
0.27.0 and mdv, each with its default settings:

| In the file | mdv | glow | bat |
| --- | --- | --- | --- |
| Mermaid diagram | Drawn | Source | Source |
| Maths, `$\frac{a+b}{2}$` | `(a+b)/2` | Source | Source |
| `cp <source>` or `Vec<String>` in a sentence | Kept | `<source>` and `<String>` are lost | Kept |
| `H<sub>2</sub>O` | H₂O | H2O | Source |
| `> [!WARNING]` alert | Coloured, with a title | A quote that says `[!WARNING]` | Source |
| `==highlight==`, `:rocket:`, footnotes | Shown | Source | Source |
| Table too wide for the screen | A list of its rows | Lines break in the middle of words | Source |
| File longer than the screen | Opens a pager | Scrolls past; `-p` opens a pager | Opens a pager |

They are good at other things. Use glow to browse a folder of Markdown files or to see images in the terminal. Use bat to
read code in almost any language, or to see Markdown exactly as it was typed.

## Install

You need Python 3.12 or later and [uv](https://docs.astral.sh/uv/).

```sh
uv tool install git+https://github.com/j-raghavan/mdv
```

The `mdv` package on PyPI is a different project.

## Features

- **GitHub's Markdown:** tables, task lists, strikethrough, autolinks, footnotes, alerts such as `> [!NOTE]`, emoji
  such as `:rocket:`, front matter, and the HTML that GitHub allows, such as `<kbd>`, `<sub>` and `<details>`.
- **Common extras:** `==highlights==` and definition lists.
- **Mermaid diagrams:** flowcharts, sequence diagrams, pie charts and more, drawn with text characters by
  [termaid](https://pypi.org/project/termaid/), so they scroll in the pager and survive a pipe.
- **Maths:** `$...$`, `$$...$$` and `math` blocks as Unicode, so `\frac{a+b}{2}` becomes `(a+b)/2`. A command mdv does
  not know stays as TeX.

Links are clickable in terminals that support it. When the output is piped, their addresses are written out instead. So
is the address of a link that is not safe to open with a click.

## Examples

### Mermaid diagrams

````markdown
```mermaid
graph TD
  A[Edit file] --> B{Fits the screen?}
  B -->|yes| C[Print it]
  B -->|no| D[Open the pager]
```
````

```text
    ┌─────────────┐
    │  Edit file  │
    └──────┬──────┘
           │
           │
           ▼
┌──────────◇─────────┐
│  Fits the screen?  │
└──────────◇─────────┘
           │
           │
           ├───────────no───────────╮
          yes                       │
           ▼                        ▼
    ┌────────────┐        ┌──────────────────┐
    │  Print it  │        │  Open the pager  │
    └────────────┘        └──────────────────┘
```

````markdown
```mermaid
sequenceDiagram
  You->>mdv: README.md
  mdv->>less: Too long to print
  less-->>You: First page
```
````

```text
 ┌───────┐       ┌───────┐             ┌────────┐
 │  You  │       │  mdv  │             │  less  │
 └───────┘       └───────┘             └────────┘
     ┆ README.md     ┆                      ┆
     ────────────────►                      ┆
     ┆               ┆ Too long to print    ┆
     ┆               ───────────────────────►
     ┆ First page    ┆                      ┆
     ◄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄
     ┆               ┆                      ┆
```

State, class and ER diagrams, gantt and pie charts, mind maps, git graphs and timelines work too.

### Maths

```markdown
The mean is $\frac{a+b}{2}$, and $x \in \mathbb{R}$.

$$
\sum_{i=1}^{n} i = \frac{n(n+1)}{2}
$$
```

```text
The mean is (a+b)/2, and x ∈ ℝ.

    ∑ᵢ₌₁ⁿ i = (n(n+1))/2
```

### Alerts, tasks and footnotes

```markdown
> [!WARNING]
> This deletes the file[^1].

- [x] Make a copy
- [ ] Delete it

[^1]: For good.
```

```text
▌ Warning
▌ This deletes the file[1].

☑ Make a copy
☐ Delete it

────────────────────────────────────────────────────────────────────────
[1] For good.
```

### Tables that do not fit

The same table in a wide and in a narrow terminal:

```markdown
| Register | Purpose | Saved by | Size |
|---|---|---|---|
| `x0` | First argument | Caller | 64 bits |
| `x19` | General use | Callee | 64 bits |
```

```text
╭──────────┬────────────────┬──────────┬─────────╮
│ Register │ Purpose        │ Saved by │ Size    │
├──────────┼────────────────┼──────────┼─────────┤
│ x0       │ First argument │ Caller   │ 64 bits │
│ x19      │ General use    │ Callee   │ 64 bits │
╰──────────┴────────────────┴──────────┴─────────╯
```

```text
Register: x0
Purpose: First argument
Saved by: Caller
Size: 64 bits

Register: x19
Purpose: General use
Saved by: Callee
Size: 64 bits
```

## Use

```sh
mdv README.md            # opens a pager only if the file is taller than the screen
mdv README.md | cat      # plain text when piped
curl -s "$URL" | mdv     # reads a pipe
```

| Option | What it does |
| --- | --- |
| `-w`, `--width N` | Use N columns, or as many as the terminal has if that is fewer. The default is the width of the terminal, up to 100, or 80 in a pipe. |
| `-P`, `--no-pager` | Never open a pager. |
| `--update` | Install the latest release. |
| `--color WHEN` | `auto`, `always` or `never`. `auto` respects `NO_COLOR`, and `always` outranks it. |

The pager is `$MDV_PAGER`, then `$PAGER`, then `less`. In `less`, use space and `b` to move by a page, `/` to search
and `q` to leave.

## Updates

When a new release is out, mdv says so in one line after the document. To install it:

```sh
mdv --update
```

Nothing is installed unless you run that. To know about releases, mdv asks GitHub for the latest version number in the
background, at most once a day and only when it prints to a terminal. Set `MDV_NO_UPDATE_CHECK=1` to turn that off.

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
uv run ruff format .
uv run pytest -q         # fails below 97% coverage
```

Commits follow [Conventional Commits](https://www.conventionalcommits.org/). CI checks that, and runs the tests on
Python 3.12 to 3.14.

To release, set `version` in `pyproject.toml`, run `uv lock`, and push a matching tag such as `v0.2.0` from `main`. The
release workflow checks the tag, runs the tests and publishes the release.

## Licence

[Apache 2.0](LICENSE)
