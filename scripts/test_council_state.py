import importlib.util
import io
import os
import subprocess
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

SCRIPT = (
    Path(__file__).resolve().parents[1] / "council-review-loop/scripts/council_state.py"
)
SPEC = importlib.util.spec_from_file_location("council_state", SCRIPT)
assert SPEC is not None and SPEC.loader is not None
council_state = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(council_state)


class CouncilStateTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.repo = self.root / "repo"
        self.repo.mkdir()
        self.scratch = self.root / "scratch"
        self.git_env = {
            **{k: v for k, v in os.environ.items() if not k.startswith("GIT_")},
            "GIT_CONFIG_GLOBAL": os.devnull,
            "GIT_CONFIG_NOSYSTEM": "1",
            "XDG_CONFIG_HOME": str(self.root / "empty-xdg"),
            "GIT_AUTHOR_NAME": "Tester",
            "GIT_AUTHOR_EMAIL": "tester@example.com",
            "GIT_COMMITTER_NAME": "Tester",
            "GIT_COMMITTER_EMAIL": "tester@example.com",
        }
        self.enterContext(patch.dict(os.environ, self.git_env, clear=True))
        self.git("init", "-b", "main")
        (self.repo / ".gitignore").write_text("*.log\n", encoding="utf-8")
        (self.repo / "keep.txt").write_text("one\n", encoding="utf-8")
        (self.repo / "remove.txt").write_text("old\n", encoding="utf-8")
        (self.repo / "src").mkdir()
        (self.repo / "src/a.txt").write_text("a\n", encoding="utf-8")
        self.git("add", ".")
        self.git("commit", "-m", "base")
        self.base = self.git("rev-parse", "HEAD").strip()

    def git(self, *args: str, cwd: Path | None = None) -> str:
        return subprocess.run(
            ["git", *args],
            cwd=cwd or self.repo,
            check=True,
            capture_output=True,
            text=True,
            env=self.git_env,
        ).stdout

    def run_cli(self, *args: str, repo: Path | None = None) -> str:
        raw = io.BytesIO()
        wrapper = io.TextIOWrapper(raw, encoding="utf-8", newline="")
        with redirect_stdout(wrapper):
            council_state.main(["--repo", str(repo or self.repo), *args])
            wrapper.flush()
        return raw.getvalue().decode("utf-8")

    def git_dir_snapshot(self) -> list[tuple[str, bytes]]:
        git_dir = self.repo / ".git"
        return sorted(
            (str(p.relative_to(git_dir)), p.read_bytes())
            for p in git_dir.rglob("*")
            if p.is_file()
        )

    def test_hash_is_readonly_and_invariant_to_staging_mtime_and_hooks(self):
        hook = self.repo / ".git/hooks/post-index-change"
        hook.parent.mkdir(parents=True, exist_ok=True)
        marker = self.root / "hook-ran"
        hook.write_text(f"#!/bin/sh\necho ran > '{marker}'\n", encoding="utf-8")
        hook.chmod(0o755)
        self.git("config", "core.safecrlf", "true")
        self.git("config", "core.splitIndex", "true")

        (self.repo / "keep.txt").write_text("two\n", encoding="utf-8")
        (self.repo / "added.txt").write_text("new\n", encoding="utf-8")
        (self.repo / "ignored.log").write_text("skip\n", encoding="utf-8")
        (self.repo / "remove.txt").unlink()

        before = self.git_dir_snapshot()
        h1 = self.run_cli(self.base, "hash").strip()
        self.assertEqual(before, self.git_dir_snapshot())
        self.assertFalse(marker.exists())

        os.utime(self.repo / "keep.txt", (1_700_000_000, 1_700_000_000))
        self.assertEqual(h1, self.run_cli(self.base, "hash").strip())

        self.git("add", "keep.txt", "added.txt")
        self.git("rm", "-q", "remove.txt")
        self.assertEqual(h1, self.run_cli(self.base, "hash").strip())

        self.assertEqual(
            self.run_cli(self.base, "manifest").splitlines(),
            ["1\tA\tadded.txt", "2\tM\tkeep.txt", "3\tD\tremove.txt"],
        )
        self.assertEqual(
            self.run_cli(self.base, "manifest", "--reverse").splitlines(),
            ["3\tD\tremove.txt", "2\tM\tkeep.txt", "1\tA\tadded.txt"],
        )

    def test_save_s_delta_manifest_binary_diff_and_integrity_guards(self):
        (self.repo / "keep.txt").write_text("s-version\n", encoding="utf-8")
        s_hash = self.run_cli(self.base, "hash", "--save-s", str(self.scratch)).strip()
        self.assertEqual(
            self.run_cli(
                self.base, "diff-since-s", str(self.scratch), "--expect-s", s_hash
            ),
            "",
        )

        (self.repo / "keep.txt").write_text("h-version\n", encoding="utf-8")
        self.assertNotEqual(self.run_cli(self.base, "hash").strip(), s_hash)
        (self.repo / "bin.dat").write_bytes(b"\x00\x01\x02\xff")
        forward = self.run_cli(
            self.base,
            "manifest",
            "--since-s",
            str(self.scratch),
            "--expect-s",
            s_hash,
        ).splitlines()
        self.assertEqual(forward, ["1\tA\tbin.dat", "2\tM\tkeep.txt"])
        self.assertEqual(
            self.run_cli(
                self.base,
                "manifest",
                "--since-s",
                str(self.scratch),
                "--expect-s",
                s_hash,
                "--reverse",
            ).splitlines(),
            list(reversed(forward)),
        )

        diff = self.run_cli(
            self.base, "diff-since-s", str(self.scratch), "--expect-s", s_hash
        )
        self.assertIn("-s-version", diff)
        self.assertIn("+h-version", diff)
        self.assertIn("GIT binary patch", diff)

        with self.assertRaises(SystemExit):
            self.run_cli(
                self.base, "diff-since-s", str(self.scratch), "--expect-s", "0" * 64
            )
        with self.assertRaisesRegex(SystemExit, "outside repository"):
            self.run_cli(self.base, "hash", "--save-s", str(self.repo / "inside"))

        foreign = self.root / "foreign-scratch"
        (foreign / council_state.OBJECTS_DIR).mkdir(parents=True)
        with self.assertRaisesRegex(SystemExit, "non-snapshot"):
            self.run_cli(self.base, "hash", "--save-s", str(foreign))

    def test_scope_special_paths_assume_unchanged_conflicts_and_submodules(self):
        (self.repo / "a[1].txt").write_text("bracket\n", encoding="utf-8")
        (self.repo / "keep.txt").write_text("outside-scope\n", encoding="utf-8")
        self.assertEqual(
            self.run_cli(self.base, "manifest", "--", "a[1].txt").splitlines(),
            ["1\tA\ta[1].txt"],
        )
        for bad_scope in (["../outside"], ["/abs"], [""], [".", "../outside"]):
            with self.subTest(bad_scope=bad_scope), self.assertRaises(SystemExit):
                self.run_cli(self.base, "hash", "--", *bad_scope)

        # assume-unchanged edits are still detected; skip-worktree fails in scope.
        self.git("update-index", "--assume-unchanged", "src/a.txt")
        (self.repo / "src/a.txt").write_text("edited\n", encoding="utf-8")
        self.assertEqual(
            self.run_cli(self.base, "manifest", "--", "src").splitlines(),
            ["1\tM\tsrc/a.txt"],
        )
        self.git("update-index", "--no-assume-unchanged", "src/a.txt")

        self.git("update-index", "--skip-worktree", "src/a.txt")
        with self.assertRaisesRegex(SystemExit, "skip-worktree"):
            self.run_cli(self.base, "hash", "--", "src")
        self.git("update-index", "--no-skip-worktree", "src/a.txt")

        # Submodule: clean bump is reported, dirty submodule fails closed.
        sub_src = self.root / "sub_src"
        sub_src.mkdir()
        self.git("init", "-b", "main", cwd=sub_src)
        (sub_src / "s.txt").write_text("v1\n", encoding="utf-8")
        self.git("add", ".", cwd=sub_src)
        self.git("commit", "-m", "s1", cwd=sub_src)
        self.git(
            "-c",
            "protocol.file.allow=always",
            "submodule",
            "add",
            str(sub_src),
            "sub",
        )
        self.git("commit", "-m", "add sub")
        base_sub = self.git("rev-parse", "HEAD").strip()

        (self.repo / "sub/s.txt").write_text("v2\n", encoding="utf-8")
        with self.assertRaisesRegex(SystemExit, "Dirty submodule"):
            self.run_cli(base_sub, "hash")
        self.git("add", "s.txt", cwd=self.repo / "sub")
        self.git("commit", "-m", "s2", cwd=self.repo / "sub")
        self.assertIn(
            "sub",
            self.run_cli(base_sub, "manifest", "--", "sub"),
        )

        # Linked worktree resolves common objects cleanly.
        wt = self.root / "wt"
        self.git("worktree", "add", "-b", "wt-branch", str(wt))
        (wt / "keep.txt").write_text("from-wt\n", encoding="utf-8")
        self.assertEqual(
            self.run_cli(base_sub, "manifest", repo=wt).splitlines(),
            ["1\tM\tkeep.txt"],
        )

        # Scoped snapshots handle tracked files under ignored dirs and dir->symlink swaps.
        (self.repo / ".gitignore").write_text("*.log\ndist/\n", encoding="utf-8")
        (self.repo / "dist").mkdir()
        (self.repo / "dist/index.js").write_text("v1\n", encoding="utf-8")
        self.git("add", "-f", ".gitignore", "dist/index.js")
        self.git("commit", "-m", "add dist")
        base_dist = self.git("rev-parse", "HEAD").strip()

        (self.repo / "dist/index.js").write_text("v2\n", encoding="utf-8")
        (self.repo / "dist/ignored.js").write_text("skip\n", encoding="utf-8")
        self.assertEqual(
            self.run_cli(base_dist, "manifest", "--", "dist").splitlines(),
            ["1\tM\tdist/index.js"],
        )
        dist_hash = self.run_cli(base_dist, "hash", "--", "dist").strip()
        self.git("add", "-u", "dist")
        self.assertEqual(
            self.run_cli(base_dist, "hash", "--", "dist").strip(), dist_hash
        )

        (self.repo / "dist/ignored.js").unlink()
        (self.repo / "dist/index.js").unlink()
        (self.repo / "dist").rmdir()
        (self.repo / "dist").symlink_to("src")
        self.assertEqual(
            self.run_cli(base_dist, "manifest", "--", "dist").splitlines(),
            ["1\tA\tdist", "2\tD\tdist/index.js"],
        )
        link_hash = self.run_cli(base_dist, "hash", "--", "dist").strip()
        self.git("add", "-A", "dist")
        self.assertEqual(
            self.run_cli(base_dist, "hash", "--", "dist").strip(), link_hash
        )

        # Unmerged index conflicts fail closed in scope; scoped runs ignore unrelated files/repos.
        blob = self.git("rev-parse", "HEAD:src/a.txt").strip()
        subprocess.run(
            ["git", "update-index", "--index-info"],
            cwd=self.repo,
            input=f"100644 {blob} 2\tsrc/a.txt\n",
            text=True,
            check=True,
            env=self.git_env,
        )
        with self.assertRaisesRegex(SystemExit, "Unmerged index entry in scope"):
            self.run_cli(base_dist, "hash", "--", "src")
        unrelated = self.repo / "unrelated_repo"
        unrelated.mkdir()
        self.git("init", "-q", cwd=unrelated)
        (self.repo / "unrelated.txt").write_text("secret\n", encoding="utf-8")
        unrelated_oid = self.git("hash-object", "unrelated.txt").strip()
        scoped_scratch = self.root / "scoped-scratch"
        self.run_cli(
            base_dist, "hash", "--save-s", str(scoped_scratch), "--", "keep.txt"
        )
        self.assertEqual(
            self.run_cli(base_dist, "manifest", "--", "keep.txt").splitlines(),
            ["1\tM\tkeep.txt"],
        )
        self.assertNotEqual(
            subprocess.run(
                ["git", "cat-file", "-e", unrelated_oid],
                cwd=self.repo,
                env={
                    **self.git_env,
                    "GIT_OBJECT_DIRECTORY": str(
                        scoped_scratch / council_state.OBJECTS_DIR
                    ),
                },
                check=False,
            ).returncode,
            0,
        )
