import json
import subprocess
import sys
from pathlib import Path

from test_snapshot import SCRIPT, GitTestCase

REVIEW = SCRIPT.with_name("review.py")
SCOPE = ("message", "HEAD", "release docs")
DELEGATION = ("--delegation", "task", "child", "run")


class ReviewTests(GitTestCase):
    def setUp(self):
        super().setUp()
        self.env.update(
            GIT_AUTHOR_NAME="Tester",
            GIT_COMMITTER_NAME="Tester",
            GIT_AUTHOR_EMAIL="t@example.org",
            GIT_COMMITTER_EMAIL="t@example.org",
        )
        self.git("commit", "-qm", "base")
        self.file.write_bytes(b"edited")
        self.show = self.repo.parent / "thread.json"
        cli = self.repo.parent / "t3"
        cli.write_text(
            '#!/bin/sh\n[ "$*" = "thread show child --messages 1 --json" ] || exit 1\ncat "$SHOW"\n'
        )
        cli.chmod(0o700)
        self.env.update(
            XDG_STATE_HOME=str(self.repo.parent),
            T3CODE_CLI_PATH=str(cli),
            SHOW=str(self.show),
        )

    def command(self, *args, thread="parent", status=None, reject=False, run="run"):
        if thread == "child":
            self.thread = {
                "threadId": thread,
                "parentThreadId": "parent",
                "latestRunId": run,
                "activeRunId": run,
                "relationshipToParent": "subagent",
                "status": "running",
                "pendingRequestCount": 0,
            }
            self.show.write_text(
                json.dumps({"thread": self.thread, "messages": [], "error": None})
            )
        result = subprocess.run(
            [sys.executable, REVIEW, *args],
            check=False,
            cwd=self.repo,
            env={**self.env, "T3CODE_THREAD_ID": thread},
            input=json.dumps(status),
            text=True,
            capture_output=True,
        )
        if reject:
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(result.stdout, "")
            self.assertNotIn("Traceback", result.stderr)
        else:
            self.assertEqual(result.returncode, 0, result.stderr)
            return result.stdout.strip()

    def compare(self, request, *args, **kwargs):
        return json.loads(self.command("compare", request, *SCOPE, *args, **kwargs))

    def reviewed(self, *args, verdict="HOLD"):
        request = Path(self.command("request", *SCOPE, *args))
        self.command("before", request, thread="child")
        answer = json.loads(self.command("after", request, thread="child"))
        answer.update(
            checked="tracked",
            verdict=verdict,
            objections=["missing docs"] if verdict == "HOLD" else [],
        )
        self.message = {"role": "assistant", "runId": "run", "text": json.dumps(answer)}
        self.thread.update(status="completed", activeRunId=None)
        self.original = {
            "thread": self.thread,
            "messages": [self.message],
            "error": None,
        }
        self.show.write_text(json.dumps(self.original))
        self.status = {
            "taskId": "task",
            "childThreadId": "child",
            "childRunId": "run",
            "latestTerminalRunId": "run",
            "latestTerminalStatus": "completed",
            "status": "completed",
            "workState": "result_available",
            "hasPendingChildRuns": False,
            "hasPendingQuestion": False,
            "pendingApproval": None,
            "summary": self.message["text"],
        }
        return request

    def test_completed_hold_survives_replay_and_late_readme(self):
        request = self.reviewed()
        first = self.compare(request, *DELEGATION, status=self.status)
        self.assertEqual(first["version"], first["original_review"]["version"])
        self.assertEqual(first["worktree"], [])
        self.assertEqual(first["context_changes"], [])
        self.assertEqual(first["original_review"]["verdict"], "HOLD")
        self.command(
            "compare", request, *SCOPE, *DELEGATION, status=self.status, reject=True
        )
        self.git("add", "tracked")
        self.assertEqual(self.compare(request), first)
        (self.repo / "README.md").write_text("new")
        later = self.compare(request)
        self.assertEqual(later["worktree"], ["README.md"])
        self.assertEqual(later["original_review"]["objections"], ["missing docs"])
        self.assertNotEqual(later["version"], later["original_review"]["version"])

    def test_requires_matching_original_delegation_and_request(self):
        old = self.reviewed()
        previous = self.status.copy()
        request = self.reviewed()
        self.assertNotEqual(old, request)

        def reject(status):
            self.show.write_text(json.dumps(self.original))
            self.command(
                "compare", request, *SCOPE, *DELEGATION, status=status, reject=True
            )

        reject({**self.status, "summary": self.message["text"] + " "})
        for key in ("childThreadId", "childRunId", "latestTerminalRunId", "taskId"):
            reject({**self.status, key: "foreign"})
        reject({**self.status, "hasPendingChildRuns": True})
        reject({**self.status, "hasPendingQuestion": True})
        reject({**self.status, "pendingApproval": {"runId": "run"}})
        reject({**self.status, "latestTerminalStatus": "failed"})
        for item, key in (
            (self.original, "error"),
            (self.thread, "activeRunId"),
            (self.thread, "pendingRequestCount"),
            (self.thread, "parentThreadId"),
            (self.thread, "latestRunId"),
            (self.thread, "threadId"),
            (self.message, "runId"),
            (self.message, "role"),
        ):
            saved = item[key]
            item[key] = "foreign"
            reject(self.status)
            item[key] = saved
        for bad in (
            previous["summary"],
            "Done",
            '{"verdict":"PASS"}',
            self.status["summary"].replace('"HOLD"', '"HOLD","verdict":"PASS"'),
        ):
            self.message["text"] = bad
            reject({**self.status, "summary": bad})
        self.assertIsNone(self.compare(request)["original_review"])
        self.message["text"] = self.status["summary"]
        self.show.write_text(json.dumps(self.original))
        self.assertEqual(
            self.compare(request, *DELEGATION, status=self.status)["original_review"][
                "verdict"
            ],
            "HOLD",
        )

    def test_recheck_requires_the_original_answer_and_run(self):
        request = self.reviewed(verdict="PASS")
        self.assertEqual(
            self.compare(request, *DELEGATION, status=self.status)["original_review"][
                "verdict"
            ],
            "PASS",
        )
        self.message["text"] = self.message["text"].replace('"PASS"', '"HOLD"')
        self.show.write_text(json.dumps(self.original))
        self.command("compare", request, *SCOPE, reject=True)
        self.message["text"] = self.status["summary"]
        self.thread["latestRunId"] = "later"
        self.show.write_text(json.dumps(self.original))
        self.command("compare", request, *SCOPE, reject=True)

    def test_late_change_before_attachment_preserves_original_objection(self):
        request = self.reviewed()
        (self.repo / "README.md").write_text("late")
        result = self.compare(request, *DELEGATION, status=self.status)
        self.assertEqual(result["worktree"], ["README.md"])
        self.assertEqual(result["original_review"]["verdict"], "HOLD")
        self.assertEqual(
            self.compare(request)["original_review"]["objections"], ["missing docs"]
        )
        for field, context in (
            ("task", ("other", *SCOPE[1:])),
            ("scope", (*SCOPE[:2], "other")),
        ):
            changed = json.loads(self.command("compare", request, *context))
            self.assertEqual(changed["context_changes"], [field])

    def test_conflicting_or_empty_message_decisions_are_invalid(self):
        for options in (
            ("--amend", "x", "--keep", "x"),
            ("--keep", ""),
            ("--amend", SCOPE[0]),
        ):
            self.command("request", *SCOPE, *options, reject=True)

    def test_two_distinct_measurements_and_immutable_request(self):
        request = Path(self.command("request", *SCOPE))
        self.command("after", request, thread="child", reject=True)
        self.command("before", request, reject=True)
        self.command("before", request, thread="child")
        self.command("after", request, thread="other", reject=True)
        self.command("after", request, thread="child", run="different", reject=True)
        self.file.write_text("changed during review")
        self.command("after", request, thread="child", reject=True)
        self.file.write_bytes(b"edited")
        source = request / "request.json"
        source.write_text(source.read_text().replace("release docs", "ship"))
        self.command("after", request, thread="child", reject=True)

    def test_requirement_and_handoff_changes_with_same_bytes(self):
        request = self.reviewed(verdict=None)
        before = self.compare(request, *DELEGATION, status=self.status)
        self.assertIsNone(before["original_review"]["verdict"])
        self.assertEqual(
            self.compare(request, "--keep", "question")["context_changes"], []
        )
        self.assertEqual(
            self.compare(request, "--amend", "correction")["context_changes"], ["amend"]
        )
        self.assertEqual(
            self.compare(request, "--index", "tracked")["context_changes"], ["index"]
        )
        self.git("commit", "--allow-empty", "-qm", "new base")
        now = self.compare(request)
        self.assertEqual(now["worktree"], [])
        self.assertIn("base", now["context_changes"])
        self.assertIn("HEAD", now["context_changes"])

    def test_amendment_cannot_be_dropped_or_reclassified(self):
        request = self.reviewed("--amend", "correction")
        self.assertEqual(
            self.compare(request, "--amend", "correction")["context_changes"], []
        )
        self.assertEqual(self.compare(request)["context_changes"], ["amend"])
        self.assertIn(
            "amend", self.compare(request, "--keep", "correction")["context_changes"]
        )

    def test_full_index_against_selected_paths_and_base_without_git_writes(self):
        new = self.repo / "new\nfile"
        new.write_bytes(b"\x00\xff")
        new.chmod(0o755)
        (self.repo / "link").symlink_to("tracked")
        self.file.unlink()
        (self.repo / "extra").write_text("outside handoff")
        paths = ("--index", new.name, "--index", "tracked", "--index", "link")
        request = self.reviewed(*paths, verdict="PASS")
        self.git("add", "-A")
        state = self.repo / ".git"
        before = {p: p.read_bytes() for p in state.rglob("*") if p.is_file()}
        result = self.compare(request, *paths, *DELEGATION, status=self.status)
        self.assertEqual(result["index"], ["extra"])
        self.assertEqual(result["worktree"], [])
        self.assertEqual(
            before, {p: p.read_bytes() for p in state.rglob("*") if p.is_file()}
        )
        self.git("rm", "--cached", "-q", "extra")
        self.assertEqual(self.compare(request, *paths)["index"], [])
        new.write_bytes(b"staged other")
        self.git("add", new.name)
        new.write_bytes(b"\x00\xff")
        self.git(
            "update-index",
            "--add",
            "--cacheinfo",
            "100644",
            subprocess.check_output(
                ["git", "rev-parse", "HEAD:tracked"],
                cwd=self.repo,
                env=self.env,
                text=True,
            ).strip(),
            "tracked",
        )
        result = self.compare(request, *paths)
        self.assertEqual(result["worktree"], [])
        self.assertEqual(result["index"], [new.name, "tracked"])

    def test_intent_to_add_and_extra_staged_file_missing_from_disk(self):
        paths = ("--index", "empty", "--index", "tracked")
        (self.repo / "empty").touch()
        self.git("add", "-N", "empty")
        self.git("add", "tracked")
        request = self.reviewed(*paths)
        self.assertEqual(self.compare(request, *paths)["index"], ["empty"])
        self.git("add", "empty")
        self.assertEqual(self.compare(request, *paths)["index"], [])
        extra = self.repo / "extra"
        extra.write_text("staged only")
        self.git("add", "extra")
        extra.unlink()
        result = self.compare(request, *paths)
        self.assertEqual(result["worktree"], [])
        self.assertEqual(result["index"], ["extra"])

    def test_git_replace_cannot_hide_different_staged_bytes(self):
        paths = ("--index", "tracked")
        request = self.reviewed(*paths)
        self.git("add", "tracked")
        reviewed = subprocess.check_output(
            ["git", "rev-parse", ":tracked"], cwd=self.repo, env=self.env, text=True
        ).strip()
        self.file.write_bytes(b"unexpected")
        self.git("add", "tracked")
        self.git("replace", ":tracked", reviewed)
        self.file.write_bytes(b"edited")
        self.assertEqual(self.compare(request, *paths)["index"], ["tracked"])
