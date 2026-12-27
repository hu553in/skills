---
name: repo-fleet-standardization
description: >-
  Audit or standardize one repository, a diff, or a fleet against shared conventions for tooling,
  CI, releases, deployment, docs, and metadata.
---

# Repo fleet standardization

Audits and proposals are read-only. Apply requested fixes in the worktree. Preserve application
code, the index, and unrelated changes. Commit, alter Git history, or change remote state only with
explicit authorization for that operation. Keep secrets out of repository files, evidence, and
reports. Use neutral placeholders for private values.

## 1. Establish scope

Record targets, refs, exclusions, and agreed exceptions. Separate edit targets from read-only peers
and shared sources. Include linked worktrees by request. Read each target's instructions and status.

Limit a narrow pass to the named scope and affected callers and consumers. Use the requested base
and snapshot. Follow renames and deletions. For uncommitted work, inspect in-scope staged changes,
unstaged changes, and untracked files separately.

For a full pass, inventory each repository root with
`git ls-files --cached --others --exclude-standard -z`. Map every path, including hidden files and
nested projects, to its roles or an exclusion reason. Include application files as tooling inputs
even when you cannot edit them.

For full passes, track coverage by repository and role. Include docs and demos, Git and ignore
rules, hooks, governance, dependencies, tools, tests, scripts, builds, packaging, CI, releases, and
deployment. For each row, record the expectation, its source, actual behavior, and evidence.

## 2. Compare the fleet

Choose peers by role even for one repository. A CLI, its website, and its release job can have
different peers. Compare each convention with the shared source and applicable peers, subject to the
user's instructions and project requirements.

Compare who builds, tests, publishes, and deploys, then compare settings, script names, invocations,
flags, and order. Distinguish built-ins from project scripts. Look for missing files, jobs, and
registry entries as well as extra steps, wrappers, and overrides. Report workflow differences even
when changing the process needs separate approval.

- For generated files, synchronized blocks, or shared manifests, read
  [Managed sources](references/managed-sources.md).
- For GitHub metadata, settings, rulesets, tags, or releases, read
  [GitHub metadata](references/github-metadata.md).

For every finding or user correction, check the same behavior across all in-scope projects and entry
points, including equivalents with different names. Record a fix, a justified exception, or an open
issue for each occurrence.

## 3. Check what actually runs

Group inputs by language, project root, and platform. Include native bindings, fixtures, scripts,
benchmarks, and code embedded in workflows or heredocs. For unfamiliar stacks, inspect the installed
tools for useful checks beyond the defaults.

For each formatter, linter, type checker, build, and test runner, list expected inputs it misses.
Use tool file lists or resolve globs and ignores in the actual working directory. Probe ambiguous
cases with a failing example in isolation. Recheck suppressions. Distinguish skipped tests from
missing test cases. A request to check existing code does not imply expanding the test suite.

For each manifest and lockfile, find the step that supplies dependencies on a cache miss, locally
and in each consuming job. Verify implicit installs against the tool version. Account for system
tools and generated inputs before first use.

Compare declared and actual versions of dependencies, tools, and runtimes across platforms. Check
manifests, lockfiles, toolchain files, hooks, images, install scripts, CI, and external builders for
incompatibilities or differences that change results.

Trace checks through local commands, hooks, and CI. Compare the combined jobs per event and platform
with the intended checks. Verify filters and whether failures block the operation. Before removing a
hook check, confirm CI still enforces it.

Follow builds and releases into other repositories and external builders. Compare configured
triggers, watched paths, working directories, commands, permissions, and required secret names with
what each consumer needs. If live settings are unavailable, report the exact unverified setting.

Check claims and examples throughout docs and demos against their implementation. Trace old names
through links, ignore rules, build inputs, and published copies. Compare documented prerequisites
and commands with supported entry points in both directions. Derive changing facts such as the
current version from their source or omit them. Preserve historical data, intentional badges, and
relevant warnings. Keep release-age flags and their environment equivalents in config or automation.

## 4. Make authorized fixes

Standardize where it reduces maintenance or improves a user task. Before adding a toolchain for
helper scripts, check whether an existing runtime can do the job. Prefer built-ins or shared setup
when they cover the required formats and outputs. Compare install cost and compatibility across
platforms. Preserve behavior users and automation rely on. Keep custom solutions for demonstrated
gaps. Remove obsolete calls, setup, config, dependencies, and docs together.

Honor the project's version policy. Check for new releases and do standalone lockfile maintenance
only when requested. Update affected lockfiles when changing manifests.

## 5. Verify and report

Run project checks and exercise changed entry points independently, including nested projects. Test
install and build changes from a cold start. Isolate side effects or use a safe dry run. Check the
full set of expected artifacts with the downstream consumer. For stateful scripts, check reruns and
cleanup after failure.

For a changed shared CI contract, resolve each caller's workflow ref and check the new setup and any
mixed versions that can run during rollout. Record any necessary rollout order.

Review the final diff and affected callers. Reuse results only while inputs and conditions match.
For a full pass, reconcile the matrix with the final inventory. Mark a row checked only after
inspecting every relevant path and accounting for missing inputs. Give a reason for blocked,
excluded, or inapplicable rows. Revisit affected rows after fixes and all rows on a fresh pass.

Report findings or fixes, exceptions, and coverage gaps. Identify the snapshot and distinguish
inspection, local execution, artifact verification, and CI for a commit SHA. Include Git status for
edited repositories. Link large matrices as temporary reports. Add them to a repository only on
request.
