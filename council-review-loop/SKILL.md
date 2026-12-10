---
name: council-review-loop
description:
  Review a change in a loop of rounds, where a council of different reviewer models reviews
  independently and one lead verifies, decides, and fixes, until two consecutive clean rounds. Use
  when running, briefing, triaging, or stopping a council review loop.
---

# Council review loop

## Scope

- A review covers exactly the scope the owner named, by default every commit in scope plus the
  staged and unstaged working tree and untracked files. Review every line of it and what it touches,
  not the whole repository.
- Every round reviews the whole scope again, not only the latest fixes.
- Docs, tickets, and other text the loop writes are reviewed like code.
- Follow the change into its relationships: callers, renames and deletions, registration, docs,
  tests, and generated wiring. Trace data and state across modules, background work, and trust
  boundaries.
- A round counts only when every reviewer covered the same content and named any gaps. If the owner
  changes the content mid-round, start the round again; staging or unstaging alone is not a content
  change.

## Roles

- Reviewers only review: read-only, no file or index changes, no builds, end-to-end runs, or full
  test suites. Targeted tests, type checks, and in-memory probes are allowed.
- Reviewers are at least two different models and work independently: no reviewer sees another's
  findings from the same round. Agreement between them is then a strong signal.
- Reviewers report every finding, rare cases included, each with their own estimate.
- The lead is the agent the owner prompts. It runs the loop, verifies and decides every finding, and
  makes the fixes. Asking for the loop authorizes these fixes within the scope; a request only to
  brief, triage, or stop it does not.
- Use review skills installed on the host for the parts of the change they cover, such as security,
  accessibility, UI, or performance, and name the relevant ones in the reviewers' brief.
- Each round's brief lists the decided items with their reasons. A decided item is raised again only
  when its reason no longer holds.

## What to look for

- Bugs and security or integrity holes: missing authorization on an object, unvalidated input at a
  trust boundary, secrets or personal data in code, logs, or errors.
- Concurrency and partial failure: races, non-atomic read-modify-write, missing idempotency, retries
  of non-idempotent work, half-written state after an error, swallowed failures.
- Lifecycle and limits: leaked timers, listeners, subscriptions, and connections; unbounded queries,
  memory, or fan-out; repeated or N+1 queries; missing timeouts; behavior when a dependency slows
  down or restarts midway.
- Edge values: time zones, encodings and Unicode, precision, empty and maximum sizes.
- Persisted data and dependencies: migrations against records already stored, declared and locked
  versions that disagree, unhandled breaking changes in an upgrade.
- Unfinished work and leftovers: dead code, unused exports, stale branches, obsolete compatibility
  paths, tests for removed behavior.
- Partial work: a change applied in some places that need it but not all. Partial, hacky, or
  deferred work is either completed or reverted and recorded as a ticket.
- Duplication: repeated logic that belongs to one shared owner, parallel helpers that do the same
  job, two sources of truth, one requirement that needs synchronized edits in many places.
- Custom code where the platform, an installed dependency, or an existing project helper already
  does the job.
- Overengineering: speculative abstractions, single-use indirection, guards for impossible states.
- Inconsistency with sibling code and established patterns: naming, layering, error handling, UI
  components, copy, commands, configuration, and environment defaults.
- Unclear behavior for users or callers: flows, messages, errors, and copy they cannot follow,
  accessibility gaps, missing or broken translations.
- Docs out of sync with the code. Comments that narrate code, address a reviewer, or became untrue.
- Tests that are tautological, mirror the implementation, only confirm their own mocks, or use
  fixtures the real runtime cannot produce.
- For UI changes: compare every changed spacing, size, and state with sibling screens.

## Evidence

- Prove a finding with a run or an exact trace against the real code. Back a standards finding with
  an existing precedent.
- Prefer the real runtime over mocks and memory: the installed library source, real network and
  abort semantics, and the real database.
- Before reporting, check that callers, middleware, schemas, types, locks, or config do not already
  enforce the invariant. State what could not be verified.

## Estimate for each finding

- Location: file and line, or the named artifact.
- One sentence on what goes wrong for a real person, and how often.
- Impact: data loss, data owned by the wrong user, a stuck or broken flow, wasted work, maintenance
  cost, or cosmetic.
- Whether retrying recovers it, or not applicable.
- Whether the change introduced it or it was there before.
- The smallest fix, its cost, and whether it adds permanent complexity.
- Severity: P1 for data loss, a security or integrity hole, or a broken core flow; P2 for a real bug
  with limited reach or a workaround; P3 for minor issues and cleanup.

## Decision rule

- Fix when a real person can hit it and the fix is cheap.
- When the fix costs more than the problem, accept the trade-off: users may live with an occasional
  inconvenience, for now or for good.
- Fix cosmetic and minor findings when cheap.
- The lead's assessment decides priority. A reviewer's severity label does not.
- Check that each proposed fix is necessary. Reviewers tend to overengineer.
- A behavior guarded by a test or explained by a comment is deliberate until shown otherwise.
- The report lists every skipped finding, accepted trade-off with what users lose, deferred item,
  and any other call the owner might question, each with its reason. The owner can override any
  decision.

## Fixing

- Fix the root cause once at its shared owner, not per caller. No workarounds.
- Reproduce a bug with a failing check before fixing it, when a check can show it.
- Before a fix, read the tests and comments that guard the behavior being changed.
- After a fix, run the tests that cover the changed behavior in every module that uses it, not only
  the nearest one.
- If a fix turns out wrong, undo it by hand instead of patching around it.
- Remove obsolete paths instead of adding compatibility layers, unless supported persisted data, a
  public contract, a staged rollout, or an explicit requirement needs them.
- Outside the change and what it touches, report instead of fixing.
- When a fixed failure comes back in the next round, stop patching it: cut it, simplify it once, or
  ask the owner.
- Keep guard tests minimal: the key cases, not every combination.

## Stopping

- Stop after two consecutive clean rounds. A round is clean when it has no finding that the decision
  rule says to fix, apart from cosmetic and minor ones. When the change itself is a cleanup, cleanup
  findings count.
- A round with a real finding is not clean, even after the fix. An owner edit between clean rounds
  restarts the count.
- When the same kind of finding keeps coming, the change has too much surface. Propose cutting it
  instead of adding guards.
- If the lead fixed anything after the last clean round, that round did not see it. Before the full
  gate, two reviewers of different models, working independently, check only those fixes and what
  they touch. This check is not a round. Its cosmetic and minor findings go to the owner's report
  unfixed, so the loop can end. Any other finding the decision rule says to fix restarts the count
  of clean rounds.

## Verification

- Between rounds, run only targeted checks.
- Run the project's full gate, such as the full test suites, the build, and the end-to-end tests,
  once at the end, after the stop. A failure caused by the change reopens the loop, and the gate
  runs again after the next stop.
- Run heavy jobs one at a time.
- Report which checks ran and which could not.

## Boundaries

- Never stage, unstage, commit, or push during a review loop unless the owner asks.
