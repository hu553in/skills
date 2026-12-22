from __future__ import annotations

import json
import os
import posixpath
import subprocess
import urllib.parse
from pathlib import Path
from typing import Any

import strictyaml
import yaml
from markdown_it import MarkdownIt
from skills_ref.validator import validate_metadata

ROOT = Path(__file__).resolve().parents[1]
MARKDOWN = MarkdownIt("commonmark")
GIT_LOCAL_ENV_VARS = frozenset(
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


def require_text(value: Any, path: Path, field: str) -> None:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{path}: {field} must be a non-empty string")


def validate_agent_metadata(path: Path) -> None:
    raw = path.read_text(encoding="utf-8")
    try:
        strictyaml.dirty_load(raw, allow_flow_style=True)
        metadata = yaml.safe_load(raw)
    except (strictyaml.YAMLError, yaml.YAMLError) as error:
        raise ValueError(f"{path}: {error}") from error
    if not isinstance(metadata, dict):
        raise TypeError(f"{path}: agent metadata must be a mapping")
    if "interface" not in metadata:
        return
    interface = metadata["interface"]
    if not isinstance(interface, dict):
        raise TypeError(f"{path}: interface must be a mapping")
    for field in ("display_name", "short_description", "default_prompt"):
        if field in interface:
            require_text(interface[field], path, f"interface.{field}")


def split_frontmatter(path: Path) -> tuple[dict[str, Any], str]:
    lines = path.read_text(encoding="utf-8").splitlines()
    if not lines or lines[0] != "---":
        raise ValueError(f"{path}: missing YAML frontmatter")
    try:
        end = lines.index("---", 1)
    except ValueError as error:
        raise ValueError(f"{path}: incomplete YAML frontmatter") from error
    raw_yaml = "\n".join(lines[1:end]) + "\n"
    try:
        # StrictYAML rejects duplicate keys and anchors; PyYAML preserves typed scalars.
        strictyaml.load(raw_yaml)
        metadata = yaml.safe_load(raw_yaml)
    except (strictyaml.YAMLError, yaml.YAMLError) as error:
        raise ValueError(f"{path}: {error}") from error
    if not isinstance(metadata, dict):
        raise TypeError(f"{path}: frontmatter must be a mapping")
    return metadata, "\n".join(lines[end + 1 :])


def list_reference_files(references_dir: Path) -> list[Path]:
    repo_root = references_dir.parent.parent
    if (repo_root / ".git").exists():
        env = {
            key: value
            for key, value in os.environ.items()
            if key not in GIT_LOCAL_ENV_VARS
        }
        try:
            result = subprocess.run(
                [
                    "git",
                    "-C",
                    str(references_dir),
                    "ls-files",
                    "--cached",
                    "--others",
                    "--exclude-standard",
                    "-z",
                ],
                check=False,
                capture_output=True,
                env=env,
            )
        except FileNotFoundError:
            result = None
        if result is not None and result.returncode == 0:
            files = [
                references_dir / os.fsdecode(entry)
                for entry in result.stdout.split(b"\0")
                if entry
            ]
            return sorted(p for p in files if p.is_file())
    return sorted(
        p
        for p in references_dir.rglob("*")
        if p.is_file()
        and not any(
            part.startswith(".") for part in p.relative_to(references_dir).parts
        )
    )


def extract_readme_links(text: str) -> set[tuple[str, str]]:
    links: set[tuple[str, str]] = set()

    def walk(tokens: list[Any]) -> None:
        idx = 0
        while idx < len(tokens):
            token = tokens[idx]
            if token.type == "link_open":
                raw = token.attrGet("href")
                label_parts: list[str] = []
                idx += 1
                while idx < len(tokens) and tokens[idx].type != "link_close":
                    child = tokens[idx]
                    if child.type in ("text", "code_inline"):
                        label_parts.append(child.content)
                    idx += 1
                if raw:
                    parsed = urllib.parse.urlsplit(raw)
                    if not parsed.scheme and not parsed.netloc and parsed.path:
                        norm = posixpath.normpath(urllib.parse.unquote(parsed.path))
                        links.add(("".join(label_parts).strip(), norm))
            elif token.type != "image" and token.children:
                walk(token.children)
            idx += 1

    walk(MARKDOWN.parse(text))
    return links


def extract_relative_links(text: str) -> list[str]:
    targets: list[str] = []

    def walk(tokens: list[Any]) -> None:
        for token in tokens:
            raw: str | None = None
            if token.type == "link_open":
                raw = token.attrGet("href")
            elif token.type == "image":
                raw = token.attrGet("src")
            if raw:
                parsed = urllib.parse.urlsplit(raw)
                if not parsed.scheme and not parsed.netloc and parsed.path:
                    targets.append(urllib.parse.unquote(parsed.path))
            if token.type != "image" and token.children:
                walk(token.children)

    walk(MARKDOWN.parse(text))
    return targets


def validate_skill_links(skill_file: Path, body: str) -> None:
    skill_dir = skill_file.parent.resolve()
    references_dir = skill_dir / "references"
    ref_files = list_reference_files(references_dir) if references_dir.is_dir() else []
    docs: list[tuple[Path, str]] = [(skill_file, body)]
    for ref_doc in ref_files:
        if ref_doc.suffix == ".md":
            docs.append((ref_doc, ref_doc.read_text(encoding="utf-8")))

    adjacency: dict[Path, set[Path]] = {}
    for doc, text in docs:
        resolved_doc = doc.resolve()
        links: set[Path] = set()
        for target in extract_relative_links(text):
            if target.startswith("/") or os.path.isabs(target):
                raise ValueError(
                    f"{doc}: relative link {target!r} must not be absolute"
                )
            resolved_target = (doc.parent / target).resolve()
            if not resolved_target.is_relative_to(skill_dir):
                raise ValueError(
                    f"{doc}: relative link {target!r} escapes skill directory"
                )
            if not resolved_target.exists():
                raise ValueError(f"{doc}: broken relative link {target!r}")
            links.add(resolved_target)
        adjacency[resolved_doc] = links

    if not references_dir.is_dir():
        return

    reachable: set[Path] = set()
    stack = [skill_file.resolve()]
    while stack:
        current = stack.pop()
        if current in reachable:
            continue
        reachable.add(current)
        stack.extend(adjacency.get(current, ()))

    for ref in sorted(p.resolve() for p in ref_files):
        if ref not in reachable:
            raise ValueError(f"{ref}: unreferenced file in references/")


def main() -> None:
    skill_files = sorted(ROOT.glob("*/SKILL.md"))
    skills = {path.parent.name for path in skill_files}
    if not skills:
        raise ValueError("no skills found")

    config = json.loads((ROOT / "skills.sh.json").read_text(encoding="utf-8"))
    grouped = [slug for group in config["groupings"] for slug in group["skills"]]
    if len(grouped) != len(set(grouped)):
        raise ValueError("skills.sh.json contains duplicate skill slugs")
    if set(grouped) != skills:
        raise ValueError(
            f"skills.sh.json mismatch: missing={sorted(skills - set(grouped))}, "
            f"unknown={sorted(set(grouped) - skills)}"
        )

    readme_links = extract_readme_links(
        (ROOT / "README.md").read_text(encoding="utf-8")
    )
    for path in skill_files:
        slug = path.parent.name
        metadata, body = split_frontmatter(path)
        errors = validate_metadata(metadata, path.parent)
        if errors:
            raise ValueError(f"{path}: {'; '.join(errors)}")
        expected_target = f"{slug}/SKILL.md"
        if (slug, expected_target) not in readme_links:
            raise ValueError(f"README.md does not link {slug} to {expected_target}")
        validate_skill_links(path, body)

        agent_metadata = path.parent / "agents/openai.yaml"
        if agent_metadata.is_file():
            validate_agent_metadata(agent_metadata)

    print(f"Validated {len(skills)} skills")


if __name__ == "__main__":
    main()
