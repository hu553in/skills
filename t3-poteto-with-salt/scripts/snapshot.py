import hashlib
import os
import re
import stat
import subprocess
from functools import cache
from io import DEFAULT_BUFFER_SIZE


def git(*args: str) -> bytes:
    result = subprocess.run(
        [
            "git",
            "--no-optional-locks",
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

    listing = git(
        "ls-files", "-zt", "--stage", "--cached", "--others", "--exclude-standard"
    )
    paths = set()
    for entry in listing.split(b"\0"):
        if not entry:
            continue
        match = re.fullmatch(
            rb"(?:\? |H (?:100644|100755|120000) [0-9a-f]+ 0\t)([^\0]+)", entry
        )
        if not match or match[1].endswith(b"/"):
            raise SystemExit(f"Unsupported Git entry {entry!r}")
        paths.add(match[1])
    return sorted(paths)


# Git can still list tracked children after a symlink replaces their directory.
@cache
def in_tree(directory: bytes) -> bool:
    return not directory or (
        in_tree(os.path.dirname(directory))
        and stat.S_ISDIR(os.lstat(directory).st_mode)
    )


def snapshot() -> str:
    tree = hashlib.sha256()
    for path in worktree_paths():
        try:
            if not in_tree(os.path.dirname(path)):
                continue
            mode = os.lstat(path).st_mode
        except FileNotFoundError:
            continue

        if stat.S_ISLNK(mode):
            blob = hashlib.sha256(b"l" + os.readlink(path))
        elif stat.S_ISREG(mode):
            blob = hashlib.sha256(b"x" if mode & stat.S_IXUSR else b"f")
            with open(path, "rb") as source:
                while chunk := source.read(DEFAULT_BUFFER_SIZE):
                    blob.update(chunk)
        elif stat.S_ISDIR(mode):
            if os.path.lexists(os.path.join(path, b".git")):
                raise SystemExit(f"Unsupported nested repository {path!r}")
            continue
        else:
            raise SystemExit(f"Unsupported file type {path!r}")
        tree.update(path + b"\0" + blob.digest())
    return tree.hexdigest()


if __name__ == "__main__":
    print(snapshot())
