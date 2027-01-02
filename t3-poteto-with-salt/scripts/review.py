"""Compare a Salt review with a local handoff. Run from the Git root."""

import argparse
import hashlib
import json
import os
import secrets
import subprocess
import sys
from pathlib import Path

sys.dont_write_bytecode = True
from snapshot import git, index_changes, snapshot


def require(condition, message):
    if not condition:
        raise SystemExit(message)


def write(path, data):
    with path.open("x", encoding="utf-8") as file:
        json.dump(data, file, sort_keys=True)


def unique(pairs):
    result = dict(pairs)
    require(len(pairs) == len(result), "Duplicate JSON field")
    return result


def read(path):
    return json.loads(path.read_bytes(), object_pairs_hook=unique)


def commit(ref):
    return (
        git("rev-parse", "--verify", "--end-of-options", ref + "^{commit}")
        .decode()
        .strip()
    )


def context(args):
    messages = [args.task, *args.amend, *args.keep]
    require(
        args.scope.strip() and all(m.strip() for m in messages),
        "Missing message or scope",
    )
    require(len(messages) == len(set(messages)), "Duplicate message decision")
    require(
        all(args.index) and len(args.index) == len(set(args.index)),
        "Empty or duplicate index path",
    )
    return {
        "task": args.task,
        "scope": args.scope,
        "base": commit(args.base),
        "amend": args.amend,
        "keep": args.keep,
        "index": sorted(args.index),
    }


def create(args, parent):
    state = Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local/state")
    folder = (state / "t3-pstack/salt").resolve()
    require(
        not folder.is_relative_to(Path.cwd()), "Keep review evidence outside the repo"
    )
    request = {
        "parent": parent,
        "root": str(Path.cwd()),
        "nonce": secrets.token_hex(),
        "ref": args.base,
        "head": commit("HEAD"),
        "context": context(args),
        "files": {},
    }
    request["version"] = snapshot(request["files"])
    raw = json.dumps(request, sort_keys=True).encode()
    directory = folder / hashlib.sha256(raw).hexdigest()
    directory.mkdir(parents=True)
    (directory / "request.json").write_bytes(raw)
    print(directory)


def child_thread(parent, child):
    cli = os.environ["T3CODE_CLI_PATH"]
    args = [cli, "thread", "show", child, "--messages", "1", "--json"]
    original = json.loads(subprocess.check_output(args), object_pairs_hook=unique)
    require(original["error"] is None, "T3 lookup failed")
    thread = original["thread"]
    require(
        child != parent
        and thread["threadId"] == child
        and thread["parentThreadId"] == parent
        and thread["relationshipToParent"] == "subagent",
        "Different T3 delegation",
    )
    return thread, original["messages"]


def observe(phase, directory, request, child):
    thread, _ = child_thread(request["parent"], child)
    run = thread["activeRunId"]
    require(
        thread["status"] == "running" and run and run == thread["latestRunId"],
        "Missing active review run",
    )
    if phase == "after":
        check_observation(directory, "before", child, run, request["version"])
    version = snapshot()
    require(
        version == request["version"]
        and commit("HEAD") == request["head"]
        and commit(request["ref"]) == request["context"]["base"],
        "Review inputs changed",
    )
    observation = {"request": directory.name, "version": version}
    write(
        directory / (phase + ".json"),
        dict(observation, child=child, run=run, phase=phase),
    )
    if phase == "before":
        return dict(observation, **request["context"])
    return dict(observation, checked="", gaps=[], verdict=None, objections=[])


def check_observation(directory, phase, child, run, version):
    observed = read(directory / (phase + ".json"))
    expected = {
        "request": directory.name,
        "version": version,
        "child": child,
        "run": run,
        "phase": phase,
    }
    require(observed == expected, f"Different {phase} observation")


def task_result(delegation):
    status = json.load(sys.stdin, object_pairs_hook=unique)
    task, child, run = delegation
    require(all(delegation), "Missing delegation")
    expected = {
        "taskId": task,
        "childThreadId": child,
        "childRunId": run,
        "latestTerminalRunId": run,
        "latestTerminalStatus": "completed",
        "status": "completed",
        "workState": "result_available",
    }
    require(
        all(status[k] == v for k, v in expected.items())
        and status["hasPendingChildRuns"] is False
        and status["hasPendingQuestion"] is False
        and status["pendingApproval"] is None,
        "Unsettled or different task",
    )
    return {"delegation": delegation, "summary": status["summary"]}


