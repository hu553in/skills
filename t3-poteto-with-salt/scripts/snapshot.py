import hashlib
import os
import re
import stat
import subprocess
from functools import cache
from io import DEFAULT_BUFFER_SIZE, BytesIO


def git(*args: str) -> bytes:
    result = subprocess.run(  # noqa: S603 - invokes git with fixed read-only flags
        [  # noqa: S607 - resolves git from PATH
            "git",
            "--no-optional-locks",
            "--no-replace-objects",
            "-c",
            "core.fsmonitor=false",
            "-c",
            "core.untrackedCache=false",
            *args,
        ],
        env={**os.environ, "GIT_NO_LAZY_FETCH": "1"},
        capture_output=True,
        check=False,
    )
    if result.returncode or result.stderr:
        raise SystemExit(os.fsdecode(result.stderr).strip() or "Git failed")
    return result.stdout


def worktree_paths() -> list[bytes]:
    if git("rev-parse", "--is-inside-work-tree", "--show-prefix") != b"true\n\n":
        raise SystemExit("Run snapshot.py at the Git worktree root")

    listing = git("ls-files", "-zt", "--stage", "--cached", "--others", "--exclude-standard")
    paths = set()
    for entry in listing.split(b"\0"):
        if not entry:
            continue
        match = re.fullmatch(rb"(?:\? |H (?:100644|100755|120000) [0-9a-f]+ 0\t)([^\0]+)", entry)
        if not match or match[1].endswith(b"/"):
            raise SystemExit(f"Unsupported Git entry {entry!r}")
        paths.add(match[1])
    return sorted(paths)


# Git can still list tracked children after a symlink replaces their directory.
@cache
def in_tree(directory: bytes) -> bool:
    return not directory or (
        in_tree(os.path.dirname(directory)) and stat.S_ISDIR(os.lstat(directory).st_mode)
    )


TAGS = {"120000": b"l", "100755": b"x", "100644": b"f"}


def _hash_entry(
    path: bytes, kind: str, target: bytes | None, size: int, algorithm: str | None
) -> tuple[bytes, str | None]:
    with BytesIO(target) if target is not None else open(path, "rb") as source:
        blob = hashlib.sha256(TAGS[kind])
        oid = (
            hashlib.new(algorithm, b"blob %d\0" % size, usedforsecurity=False)
            if algorithm is not None
            else None
        )
        while chunk := source.read(DEFAULT_BUFFER_SIZE):
            blob.update(chunk)
            if oid is not None:
                oid.update(chunk)
        if source.tell() != size:
            raise SystemExit(f"File size changed during snapshot: {path!r}")
    return blob.digest(), None if oid is None else oid.hexdigest()


def snapshot(files: dict[str, list[str]] | None = None) -> str:
    in_tree.cache_clear()
    tree = hashlib.sha256()
    algorithm = (
        git("rev-parse", "--show-object-format").decode().strip() if files is not None else None
    )
    for path in worktree_paths():
        try:
            if not in_tree(os.path.dirname(path)):
                continue
            info = os.lstat(path)
        except FileNotFoundError:
            continue

        if stat.S_ISLNK(info.st_mode):
            kind = "120000"
            target = os.readlink(path)
            size = len(target)
        elif stat.S_ISREG(info.st_mode):
            kind = "100755" if info.st_mode & stat.S_IXUSR else "100644"
            target = None
            size = info.st_size
        elif stat.S_ISDIR(info.st_mode):
            if os.path.lexists(os.path.join(path, b".git")):
                raise SystemExit(f"Unsupported nested repository {path!r}")
            continue
        else:
            raise SystemExit(f"Unsupported file type {path!r}")

        digest, oid = _hash_entry(path, kind, target, size, algorithm)
        tree.update(path + b"\0" + digest)
        if files is not None and oid is not None:
            files[os.fsdecode(path)] = [kind, oid]
    return tree.hexdigest()


def index_changes(base: str) -> dict[str, list[str] | None]:
    raw = git(
        "diff-index",
        "--cached",
        "--raw",
        "--no-abbrev",
        "--no-renames",
        "--ita-invisible-in-index",
        "-z",
        base,
        "--",
    )
    fields = iter(raw.split(b"\0")[:-1])
    changes = {}
    for header, path in zip(fields, fields, strict=True):
        _, mode, _, oid, status = header.decode("ascii").split()
        name = os.fsdecode(path)
        if status == "D":
            changes[name] = None
        elif status in {"A", "M", "T"} and mode in TAGS:
            changes[name] = [mode, oid]
        else:
            raise SystemExit(f"Unsupported index change {header!r} {path!r}")
    return changes


if __name__ == "__main__":
    print(snapshot())
