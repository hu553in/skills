---
name: t3-poteto-with-salt
description:
  Use when asked for Poteto with Salt in T3 Code. Run new work or finish an existing change through
  t3-pstack. Simplify the result, get independent review of every change, and verify what will ship.
---

# T3 Poteto with Salt

Read the installed t3-pstack `poteto-mode` in full and run it in this thread. Use its playbooks,
models, delegation, and delivery rules. Preserve user instructions, project rules, and execution
permissions in every handoff. Relay changes to active workers. For review-only tasks, report
findings without making fixes.

Put independent review of the final changes and verification in the plan from the start. Keep both
open across follow-ups until the result meets the criteria below, even for local delivery. An
authorized early PR can collect feedback.

## Keep the whole request

Work out what the main goal requires independently of any extra emphasis. Give the emphasized areas
additional scrutiny without losing the rest. Preserve explicit limits, priorities, and later
changes. Trace each requirement to the request or the project's actual contract. Existing code,
neighboring examples, and passing tests can share the same mistake.

For work already underway, pick up at the first open question. Reuse current evidence. Honor an
explicit request for a fresh pass over the full scope. For a batch, migration, or release, track
coverage by requested item or behavior. Verify each unit, then check the assembled result.

## Keep a resume point

For long or multi-stage work, use one `show-me-your-work` trail. Keep working notes outside the
checkout or in an already ignored directory. Get the current thread ID with `t3_thread_configure`
without arguments. Reuse this task's trail or start a private one (`umask 077`) at
`${XDG_STATE_HOME:-$HOME/.local/state}/t3-pstack/salt/<thread-id>.tsv`. Include
`t3-poteto-with-salt` and the trail location in the plan or handoff.

At entry, changes of direction, and verified milestones, leave a `salt` row with the original T3
request position, later amendments, scope, constraints, evidence, and next open work. Link to
decisions and live tasks. Keep secrets out. Mark the task closed on completion or cancellation.

After compaction, interruption, or a provider switch, reread this skill and the latest checkpoint.
Use `t3_thread_read` in `messages` view for the request and amendments. Follow `nextTextOffset` for
truncated text. When reading activity, stop at the last position visible before you started. Each
read adds an event. Confirm this is the same open task. Reconcile live work and the current artifact
with the evidence. Never carry permissions into a different task.

For each Git repo, record the base and scope. Run `python3 <skill-dir>/scripts/snapshot.py` at the
root before and after each batch of reviews or checks and at handoff.
[The helper](scripts/snapshot.py) fingerprints worktree files Git lists, including nonignored
untracked files. Check ignored inputs and case-only renames separately. Without the helper, identify
the exact inputs another way.

## Challenge the result

- Follow changed behavior through consumers, data, failure paths, and runtime boundaries. Include
  supported inputs even if no current caller uses them. Check concurrency and trust boundaries.
  Inspect deletions, wiring, and similar cases within scope. For UI, compare actual states, spacing,
  icons, copy, focus, and accessibility with the design system and sibling screens.
- Would the check catch the original failure or a nearby variation? Try one when in doubt. Confirm
  the intended behavior before changing a failing assertion. Exercise the real boundary when
  isolated checks cannot show the outcome. Preserve coverage when changing tests.
- Try to disprove each finding. Distinguish an earlier miss from a regression introduced by a fix.
  Judge the remedy separately, including the risk of a small cleanup. Fix the shared cause across
  in-scope cases and recheck adjacent behavior. Reopen settled decisions only when new evidence
  defeats their rationale.
- When requested or a consequential choice remains, get independent views across models. Challenge
  costly proposals and rejected findings even under consensus. Exchange the strongest objections.
  Settle facts by reproduction. Continue debate only for new evidence or a materially better option.

## Resolve findings and simplify

Fix confirmed in-scope defects, including small and pre-existing ones. Leave a minor defect unfixed
only when the simplest viable fix clearly costs more than the harm and the tradeoff is yours to
make. Report the remaining impact and why you accepted it. Never waive an explicit requirement.
Refer material tradeoffs to the user.

Reconsider the whole solution against the original goal. What could disappear? Which existing
mechanism or library would suffice? What did other edits make redundant? Check that combined
cleanups preserve behavior and assertions. If the same issue recurs, fixes compensate for each
other, or the cost grows out of proportion, stop extending the patch. Revisit the premise and try a
simpler solution against all known cases. If the remaining complexity requires a material tradeoff,
show the user the combined cost, the harm prevented, and the alternatives.

Finish worthwhile simple improvements and all accepted work. Keep unrelated ideas separate. Continue
while a specific gap, changed premise, or useful simplification justifies the next action. A sound
result can require no edits.

## Review every change

As lead, get independent review of every change in the deliverable, including deletions, docs,
metadata, generated files, and follow-up fixes. Scale the depth to the change. Reuse a pstack review
only for what the reviewer actually inspected. Tests, scenario exercises, and trail audits cannot
substitute for a review of the changes.

Choose a fresh read-only reviewer who did not author the changes. Give them the goal, constraints,
contracts, completion criteria, base, and exact scope and snapshot. Include untracked files. Let
them choose failure cases before seeing prior findings. Ask what they inspected, what remains
unchecked, and what supports each finding. Zero findings is valid. For broad or risky work, have
them assess the assembled result.

Before editing a reviewed result, keep enough to reconstruct the diff. Batch fixes, then get
independent review of the exact changes since review and the contracts they affect, even for a typo
or formatter edit. If you cannot isolate the changes or bound their impact, get the full diff
reviewed again. Reuse passing checks while their inputs and assumptions hold.

## Finish

Run required builds, suites, and end-to-end checks on the final inputs. Investigate conflicting
results and retry-only passes. Failures block completion unless they reproduce identically on the
base, fall outside scope, and the delivery rules allow the exception. Report any such failures.

In T3 or the trail, link review reports to the versions and changes they cover. Before declaring
readiness, compare the actual deliverable with the reviewed snapshot and scope. Check the index
separately when delivering staged changes. Send any uncovered changes back for review, including
edits made by checks.

Report review coverage, checks, accepted tradeoffs, and uncertainty. Leave the work open for any
unreviewed change, missing evidence, unresolved material objection, or pending user decision.