def report(directory, request, result):
    _, child, run = result["delegation"]
    for phase in ("before", "after"):
        check_observation(directory, phase, child, run, request["version"])
    thread, (message,) = child_thread(request["parent"], child)
    require(
        thread["status"] == "completed"
        and thread["activeRunId"] is None
        and thread["pendingRequestCount"] == 0
        and thread["latestRunId"] == run == message["runId"]
        and message["role"] == "assistant"
        and message["text"] == result["summary"],
        "T3 run or answer differs",
    )
    answer = json.loads(message["text"], object_pairs_hook=unique)
    require(
        answer["request"] == directory.name and answer["version"] == request["version"],
        "Different request or version",
    )
    require(
        set(answer)
        == {"request", "version", "checked", "gaps", "verdict", "objections"}
        and isinstance(answer["checked"], str)
        and answer["checked"].strip()
        and answer["verdict"] in ("PASS", "HOLD", None)
        and all(
            isinstance(answer[key], list)
            and all(isinstance(item, str) and item.strip() for item in answer[key])
            for key in ("gaps", "objections")
        ),
        "Incomplete review",
    )
    return answer


def differences(before, after):
    return sorted(
        key
        for key in before.keys() | after.keys()
        if key not in before or key not in after or before[key] != after[key]
    )


def compare(args, directory, request, parent):
    require(parent == request["parent"], "Different parent")
    record = directory / "response.json"
    expected = request["context"]
    current = context(args)
    review = None
    if args.delegation or record.exists():
        result = task_result(args.delegation) if args.delegation else read(record)
        review = report(directory, request, result)

    changes = differences(expected, current)
    if "keep" in changes and set(expected["keep"]) <= set(current["keep"]):
        changes.remove("keep")
    if commit("HEAD") != request["head"]:
        changes.append("HEAD")
    if commit(request["ref"]) != expected["base"] and "base" not in changes:
        changes.append("base")

    files = {}
    version = snapshot(files)
    changed = differences(request["files"], files)
    staged = None
    if expected["index"]:
        wanted = {path: request["files"].get(path) for path in expected["index"]}
        staged = differences(wanted, index_changes(expected["base"]))

    if args.delegation:
        write(record, result)
    return {
        "version": version,
        "context_changes": changes,
        "context": current,
        "worktree": changed,
        "index": staged,
        "original_review": review,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("request", "before", "after", "compare"):
        cmd = commands.add_parser(name, allow_abbrev=False)
        if name != "request":
            cmd.add_argument("directory", type=Path)
        if name in ("request", "compare"):
            cmd.add_argument("task", help="original T3 message ID")
            cmd.add_argument("base", help="Git commit or ref")
            cmd.add_argument("scope")
            cmd.add_argument("--amend", action="append", default=[], metavar="MESSAGE")
            cmd.add_argument("--keep", action="append", default=[], metavar="MESSAGE")
            cmd.add_argument(
                "--index", action="append", default=[], metavar="CHANGED_PATH"
            )
        if name == "compare":
            cmd.add_argument(
                "--delegation",
                nargs=3,
                metavar=("TASK", "CHILD", "RUN"),
                help="attach task_status JSON from stdin once",
            )
    args = parser.parse_args()
    thread = os.environ["T3CODE_THREAD_ID"]
    require(thread.strip(), "Missing T3 thread")
    if args.command == "request":
        return create(args, thread)
    directory = args.directory.resolve()
    require(
        not directory.is_relative_to(Path.cwd()),
        "Keep review evidence outside the repo",
    )
    raw = (directory / "request.json").read_bytes()
    require(hashlib.sha256(raw).hexdigest() == directory.name, "Request changed")
    request = json.loads(raw, object_pairs_hook=unique)
    require(str(Path.cwd()) == request["root"], "Different repository")
    if args.command == "compare":
        result = compare(args, directory, request, thread)
    else:
        result = observe(args.command, directory, request, thread)
    print(json.dumps(result))


if __name__ == "__main__":
    os.umask(0o077)
    try:
        main()
    except (
        OSError,
        KeyError,
        TypeError,
        ValueError,
        subprocess.CalledProcessError,
    ) as e:
        sys.exit(f"Review evidence unavailable: {e}")
