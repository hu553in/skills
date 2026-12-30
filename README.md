# Skills

[![CI](https://github.com/hu553in/skills/actions/workflows/ci.yml/badge.svg)](https://github.com/hu553in/skills/actions/workflows/ci.yml)
[![skills.sh](https://skills.sh/b/hu553in/skills)](https://skills.sh/hu553in/skills)

Personal reusable agent skills.

## Engineering

- 🥔🧂 [`t3-poteto-with-salt`](t3-poteto-with-salt/SKILL.md) starts new work or finishes an existing
  change with t3-pstack. It looks for simpler solutions, requires independent review of every
  change, and checks the final result against the request.

## Code review

- [`visual-diff-gallery`](visual-diff-gallery/SKILL.md) builds one self-contained dark HTML gallery
  of visible UI changes or requested screens and states, using screenshots and short videos with
  short captions.

## Repository hygiene

- [`repo-fleet-standardization`](repo-fleet-standardization/SKILL.md) compares a repository, a diff,
  or a fleet against shared conventions. It traces checks from source files through CI and verifies
  docs, releases, deployment, and metadata. It makes changes only on request.

## Writing

- [`poke-talking`](poke-talking/SKILL.md) uses a terse, candid, peer-to-peer style inspired by
  [Poke](https://poke.com/docs) from The Interaction Company of California, with matched tone and
  register.
- [`shkya`](shkya/SKILL.md) replies in Russian with context-appropriate ШКЯ expressions while
  preserving the full meaning, for one turn by default or the current conversation on request.

## Integrations

- [`confluence-adf`](confluence-adf/SKILL.md) edits existing Confluence Cloud pages through native
  ADF, preserves unrelated rich content, and verifies the saved version and page appearance.

## Requirements

- Bun for installing skills
- [T3 Code](https://t3.codes/) with [t3-pstack](https://github.com/chhoumann/t3-pstack) for
  `t3-poteto-with-salt`, plus Git for its worktree snapshot helper
- Python 3.10 or newer for the snapshot, visual diff gallery, and Confluence helpers. Confluence
  credentials and API usage are documented in
  [`confluence-adf`](confluence-adf/references/helper-usage.md).

## Install

```bash
bunx skills add hu553in/skills
```

Invoke an installed skill by name when the workflow applies:

```text
Use $t3-poteto-with-salt to complete this task and verify the result.
```

## Development

Requires Make, Bun, `uv`, Python 3.11 or newer, `lefthook`, `actionlint`, and `cog`.

```bash
lefthook install
make check
```

Run `make check-fix` to apply supported fixes before the full check, or `make check-static`
(`make check-static-fix`) for static checks without tests or skills.sh validation. Every skill under
`<skill-name>/SKILL.md` must also be listed in `skills.sh.json` and this README.

## License

[MIT](LICENSE)
