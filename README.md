# Skills

[![CI](https://github.com/hu553in/skills/actions/workflows/ci.yml/badge.svg)](https://github.com/hu553in/skills/actions/workflows/ci.yml)
[![skills.sh](https://skills.sh/b/hu553in/skills)](https://skills.sh/hu553in/skills)

Personal reusable agent skills.

## Code review

- [`council-review-loop`](council-review-loop/SKILL.md): a review loop in which independent reviewer
  models inspect the full change each round and one lead verifies and applies fixes until two
  consecutive clean rounds and a passing gate on the same snapshot.
- [`visual-diff-gallery`](visual-diff-gallery/SKILL.md): builds one self-contained dark HTML
  screenshot gallery of visible UI changes or requested screens and states, with short captions.

## Repository hygiene

- [`repo-fleet-standardization`](repo-fleet-standardization/SKILL.md): read-only audits and cleanup
  on request for docs, tooling config, dependency automation, and GitHub metadata across related
  repositories.

## Writing

- [`poke-talking`](poke-talking/SKILL.md): terse, candid, peer-to-peer communication inspired by
  [Poke](https://poke.com/docs) from The Interaction Company of California, with matched tone and
  register.
- [`shkya`](shkya/SKILL.md): Russian replies built from context-appropriate ШКЯ expressions while
  preserving the full meaning, for one turn by default or the current conversation on request.

## Integrations

- [`confluence-adf`](confluence-adf/SKILL.md): edit existing Confluence Cloud pages through native
  ADF, preserve unrelated rich content, and verify the saved version and page appearance.

## Requirements

- Bun for installing skills
- Python 3.10 or newer for the visual diff gallery and Confluence helpers. Confluence credentials
  and API usage are documented in [`confluence-adf`](confluence-adf/references/helper-usage.md).

## Install

```bash
bunx skills add hu553in/skills
```

Invoke an installed skill by name when the workflow applies:

```text
Use $council-review-loop to review and fix this change until two clean rounds and a passing gate.
```

## Development

Requires Make, Bun, `uv`, `lefthook`, `actionlint`, and `cog`.

```bash
lefthook install
make check
```

Run `make check-fix` to apply supported fixes before the full check, or `make check-static`
(`make check-static-fix`) for static checks without tests or skills.sh validation. Every skill under
`<skill-name>/SKILL.md` must also be listed in `skills.sh.json` and this README.

## License

[MIT](LICENSE)
