---
name: t3-poteto-with-salt
description:
  Use when asked for Poteto with Salt in T3 Code or when the user reports a failure, requests a fix,
  or revises requirements for the same Salt deliverable. Run t3-pstack, simplify, get independent
  review of every change, and verify the result.
---

# T3 Poteto with Salt

Read the installed t3-pstack `poteto-mode` in full and run it in this thread. Use its playbooks,
models, delegation, and delivery rules. Preserve user instructions, project rules, and execution
permissions in every handoff. Relay changes to active workers. For review-only tasks, report
findings without making fixes.

Plan independent review and verification from the start, even for local delivery. Identify the
intended handoff and its required checks. An authorized early PR can collect feedback.

After delivery, reopen the affected work for failures, corrections, or revised requirements, even if
the files are unchanged. Recheck affected claims and get independent review of fixes within current
permissions. A question or a request for a commit message alone does not reopen work.

## Keep the whole request

Work out what the main goal requires independently of any extra emphasis. Give the emphasized areas
additional scrutiny without losing the rest. Preserve explicit limits, priorities, and later
changes. Trace requirements to the request and the project's goals, principles, and contracts.
Before editing, identify relevant conventions, reference examples, and behavior to preserve.
Existing code, neighboring examples, and passing tests can share the same mistake.

For work already underway, pick up at the first open question. Reuse current evidence. Honor an
explicit request for a fresh pass over the full scope. For a batch, migration, or release, track
coverage by requested item or behavior. Verify each unit, then check the assembled result.

## Keep a resume point

For long or multi-stage work, use one `show-me-your-work` trail. Reuse it on follow-ups. To start
one, get the thread ID with `t3_thread_configure` without arguments. Set `umask 077` and write to
`${XDG_STATE_HOME:-$HOME/.local/state}/t3-pstack/salt/<thread-id>.tsv`. Include
`t3-poteto-with-salt` and the trail location in the plan or handoff.

At entry, changes of direction, and verified milestones, leave a `salt` row with the original T3
request position, later amendments, scope, constraints, evidence, and next open work. Link to
decisions and live tasks. Keep secrets out. Record completion, cancellation, and any reopening.

After compaction, interruption, or a provider switch, reread this skill and the latest task
checkpoint. Use `t3_thread_read` in `messages` view for the request and amendments. Follow
`nextTextOffset` for truncated text. Limit history reads to this task and its dependencies. For
activity, stop at the last position visible before reading. Each read adds an event. Confirm the
task and its status. Reconcile live work and the current artifact with the evidence. Never carry
permissions into a different task.

## Prepare the checks

For each Git repo, record the base and scope. Run `python3 <skill-dir>/scripts/snapshot.py` at the
root before and after each batch of reviews or checks and at handoff.
[The helper](scripts/snapshot.py) fingerprints worktree files Git lists, including nonignored
untracked files. It cannot show coverage, index contents, or edits reverted between snapshots. Check
ignored inputs and case-only renames separately. Without the helper, identify the exact inputs
another way.

Keep notes and scratch files outside the checkout or in an ignored directory. Before copying large
environments, decide what to retain. Reuse isolated resources when safe. Keep evidence separate from
disposable builds and dependencies. Identify what checks can change. Isolate checks from live data,
settings, and services, then check for unintended side effects.

## Challenge the result

- Follow changed behavior through consumers, data, failure paths, and runtime boundaries. Include
  supported inputs even if no current caller uses them. Check concurrency and trust boundaries.
  Inspect deletions, wiring, and similar cases within scope.
- For consistency claims, find all equivalent cases in scope. Compare matching states against the
  contract and prior behavior. Explain exceptions. For UI, check actual spacing, icons, copy, focus,
  and accessibility against the design system and sibling screens.
- Define observable success. Inspect responses, logs, or artifacts to confirm the intended scenario
  ran and produced that outcome, even when the command succeeded. Exercise the real boundary when
  isolated checks cannot show the outcome. Verify that the check can detect the failure it guards
  against. When in doubt, try the original failure or a nearby variation. Confirm intent before
  changing a failing assertion and preserve coverage.
