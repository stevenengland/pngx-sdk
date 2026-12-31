# Writing style

The user-facing documents use a plain voice. The README shows it at work.

## Voice

- Put one idea in each sentence.
- Use no em dashes and no en dashes.
- Use no semicolons in prose.
- Do not build a list from bold labels.
- Do not write "not X but Y". Say what the thing is.
- Use plain words.

An instruction aims at 20 words or fewer. A description aims at 25 or fewer.
These lengths guide the writer. No test measures them. Never bend a sentence
to meet them.

## Headings and terms

- Headings use sentence case. Proper nouns and identifiers keep their case.
- When the anchor of a heading changes, the same change updates every link to
  it. The link check fails otherwise.
- An accepted record under `docs/decisions/` is not rewritten. A new record
  replaces it.

## Keeping facts and meaning

- A rewrite keeps every fact, number and level of certainty.
- It keeps the meaning of every condition, order, precedence and limit.
- It never changes code, commands, paths, identifiers, error messages or
  printed output.

## Planned and existing

Say plainly whether something exists. The reader must never try a command that
is only planned.

Write a planned command without the program name, as in `search`. A command
written with the program name has to exist. The
[documentation contract](development.md#the-documentation-contract) checks it.

## Where a fact lives

Each fact has one home. Everything else links to it.

- A code rule lives in the docstring of the module, class or method that owns
  it.
- A term lives in the [glossary](ubiquitous_language.md).
- The plan for the CLI lives in the [CLI design](cli_design.md).
- A decision and its reasons live in a record under `docs/decisions/`.

There are two exceptions. The files under `skills/pngx/` keep their own copy
of every fact and link to nothing outside that directory, because agents
install them outside the repository. The README keeps a one-line summary with
an absolute link, because PyPI shows it outside the repository.

In the README, every link to a repository file is an absolute
`https://github.com/stevenengland/pngx-sdk/blob/main/` URL.

## Diagrams

- A `text` tree or a Mermaid diagram goes only under `docs/`.
- Use one only where it explains a structure or a flow better than prose.
- It shows only facts the prose also states.

## Origin

The rules come from the
[ste80-humanizer](https://github.com/Dodaios/ste80-humanizer) in its Humanize
mode. Nothing from that project is copied into this repository, installed or
run. No style checker runs. Review holds the voice.
