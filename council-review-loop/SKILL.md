---
name: council-review-loop
description: Run independent reviews and fixes only when the owner requests a council review loop.
---

# Council review loop

## Set up

Stop on request. Preserve unrelated work. Leave the Git index, commits, and remotes untouched unless
explicitly authorized.

Honor the owner's model assignments and delegation. If several permitted assignments remain, ask
once for all unresolved roles using role criteria (strongest lead, two strongest distinct reviewers,
and optional lighter models for bounded mechanical edits under quota pressure). List available host
models only as an unranked menu. Never invent rankings. Skip benchmark searches unless requested.

Pin the base commit and scope. Default to the reviewed commits plus all uncommitted changes. Include
every fix. Run [the state helper](scripts/council_state.py) via
`python3 <skill-dir>/scripts/council_state.py BASE hash [-- PATH ...]` for the current snapshot `H`,
with optional `-- PATH ...` as literal repository-relative paths. Staging or unstaging preserves `H`
when the effective content, file modes, and reviewed file set stay the same. Without Python, require
equivalent snapshot and Delta evidence or stop incomplete.

Keep one private scratch directory outside the repo. Log scope, command, phase, hashes, round IDs,
actual models, coverage, decisions, queue, edits, and checks. Resume from it. Count each round ID
once. Check `H` on resume, before edits, around reviews and checks, and at finish. On unexpected
drift, scope changes, or lost evidence, discard credit and the queue, preserve history, and restart
at Fast.

## Judge findings and fixes

Apply the same skepticism to every finding and patch, regardless of model or role, including your
own. A real defect can have a bad proposed fix. Group by cause. Try to disprove each claim against
the contract, safeguards, installed code, or a reproduction. Judge the remedy separately. Record
evidence, decision, and cost. Reopen a decision only when new evidence defeats its rationale.

- **P0-P2** covers proven in-scope defects, including pre-existing ones and supported inputs without
  callers. Include behavior, accessibility, design standards, security, integrity, and test coverage
  or reliability. Fix by default. Allow `Won't fix` for minor risks only when the simplest viable
  repair's complexity, fragility, or blast radius clearly outweighs user impact. Record residual
  harm. Refer material trade-offs to the owner. Report out-of-scope issues. Resolve uncertainty
  before counting results.
- **P3+** covers worthwhile cleanup that preserves contracts, exercised states, and assertions in
  combination. A declined defect stays a defect. No decline waives a required check.

Fix the first wrong decision at its shared owner across all in-scope instances. Preserve sibling
contracts. Prefer deletion or simplification, then native APIs or stdlib, installed dependencies
verified against their actual docs and API, existing project helpers, then a maintained new library.
Weigh added bundle size, transitive dependencies, and upkeep against fragile logic removed. Justify
custom code or a costly decline against the simplest viable alternative.

Stop extending an approach when the original case still fails, a sibling breaks, or a branch would
compensate for an earlier patch, even after a rename. Identify the assumption the counterexample
disproves. Show how a replacement covers every known case before editing again, or stop incomplete
with evidence and options.

Stop extending a component when successive fixes across rounds make it disproportionately complex
for its role. Simplify or replace it if you can eliminate the excess complexity while preserving the
full contract. Otherwise, show the owner the combined cost and the harm prevented. Wait for the
owner to decide whether to accept the cost, narrow the contract, or replace or remove the component.

Delegate only bounded edits with clear ownership and acceptance checks. Inspect every batch and
affected contract yourself. Verify behavior on affected runtimes and browsers. Resolve conflicting
results with uncached checks and show that relevant tests catch the defect.

## Review independently

Give fresh read-only reviewers the same snapshot, scope, goal, fixes, and reasoned decisions. Allow
targeted checks only. Keep reports separate until everyone finishes. Each reviewer must cover the
entire round even after finding defects. For large diffs, use `manifest` in opposite orders
(`manifest` and `manifest --reverse` for Full; `manifest --since-s DIR --expect-s S` and
`manifest --since-s DIR --expect-s S --reverse` for Delta) and swap directions on the second Full.
Require covered IDs and gaps. Incomplete coverage cannot count.

Trace callers, siblings, wiring, data, races, trust boundaries, and failures. Compare UI states,
copy, layout, and focus with the design system and sibling screens. Challenge tests, duplication,
and custom code. Report location, scenario, impact, origin, proof, and smallest fix. Zero findings
is valid.

Require complete reports from at least two distinct authorized models per round on one hash. Keep
valid reports. Retry each missing review once with a fresh reviewer. Stop incomplete without quorum.

## Run the loop

Start at Fast. A round that confirms any new P0-P2 never earns clean credit, even if declined. When
fixing a P0-P2, include applicable queued cleanup. After every edit batch, including automatic
edits, discard Delta and Gate and return to Fast. Retain the Full pair only across proven P3+ edits;
any edit before the pair resets the Full count to zero.

1. **Fast.** Run type checks, lint, affected tests, and known flaky cases. Reuse passes on identical
   inputs. Without a Full pair, go to Full. With a pair, go to Gate if `H` equals `S`, otherwise
   Delta.
2. **Full.** Review every change, including deletions, renames, tests, docs, and comments. Queue
   accepted P3+ without editing. Require two complete blocker-free rounds on one hash to catch
   single-pass omissions. Save that hash as `S` with `hash --save-s DIR` and enter Polish.
3. **Polish.** Recheck and apply the queue together. With changes, return to Fast; with no changes,
   go to Gate.
4. **Delta.** Review all of `diff-since-s DIR --expect-s S` and affected contracts. Complete
   unfinished accepted work. Defer new optional ideas to the report. One complete blocker-free round
   without edits leads to Gate.
5. **Gate.** Run the full build, suites, and end-to-end checks serially on `H`.

Investigate failures and retry-only passes. Retry interrupted jobs on unchanged inputs. Fix pure
formatting as P3+. Exempt only failures proven identical on the base and outside scope. Stop
incomplete on unresolved blockers, missing required checks, or missing owner decisions.

Finish only after two clean Full rounds on `S`, a clean Delta when `H` differs, and a passing Gate
on `H`. Report hashes, rounds, models, fixes, declines with reasons, checks, exceptions, gaps, and
the log path. Ask which remaining optional changes to apply and offer to remove the scratch
directory.