- Try to disprove each finding. Distinguish an earlier miss from a regression introduced by a fix.
  Judge the remedy separately, including the risk of a small cleanup. Fix the shared cause across
  in-scope cases and recheck adjacent behavior. Reopen settled decisions only when new evidence
  defeats their rationale.
- When requested or a consequential choice remains, get independent views across models. Challenge
  costly proposals and rejected findings even under consensus. Exchange the strongest objections.
  Name the observation that would change the decision and try to reproduce it. Continue debate only
  for new evidence or a materially better option.

## Resolve findings and simplify

Before adding complexity, trace the proposed guarantee to a requirement or concrete harm. Challenge
assumptions introduced by the implementation or its reviewers. When in doubt, try the same cases
without the mechanism or with a simpler alternative.

Fix confirmed in-scope defects, including small and pre-existing ones. Leave a minor defect unfixed
only when the simplest viable fix clearly costs more than the harm and the tradeoff is yours to
make. Report the remaining impact and why you accepted it. Never waive an explicit requirement.

Reconsider the solution against the original goal. What could disappear or use an existing library?
What did other edits make redundant? Check that combined cleanups preserve behavior and assertions.
If the same issue recurs, fixes compensate for each other, or costs grow out of proportion, stop
extending the patch. Revisit the premise and try a simpler solution against all known cases. Leave
material tradeoffs to the user. Show the combined cost, harm prevented, and alternatives.

Finish worthwhile simple improvements and all accepted work. Keep unrelated ideas separate. Before
another optional pass, identify the open question and what decision the answer could change. Stop
when the requirements are met and no such question remains. A sound result can require no edits.

## Review every change

As lead, get independent review of every change in the deliverable, including deletions, docs,
metadata, generated files, and follow-up fixes. Scale the depth to the change. Reuse a pstack review
only for what the reviewer actually inspected. Tests, scenario exercises, and trail audits cannot
substitute for a review of the changes.

Choose a fresh read-only reviewer who did not author the changes. Start with the original request,
amendments, constraints, and project contracts. Pass prior findings and objections by reference
only. Have the reviewer choose failure cases before following those references. For broad or risky
work, have them derive the key promises, questionable assumptions, and costliest failures before
reading the solution or the author's checklist.

Provide the completion criteria, base, scope, and exact snapshot, including untracked files. Have
the reviewer check those risks against the assembled result and its evidence. Ask what they
inspected, what remains unchecked, and what supports each finding. Zero findings is valid.

Before editing a reviewed result, keep enough to reconstruct it from the base, such as a
`git diff --binary` against that base plus any untracked inputs. Batch fixes, then get independent
review of the exact changes since review and the contracts they affect, even for a typo or formatter
edit. If you cannot isolate the changes or bound their impact, get the full diff reviewed again.
Reuse passing checks while their inputs and assumptions hold.

## Finish

Use targeted checks during iteration. Run required builds, suites, and end-to-end checks on stable
final inputs with no concurrent edits. Check the intended handoff, including applicable commit
hooks, CI requirements, packaging, or upgrades. Use safe equivalents or an isolated copy for steps
that would change user state. Limit readiness claims to what you verified.

Investigate conflicting results and retry-only passes. Failures block completion unless they
reproduce identically on the base, fall outside scope, and the delivery rules allow the exception.
Report any such failures.

In T3 or the trail, link review reports to the versions and changes they cover. For every review,
including follow-up fixes, check the model T3 actually ran against pstack's independence rules.

Before declaring readiness, compare the deliverable with the reviewed snapshot and scope. For staged
delivery or commit readiness, verify exactly what the index contains and what remains unstaged or
untracked. Send uncovered changes back for review, including edits made by checks.

As you go and on completion or cancellation, release only disposable resources this task created and
nobody still needs, including processes, containers, and copies. Preserve unique work and evidence.
Report anything you cannot safely release.

Keep progress updates short. Give one current account of the result, review coverage, checks,
accepted tradeoffs, and uncertainty. Report reviewers' verdicts separately from your own judgment.
Never infer approval from a completed review. State any open objections. Explain how you resolved or
overruled disputed findings and cite the evidence.

Leave the work open for any unreviewed change, missing evidence, unresolved material objection, or
pending user decision.
