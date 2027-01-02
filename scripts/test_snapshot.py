import importlib.util
import os
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

SCRIPT = Path(__file__).resolve().parents[1] / "t3-poteto-with-salt/scripts/snapshot.py"
SPEC = importlib.util.spec_from_file_location("salt_snapshot", SCRIPT)
assert SPEC is not None and SPEC.loader is not None
salt_snapshot = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(salt_snapshot)


class GitTestCase(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.repo = Path(temp.name) / "repo"
        self.repo.mkdir()
        self.env = {
            **{k: v for k, v in os.environ.items() if not k.startswith("GIT_")},
            "GIT_CONFIG_GLOBAL": os.devnull,
            "GIT_CONFIG_NOSYSTEM": "1",
            "XDG_CONFIG_HOME": str(self.repo / ".git"),
        }
        self.git("init", "-q")
        (self.repo / ".gitignore").write_text("*.log\n")
        self.file = self.repo / "tracked"
        self.file.write_bytes(b"one")
        self.git("add", ".")

    def git(self, *args):
        subprocess.run(  # noqa: S603 - invokes git with fixed test subcommands
            ["git", *args],  # noqa: S607 - resolves git from PATH in temp test repo
            cwd=self.repo,
            env=self.env,
            check=True,
        )


class SnapshotTests(GitTestCase):
    def snapshot(self):
        digest = subprocess.check_output(  # noqa: S603 - runs local snapshot script under current Python
            [sys.executable, SCRIPT], cwd=self.repo, env=self.env, text=True
        ).strip()
        self.assertRegex(digest, r"^[0-9a-f]{64}$")
        return digest

    def test_hashes_worktree_bytes_without_writing_git_state(self):
        original = self.snapshot()
        self.file.write_bytes(b"two")
        modified = self.snapshot()
        self.assertNotEqual(original, modified)
        new = self.repo / "new\nfile"
        new.write_bytes(b"\x00\xff")
        added = self.snapshot()
        self.assertNotEqual(modified, added)
        new.write_bytes(b"\x00\xfe")
        changed = self.snapshot()
        self.assertNotEqual(added, changed)
        self.git("add", ".")
        os.utime(self.file, (1_700_000_000, 1_700_000_000))
        (self.repo / "ignored.log").write_bytes(b"ignored")

        def git_state():
            return {p: p.read_bytes() for p in (self.repo / ".git").rglob("*") if p.is_file()}

        before = git_state()
        self.assertEqual(changed, self.snapshot())
        self.assertEqual(before, git_state())
        self.file.unlink()
        deleted = self.snapshot()
        self.assertNotEqual(changed, deleted)
        self.git("add", "-u")
        self.assertEqual(deleted, self.snapshot())

    def test_preserves_digest_when_only_the_index_changes(self):
        self.file.chmod(0o644)
        (self.repo / ".gitignore").chmod(0o644)
        original = self.snapshot()
        self.assertEqual(
            original, "ba82adec0104410c611d5cf7eb71b3e88c9dff71b9b839deae182c4a1c9a440f"
        )
        self.file.write_bytes(b"index only")
        self.git("add", "tracked")
        self.file.write_bytes(b"one")
        self.assertEqual(original, self.snapshot())
        (self.repo / "README.md").write_text("late edit")
        self.assertNotEqual(original, self.snapshot())

    def test_save_between_stat_and_open_cannot_record_a_wrong_blob_id(self):
        def save_then_open(path, mode):
            if path == b"tracked":
                self.file.write_bytes(b"edited")
            return open(path, mode)

        self.addCleanup(os.chdir, Path.cwd())
        os.chdir(self.repo)
        files = {}
        with (
            patch.dict(os.environ, self.env, clear=True),
            patch.object(salt_snapshot, "open", save_then_open, create=True),
            self.assertRaisesRegex(SystemExit, "tracked"),
        ):
            salt_snapshot.snapshot(files)
        self.assertNotIn("tracked", files)

    def test_paths_modes_and_link_targets(self):
        original = self.snapshot()
        self.file.chmod(0o755)
        executable = self.snapshot()
        self.assertNotEqual(original, executable)
        moved = self.file.rename(self.repo / "moved")
        self.assertNotEqual(executable, self.snapshot())
        moved.chmod(0o644)
        regular = self.snapshot()
        moved.unlink()
        moved.symlink_to("one")
        link = self.snapshot()
        self.assertNotEqual(regular, link)
        moved.unlink()
        moved.symlink_to("two")
        self.assertNotEqual(link, self.snapshot())

    def test_directory_replaced_by_symlink_does_not_import_its_target(self):
        source = self.repo / "src"
        source.mkdir()
        (source / "file").write_bytes(b"tracked")
        self.git("add", "src")
        source.rename(self.repo / "ignored.log")
        source.symlink_to("ignored.log", target_is_directory=True)
        linked = self.snapshot()
        (self.repo / "ignored.log/file").write_bytes(b"outside")
        self.assertEqual(linked, self.snapshot())
        self.git("add", "-A")
        self.assertEqual(linked, self.snapshot())

    def assert_rejected(self, cwd):
        result = subprocess.run(  # noqa: S603 - runs local snapshot script under current Python
            [sys.executable, SCRIPT], cwd=cwd, env=self.env, capture_output=True, check=False
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stdout, b"")

    def test_directory_replacing_tracked_file(self):
        self.file.unlink()
        self.file.mkdir()
        child = self.file / "child"
        child.write_bytes(b"one")
        original = self.snapshot()
        child.write_bytes(b"two")
        self.assertNotEqual(original, self.snapshot())

        self.git("init", "-q", "tracked")
        self.assert_rejected(self.repo)
        self.file.rename(self.repo / "nested")
        self.assert_rejected(self.repo)

    def test_rejects_partial_tree(self):
        subdir = self.repo / "src"
        subdir.mkdir()
        self.assert_rejected(subdir)
        self.git("update-index", "--skip-worktree", "tracked")
        self.assert_rejected(self.repo)
