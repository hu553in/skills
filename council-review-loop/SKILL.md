---
name: council-review-loop
description:
  Run a council review loop with at least two independent reviewer models and one lead who verifies
  findings and applies fixes until two consecutive clean rounds and a passing gate on one snapshot.
---

# Council review loop

## Start

Run only when the owner asks for the loop. Stop immediately on request. You lead and make the fixes
in the working tree. Preserve unrelated changes. Leave the Git index, commits, and remotes untouched
unless explicitly asked.

Use the owner's scope, by default the commits under review plus all uncommitted changes. Include
every loop fix. The snapshot is the working-tree content in scope, including non-ignored untracked
files, so staging alone changes nothing. Recheck its hash before counting a round or gate and
restart with zero clean rounds and no gate result if the snapshot changed.

Keep one scratch file per loop outside the repository. Record the scope, base commit, initial lines
added and deleted against the base (count untracked text as added), snapshot hash and command, clean
count, actual models and outcome per round, batches, and gate result. Keep one entry per cause with
the decision, reason, and each attempt's round, location, and approach. Update after every round,
batch, and gate. Hand off the path and read the file first on resume.

## Review each round

Give fresh reviewers the same snapshot, goal, scope, prior decisions and reasons, fixes, and
relevant installed review skills. Reviewers work independently, make no edits, and may run targeted
checks only. Keep reports separate until all finish.

Require complete reviews from at least two distinct models actually run, allowed by the owner and
host. Keep completed reviews from this round for this snapshot. Retry each missing review needed for
quorum once within those limits with a fresh reviewer. Without quorum, stop incomplete and report
the gap.

- Inspect the whole scope every round, including fixes, deletions, tests, docs, and comments. Trace
  callers, renames, wiring, shared owners, persisted data, versions, trust boundaries, races, and
  failure paths.
- Compare UI with the design system and sibling screens even without CSS changes. Check copy,
  spacing, layout, loading, Suspense boundaries, fallbacks, errors, empty states, and focus.
- Flag regressions, duplication, needless complexity, replaceable custom code, and tests that cannot
  fail on real defects. Review how prior decisions were implemented. Reopen a decision only with
  evidence that defeats its reason.
- Check existing safeguards. Prove each finding with real code, installed library source, or a run.
  Cite precedent for standards. Give each finding's location, reachable scenario, impact, whether
  new or pre-existing, proof, and smallest fix. Name coverage gaps. Zero findings is valid.

## Decide and fix

Finish investigating before deciding. Verify each decision against code or a run, including declines
and deletions. Group findings by root cause. Choose **Fix now** for every in-scope instance or
**Won't fix** with the reason and cost to users.

Fix material in-scope defects, including pre-existing ones, security and integrity failures, broken
or degraded flows, and UI departures from the design system or sibling screens. Decline nits unless
the owner asked for cleanup, in which case decide each repeated pattern as a whole. Report
out-of-scope findings. Edit outside scope only to fix a proven in-scope cause at its shared owner.

Before writing custom code or declining a costly fix, try deletion or simplification first, then
native APIs or the standard library, a project helper, and finally a maintained library, even one
not installed. Fix each cause once at its shared owner. Rethink that owner when patches cluster.
Preserve each sibling's contract, such as `<button>` versus `<span role="button">`.

Count all edits from one round or gate, including automatic edits and repairs, as one batch. Count
every attempt per cause, even within a batch. Replace failed approaches. Stop before a third attempt
on one cause or a fourth batch overall. Report unresolved causes and what to cut.

Read guarding tests and comments before editing. Reproduce failures when possible. Keep tests
minimal and behavioral. Run targeted checks across affected consumers on the real runtime (including
affected browser engines for UI). For stale or contradictory results, rerun uncached and verify the
test fails with the fix broken.

After each batch, reread the full diff against the base. Justify each new file, mock, script,
dependency, or binary asset in its cause's entry. If growth in added lines exceeds the original diff
size (initial additions plus deletions), justify the growth in the scratch file. Simplify or undo
unjustified work by hand even when tests pass. Start a fresh round.

## Finish

A clean round changes nothing and leaves no **Fix now** findings.

After the first clean round on each snapshot, run the full project gate (build, full suites, and
end-to-end tests), one heavy job at a time. Investigate failures and tests that pass only on retry,
and send defects through the same triage. The gate passes only when every required check ran and
every remaining failure is proven identical on the base and outside scope. If a required check
cannot run or a blocker cannot be fixed, stop incomplete and report the gap.

Finish after two consecutive clean rounds and a passing gate on the same snapshot. Report the
snapshot, rounds, models, fixes, all declines and reasons, checks, gaps, and scratch file path.
