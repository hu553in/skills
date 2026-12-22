"""Deterministic, read-only Git snapshot helper for council-review-loop.

Computes a snapshot hash, numbered file manifest, and saved-S delta against a
base commit without mutating the repository's Git index, commits, or worktree.

Non-goals (intentionally out of scope to keep this helper small and native):
- Running ``git gc --prune=now`` between ``hash --save-s`` and ``diff-since-s``.
- First-time ``git-lfs`` initialization mutating repo config/hooks on clean filters.
- Unstaged case-only directory renames (``mv dir DIR`` without ``git mv``) under
  scoped paths, hostile/unreadable scratch directories, or nested submodules with
  ``submodule.<name>.ignore=all``.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

SCHEMA_VERSION = 2
SNAPSHOT_FILE = "s-snapshot.json"
OBJECTS_DIR = "s-objects"
GIT_LOCAL_ENV = frozenset(
    {
        "GIT_DIR",
        "GIT_WORK_TREE",
        "GIT_COMMON_DIR",
        "GIT_INDEX_FILE",
        "GIT_OBJECT_DIRECTORY",
        "GIT_ALTERNATE_OBJECT_DIRECTORIES",
        "GIT_PREFIX",
    }
)
GIT_STRIP_ENV = frozenset(
    {
        "GIT_CONFIG",
        "GIT_LITERAL_PATHSPECS",
        "GIT_GLOB_PATHSPECS",
        "GIT_NOGLOB_PATHSPECS",
        "GIT_ICASE_PATHSPECS",
        "GIT_DIFF_OPTS",
        "GIT_EXTERNAL_DIFF",
        "GIT_TEXTCONV",
    }
)
GIT_SAFE_CONFIG = (
    "core.quotePath=false",
    "core.safecrlf=false",
    "core.splitIndex=false",
    "core.fsmonitor=false",
    "core.ignoreStat=false",
    "status.showUntrackedFiles=all",
    "advice.addEmbeddedRepo=false",
)


def rmtree_writable(path: Path) -> None:
    if not os.path.lexists(path):
        return

    def on_err(func, target, _exc):
        os.chmod(target, 0o700)
        func(target)

    kw = {"onexc": on_err} if sys.version_info >= (3, 12) else {"onerror": on_err}
    shutil.rmtree(path, **kw)


def with_alt_objects(
    base_env: dict[str, str],
    obj_dir: Path,
    alternates: list[Path],
    index_file: Path | None = None,
) -> dict[str, str]:
    obj_dir.mkdir(parents=True, exist_ok=True)
    env = dict(base_env)
    if index_file is None:
        env.pop("GIT_INDEX_FILE", None)
    else:
        env["GIT_INDEX_FILE"] = str(index_file)
    env["GIT_OBJECT_DIRECTORY"] = str(obj_dir)
    alts = [
        f'"{str(p).replace(chr(92), chr(92) * 2).replace(chr(34), chr(92) + chr(34))}"'
        if os.pathsep in str(p) or str(p).startswith('"')
        else str(p)
        for p in alternates
    ]
    if existing := base_env.get("GIT_ALTERNATE_OBJECT_DIRECTORIES"):
        alts.append(existing)
    env["GIT_ALTERNATE_OBJECT_DIRECTORIES"] = os.pathsep.join(alts)
    return env


def run_git(
    repo: Path,
    args: list[str],
    *,
    env: dict[str, str],
    stdin: bytes | None = None,
    extra_config: tuple[str, ...] = (),
) -> bytes:
    cmd = ["git", "-C", str(repo)]
    for kv in (*GIT_SAFE_CONFIG, *extra_config):
        cmd.extend(("-c", kv))
    cmd.extend(args)
    try:
        proc = subprocess.run(
            cmd, input=stdin, capture_output=True, check=False, env=env
        )
    except FileNotFoundError as error:
        raise SystemExit(f"git is not available: {error}") from error
    if proc.returncode != 0:
        detail = proc.stderr.decode("utf-8", errors="replace").strip()
        raise SystemExit(f"git {' '.join(args)} failed: {detail or proc.returncode}")
    return proc.stdout


def resolve_repo(
    repo_arg: Path | None, base_arg: str
) -> tuple[Path, Path, Path, str, dict[str, str]]:
    start = repo_arg if repo_arg is not None else Path.cwd().resolve()
    if not start.is_dir():
        raise SystemExit(f"Repository path is not a directory: {start}")
    drop = GIT_STRIP_ENV | (GIT_LOCAL_ENV if repo_arg is not None else frozenset())
    env = {k: v for k, v in os.environ.items() if k not in drop}
    env.update(
        {
            "LC_ALL": "C",
            "GIT_OPTIONAL_LOCKS": "0",
            "GIT_NO_REPLACE_OBJECTS": "1",
            "GIT_NO_LAZY_FETCH": "1",
        }
    )
    out = run_git(
        start,
        [
            "rev-parse",
            "--path-format=absolute",
            "--show-toplevel",
            "--is-inside-work-tree",
            "--git-common-dir",
            "--git-path",
            "objects",
        ],
        env=env,
    ).decode("utf-8", errors="surrogateescape")
    lines = out.splitlines()
    if len(lines) != 4 or lines[1] != "true":
        raise SystemExit(f"Not inside a Git work tree: {start}")
    repo_root, common_dir, repo_objects = (
        Path(lines[0]).resolve(),
        Path(lines[2]).resolve(),
        Path(lines[3]).resolve(),
    )
    base_oid = (
        run_git(
            repo_root,
            ["rev-parse", "--verify", "--end-of-options", f"{base_arg}^{{commit}}"],
            env=env,
        )
        .decode("ascii")
        .strip()
    )
    return repo_root, common_dir, repo_objects, base_oid, env


def normalize_scope(raw_paths: list[str]) -> tuple[str, ...]:
    normalized: set[str] = set()
    for raw in raw_paths:
        if not raw or "\x00" in raw:
            raise SystemExit(f"Invalid scope path: {raw!r}")
        cand = raw.replace("\\", "/") if os.name == "nt" else raw
        if cand.startswith("/"):
            raise SystemExit(f"Scope path must be repository-relative: {raw!r}")
        parts: list[str] = []
        for part in cand.split("/"):
            if part == "..":
                raise SystemExit(f"Scope path escapes repository root: {raw!r}")
            if part not in ("", "."):
                parts.append(part)
        normalized.add("/".join(parts))
    return () if "" in normalized else tuple(sorted(normalized))


def parse_raw_diff(raw: bytes) -> list[tuple[str, str, str, str]]:
    parts = raw.split(b"\x00")
    entries: list[tuple[str, str, str, str]] = []
    idx = 0
    while idx < len(parts):
        header = parts[idx]
        idx += 1
        if not header:
            continue
        if idx >= len(parts):
            raise SystemExit("Malformed git diff-tree output.")
        path = os.fsdecode(parts[idx])
        idx += 1
        fields = header.decode("ascii").lstrip(":").split()
        if len(fields) != 5:
            raise SystemExit(f"Unexpected git diff-tree header: {header!r}")
        entries.append((path, fields[4], fields[1], fields[3]))
    return sorted(entries, key=lambda item: item[0])


def read_stage_entries(
    repo_root: Path, env: dict[str, str], scope: tuple[str, ...]
) -> tuple[bytes, set[str]]:
    raw = run_git(
        repo_root,
        ["--literal-pathspecs", "ls-files", "--stage", "-z", "--", *scope],
        env=env,
    )
    gitlinks: set[str] = set()
    for entry in raw.split(b"\x00"):
        if b"\t" not in entry:
            continue
        meta, raw_path = entry.split(b"\t", 1)
        mode, _oid, stage = meta.split(b" ")
        path = os.fsdecode(raw_path)
        if stage != b"0":
            raise SystemExit(f"Unmerged index entry in scope: {path}")
        if mode == b"160000":
            gitlinks.add(path)
    return raw, gitlinks


def diff_trees(
    repo_root: Path, left: str, right: str, scope: tuple[str, ...], env: dict[str, str]
) -> list[tuple[str, str, str, str]]:
    raw = run_git(
        repo_root,
        [
            "--literal-pathspecs",
            "diff-tree",
            "-r",
            "--raw",
            "--no-renames",
            "--no-abbrev",
            "--ignore-submodules=none",
            "-z",
            left,
            right,
            "--",
            *scope,
        ],
        env=env,
    )
    return parse_raw_diff(raw)


def snapshot_worktree(
    repo_root: Path,
    scope: tuple[str, ...],
    base_env: dict[str, str],
    obj_dir: Path,
    alternates: list[Path],
) -> tuple[str, dict[str, str]]:
    for entry in run_git(
        repo_root,
        ["--literal-pathspecs", "ls-files", "-v", "-z", "--", *scope],
        env=base_env,
    ).split(b"\x00"):
        if entry.startswith((b"S ", b"s ")):
            raise SystemExit(
                f"Unsupported skip-worktree entry in scope: {os.fsdecode(entry[2:])}"
            )
    seed_bytes, allowed_gitlinks = read_stage_entries(repo_root, base_env, scope)

    with tempfile.TemporaryDirectory(prefix="council-index-") as idx_dir:
        idx_root = Path(idx_dir)
        hooks_dir, lfs_dir = idx_root / "hooks", idx_root / "lfs"
        hooks_dir.mkdir()
        lfs_dir.mkdir()
        iso_env = with_alt_objects(base_env, obj_dir, alternates, idx_root / "index")
        extra = (f"core.hooksPath={hooks_dir}", f"lfs.storage={lfs_dir}")

        if seed_bytes:
            run_git(
                repo_root,
                ["update-index", "-z", "--index-info"],
                env=iso_env,
                stdin=seed_bytes,
                extra_config=extra,
            )
        if scope:
            if seed_bytes:
                run_git(repo_root, ["add", "-u"], env=iso_env, extra_config=extra)
            paths = run_git(
                repo_root,
                [
                    "--literal-pathspecs",
                    "ls-files",
                    "-oz",
                    "--exclude-standard",
                    "--",
                    *scope,
                ],
                env=iso_env,
                extra_config=extra,
            )
            if paths:
                run_git(
                    repo_root,
                    [
                        "--literal-pathspecs",
                        "add",
                        "--pathspec-from-file=-",
                        "--pathspec-file-nul",
                    ],
                    env=iso_env,
                    stdin=paths,
                    extra_config=extra,
                )
        else:
            run_git(repo_root, ["add", "-A"], env=iso_env, extra_config=extra)

        _, final_gitlinks = read_stage_entries(repo_root, iso_env, scope)
        for path in sorted(final_gitlinks - allowed_gitlinks):
            raise SystemExit(
                f"Unsupported untracked nested Git repository in scope: {path}"
            )

        dirty = run_git(
            repo_root,
            [
                "--literal-pathspecs",
                "diff-files",
                "--ignore-submodules=none",
                "-z",
                "--",
                *scope,
            ],
            env=iso_env,
            extra_config=extra,
        )
        for path, *_ in parse_raw_diff(dirty):
            raise SystemExit(f"Dirty submodule or unindexed entry in scope: {path}")

        tree_oid = (
            run_git(repo_root, ["write-tree"], env=iso_env, extra_config=extra)
            .decode("ascii")
            .strip()
        )
    return tree_oid, with_alt_objects(base_env, obj_dir, alternates)


def compute_hash(
    base_oid: str, scope: tuple[str, ...], entries: list[tuple[str, str, str, str]]
) -> str:
    h = hashlib.sha256(f"council-state-v{SCHEMA_VERSION}\0{base_oid}\0".encode())
    for prefix in scope:
        h.update(os.fsencode(prefix) + b"\x00")
    h.update(b"\x00")
    for path, status, mode, oid in entries:
        h.update(os.fsencode(path) + f"\0{status}\0{mode}\0{oid}\0".encode("ascii"))
    return h.hexdigest()


def read_snapshot_meta(meta_path: Path) -> dict[str, object]:
    try:
        data = json.loads(meta_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as error:
        raise SystemExit(f"Cannot read {meta_path}: {error}") from error
    if (
        not isinstance(data, dict)
        or data.get("version") != SCHEMA_VERSION
        or not isinstance(data.get("base"), str)
        or not isinstance(data.get("scope"), list)
        or not all(isinstance(x, str) for x in data["scope"])
        or not isinstance(data.get("hash"), str)
        or not isinstance(data.get("tree"), str)
    ):
        raise SystemExit(f"Invalid S snapshot metadata in: {meta_path}")
    return data


def save_s_snapshot(
    save_dir: Path,
    repo_root: Path,
    common_dir: Path,
    repo_objects: Path,
    base_oid: str,
    scope: tuple[str, ...],
    base_env: dict[str, str],
) -> str:
    if any(save_dir.is_relative_to(p) for p in (repo_root, common_dir)):
        raise SystemExit(f"Scratch directory must be outside repository: {save_dir}")
    if save_dir.exists() and not save_dir.is_dir():
        raise SystemExit(f"Scratch path is not a directory: {save_dir}")
    os.makedirs(save_dir, mode=0o700, exist_ok=True)
    final_objects, final_meta = save_dir / OBJECTS_DIR, save_dir / SNAPSHOT_FILE
    if final_meta.exists():
        read_snapshot_meta(final_meta)
    elif final_objects.exists():
        raise SystemExit(
            f"Refusing to overwrite non-snapshot directory: {final_objects}"
        )

    stage_dir = Path(tempfile.mkdtemp(prefix=".council-stage-", dir=save_dir))
    try:
        stage_objects, stage_meta = stage_dir / OBJECTS_DIR, stage_dir / SNAPSHOT_FILE
        s_tree, iso_env = snapshot_worktree(
            repo_root, scope, base_env, stage_objects, [repo_objects]
        )
        s_hash = compute_hash(
            base_oid, scope, diff_trees(repo_root, base_oid, s_tree, scope, iso_env)
        )
        meta = {
            "version": SCHEMA_VERSION,
            "base": base_oid,
            "scope": list(scope),
            "tree": s_tree,
            "hash": s_hash,
        }
        stage_meta.write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
        if os.name == "posix":
            os.chmod(stage_objects, 0o700)
            os.chmod(stage_meta, 0o600)
        rmtree_writable(final_objects)
        stage_objects.rename(final_objects)
        os.replace(stage_meta, final_meta)
        return s_hash
    finally:
        rmtree_writable(stage_dir)


def load_s_snapshot(
    scratch_dir: Path,
    repo_root: Path,
    repo_objects: Path,
    base_oid: str,
    scope: tuple[str, ...],
    base_env: dict[str, str],
    expected_s: str | None,
) -> tuple[str, Path]:
    meta_path, objects_dir = scratch_dir / SNAPSHOT_FILE, scratch_dir / OBJECTS_DIR
    if not meta_path.is_file() or not objects_dir.is_dir():
        raise SystemExit(f"Saved S snapshot is incomplete or missing in: {scratch_dir}")
    data = read_snapshot_meta(meta_path)
    if data["base"] != base_oid or data["scope"] != list(scope):
        raise SystemExit(f"Saved S base/scope mismatch in: {scratch_dir}")
    saved_hash, s_tree = str(data["hash"]), str(data["tree"])
    if expected_s is not None and saved_hash != expected_s:
        raise SystemExit(
            f"Saved S hash {saved_hash} does not match expected {expected_s}."
        )

    verify_env = with_alt_objects(base_env, objects_dir, [repo_objects])
    verified_tree = (
        run_git(
            repo_root,
            ["rev-parse", "--verify", "--end-of-options", f"{s_tree}^{{tree}}"],
            env=verify_env,
        )
        .decode("ascii")
        .strip()
    )
    entries = diff_trees(repo_root, base_oid, verified_tree, scope, verify_env)
    if compute_hash(base_oid, scope, entries) != saved_hash:
        raise SystemExit(f"Saved S snapshot integrity check failed in: {scratch_dir}")
    return verified_tree, objects_dir


def parse_cli(argv: list[str]) -> tuple[argparse.Namespace, list[str]]:
    head, raw_scope = (
        (argv[: argv.index("--")], argv[argv.index("--") + 1 :])
        if "--" in argv
        else (argv, [])
    )

    def non_empty(raw: str) -> str:
        if not raw:
            raise SystemExit("Argument must be non-empty.")
        return raw

    def dir_arg(raw: str) -> Path:
        return Path(non_empty(raw)).resolve()

    parser = argparse.ArgumentParser(prog="council_state.py")
    parser.add_argument("--repo", type=dir_arg)
    parser.add_argument("base", type=non_empty)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("hash").add_argument("--save-s", type=dir_arg)
    pm = sub.add_parser("manifest")
    pm.add_argument("--since-s", type=dir_arg)
    pm.add_argument("--expect-s", type=non_empty)
    pm.add_argument("--reverse", action="store_true")
    pd = sub.add_parser("diff-since-s")
    pd.add_argument("scratch_dir", type=dir_arg)
    pd.add_argument("--expect-s", type=non_empty)

    args = parser.parse_args(head)
    if args.command == "manifest" and args.expect_s and not args.since_s:
        raise SystemExit("--expect-s requires --since-s DIR.")
    return args, raw_scope


def main(argv: list[str] | None = None) -> None:
    args, raw_scope = parse_cli(sys.argv[1:] if argv is None else argv)
    repo_root, common_dir, repo_objects, base_oid, base_env = resolve_repo(
        args.repo, args.base
    )
    scope = normalize_scope(raw_scope)

    if args.command == "hash" and args.save_s is not None:
        print(
            save_s_snapshot(
                args.save_s,
                repo_root,
                common_dir,
                repo_objects,
                base_oid,
                scope,
                base_env,
            )
        )
        return

    left_ref, alternates = base_oid, [repo_objects]
    s_dir = (
        args.since_s
        if args.command == "manifest"
        else getattr(args, "scratch_dir", None)
    )
    if s_dir is not None:
        left_ref, s_objects = load_s_snapshot(
            s_dir, repo_root, repo_objects, base_oid, scope, base_env, args.expect_s
        )
        alternates = [s_objects, repo_objects]

    tmp_dir = Path(tempfile.mkdtemp(prefix="council-obj-"))
    try:
        h_tree, iso_env = snapshot_worktree(
            repo_root, scope, base_env, tmp_dir / OBJECTS_DIR, alternates
        )
        if args.command == "hash":
            print(
                compute_hash(
                    base_oid,
                    scope,
                    diff_trees(repo_root, base_oid, h_tree, scope, iso_env),
                )
            )
        elif args.command == "manifest":
            rows = [
                (i, status, json.dumps(path)[1:-1])
                for i, (path, status, _, _) in enumerate(
                    diff_trees(repo_root, left_ref, h_tree, scope, iso_env), start=1
                )
            ]
            for row_id, status, label in reversed(rows) if args.reverse else rows:
                print(f"{row_id}\t{status}\t{label}")
        else:
            patch = run_git(
                repo_root,
                [
                    "--literal-pathspecs",
                    "diff-tree",
                    "-r",
                    "-p",
                    "--binary",
                    "--no-renames",
                    "--no-ext-diff",
                    "--no-textconv",
                    "--no-color",
                    "--ignore-submodules=none",
                    "--submodule=short",
                    left_ref,
                    h_tree,
                    "--",
                    *scope,
                ],
                env=iso_env,
            )
            sys.stdout.buffer.write(patch)
            sys.stdout.buffer.flush()
    finally:
        rmtree_writable(tmp_dir)


if __name__ == "__main__":
    try:
        main()
        sys.stdout.flush()
    except BrokenPipeError:
        sys.stdout = None
        sys.exit(1)
