# Changelog

## [Unreleased]

## [0.1.3] - 2027-01-01

### Fixed

- Text in very deep lists and quotes is no longer lost.
- `--color always` shows colours even if `NO_COLOR` is set.

## [0.1.2] - 2027-01-01

### Fixed

- Tables in a narrow terminal no longer split a word when there is room to keep it whole.

## [0.1.1] - 2027-01-01

### Changed

- Small headings no longer start with `###` in the terminal. Their style shows the level. Plain text keeps the marker.

## [0.1.0] - 2027-01-01

### Added

- The `mdv` command: GitHub's Markdown, highlights, definition lists and maths in the terminal, with a pager that opens
  only when the text does not fit on the screen.
- Mermaid diagrams, drawn with text characters.
- A line that says when a new release is out, and `mdv --update` to install it.
