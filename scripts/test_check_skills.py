import json
import os
import subprocess
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import check_skills
from check_skills import split_frontmatter


class CatalogTests(unittest.TestCase):
    def setUp(self):
        tmpdir = TemporaryDirectory()
        self.addCleanup(tmpdir.cleanup)
        self.root = Path(tmpdir.name)
        root_patch = patch.object(check_skills, "ROOT", self.root)
        root_patch.start()
        self.addCleanup(root_patch.stop)
        skill = self.root / "example"
        skill.mkdir()
        self.skill_file = skill / "SKILL.md"
        self.skill_file.write_text(
            "---\nname: example\ndescription: Example skill\n---\n# Example\n", encoding="utf-8"
        )
        (self.root / "README.md").write_text("- [`example`](example/SKILL.md)\n", encoding="utf-8")
        self.write_groups(["example"])

    def write_groups(self, *groups):
        (self.root / "skills.sh.json").write_text(
            json.dumps({"groupings": [{"skills": group} for group in groups]}), encoding="utf-8"
        )

    def test_accepts_consistent_catalog(self):
        with redirect_stdout(StringIO()) as output:
            check_skills.main()
        self.assertEqual(output.getvalue(), "Validated 1 skills\n")

    def test_rejects_duplicate_missing_and_unknown_slugs(self):
        self.write_groups(["example"], ["example"])
        with self.assertRaisesRegex(ValueError, "duplicate skill slugs"):
            check_skills.main()

        for slugs, message in (
            ([], r"missing=\['example'\], unknown=\[\]"),
            (["example", "unknown"], r"missing=\[\], unknown=\['unknown'\]"),
        ):
            with self.subTest(slugs=slugs):
                self.write_groups(slugs)
                with self.assertRaisesRegex(ValueError, message):
                    check_skills.main()

    def test_rejects_invalid_frontmatter_and_spec_violations(self):
        # Inline --- in descriptions, quoted numeric scalars, CRLF/EOF delimiters,
        # and indented code blocks stay valid.
        for description, expected in (
            ("Explain --- separators", "Explain --- separators"),
            ('"Explain --- separators"', "Explain --- separators"),
            ("'123'", "123"),
            ("|\n  Explain\n  ---\n  separators", "Explain\n---\nseparators\n"),
        ):
            with self.subTest(description=description):
                self.skill_file.write_text(
                    f"---\nname: example\ndescription: {description}\n---\n"
                    "    [code](missing.md)\n",
                    encoding="utf-8",
                )
                self.assertEqual(
                    split_frontmatter(self.skill_file)[0],
                    {"name": "example", "description": expected},
                )
                with redirect_stdout(StringIO()):
                    check_skills.main()

        self.skill_file.write_bytes(b"---\r\nname: example\r\ndescription: ok\r\n---")
        self.assertEqual(
            split_frontmatter(self.skill_file)[0], {"name": "example", "description": "ok"}
        )
        with redirect_stdout(StringIO()):
            check_skills.main()

        cases = (
            ("name: example\n", ValueError, "missing YAML frontmatter"),
            ("---\nname: example\n", ValueError, "incomplete YAML frontmatter"),
            (
                "---\nname: example\n--- not a delimiter\n",
                ValueError,
                "incomplete YAML frontmatter",
            ),
            ("---\n---\n", TypeError, "frontmatter must be a mapping"),
            (
                "---\nname: example\ndescription: Explain --- separators\nunknown: true\n---\n",
                ValueError,
                "Unexpected fields in frontmatter",
            ),
            (
                "---\nname: example\ndescription: A\ndescription: B\n---\n",
                ValueError,
                "Duplicate key",
            ),
            (
                "---\nname: example\ndescription: true\n---\n",
                ValueError,
                "must be a non-empty string",
            ),
            (
                "---\nname: example\ndescription: null\n---\n",
                ValueError,
                "must be a non-empty string",
            ),
            (
                "---\nname: example\ndescription: 123\n---\n",
                ValueError,
                "must be a non-empty string",
            ),
            (
                "---\nname: other\ndescription: Example skill\n---\n",
                ValueError,
                "must match skill name 'other'",
            ),
            (
                f"---\nname: example\ndescription: {'x' * 1025}\n---\n",
                ValueError,
                "exceeds 1024 character limit",
            ),
        )
        for source, error_type, message in cases:
            with self.subTest(message=message, source=source):
                self.skill_file.write_text(source, encoding="utf-8")
                with self.assertRaisesRegex(error_type, message):
                    check_skills.main()

    def test_rejects_missing_and_mismatched_readme_entries(self):
        (self.root / "README.md").write_text(
            "- [`example`](./example/SKILL.md)\n", encoding="utf-8"
        )
        with redirect_stdout(StringIO()):
            check_skills.main()

        for readme_text in (
            "# Skills\n",
            "- [`example`](other/SKILL.md)\n",
            "- [`example`](example/references/helper.md)\n",
            "![example](example/SKILL.md)\n",
            "- [`other`](example/SKILL.md)\n",
            "- [`example-extra`](example/SKILL.md)\n",
            "![[example](example/SKILL.md)](badge.png)\n",
        ):
            with self.subTest(readme_text=readme_text):
                (self.root / "README.md").write_text(readme_text, encoding="utf-8")
                with self.assertRaisesRegex(
                    ValueError, "README.md does not link example to example/SKILL.md"
                ):
                    check_skills.main()

    def test_rejects_empty_skill_catalog(self):
        self.skill_file.unlink()
        with self.assertRaisesRegex(ValueError, "no skills found"):
            check_skills.main()

    def test_validates_relative_links_and_rejects_broken_escaping_or_orphans(self):
        references = self.skill_file.parent / "references"
        references.mkdir()
        guide = references / "guide.md"
        guide.write_text(
            "# Guide\n\n"
            "See [details][d], `[code](missing.md)`, [web](https://example.com), "
            "[proto](//example.com/docs), and ![icon](//cdn.example.org/badge.png).\n\n"
            "[d]: details.md#top\n",
            encoding="utf-8",
        )
        (references / "details.md").write_text(
            "# Details\n\n```md\n[ignored](missing.md)\n```\n", encoding="utf-8"
        )
        self.skill_file.write_text(
            "---\nname: example\ndescription: Example [ignored](missing.md) skill\n---\n"
            "# Example\n\nRead [wrapped\nguide](references/guide.md).\n",
            encoding="utf-8",
        )
        (references / ".DS_Store").write_bytes(b"\0\0")
        with redirect_stdout(StringIO()):
            check_skills.main()

        orphan = references / "orphan.md"
        orphan.write_text("# Orphan\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "unreferenced file"):
            check_skills.main()
        orphan.unlink()

        guide.write_text("# Guide\n\nSee [bad](missing.md).\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "broken relative link"):
            check_skills.main()

        guide.write_text("# Guide\n\nSee [root](../../README.md).\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "escapes skill directory"):
            check_skills.main()

        guide.write_text(
            f"# Guide\n\nSee [abs](<{(references / 'details.md').resolve()}>).\n", encoding="utf-8"
        )
        with self.assertRaisesRegex(ValueError, "must not be absolute"):
            check_skills.main()

        guide.write_text("# Guide\n\n![[details](details.md)](guide.md)\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "unreferenced file"):
            check_skills.main()

    def test_ignores_gitignored_files_in_references_and_catches_untracked_orphans(self):
        env = {
            **{k: v for k, v in os.environ.items() if not k.startswith("GIT_")},
            "GIT_CONFIG_GLOBAL": os.devnull,
            "GIT_CONFIG_NOSYSTEM": "1",
            "XDG_CONFIG_HOME": str(self.root / "empty-xdg"),
        }
        with patch.dict(os.environ, env, clear=True):
            subprocess.run(
                ["git", "init", "-q"],  # noqa: S607 - invokes git from PATH in temp test repo
                cwd=self.root,
                check=True,
                capture_output=True,
                env=env,
            )
            (self.root / ".gitignore").write_text(".DS_Store\n*.tmp\n", encoding="utf-8")
            references = self.skill_file.parent / "references"
            references.mkdir()
            (references / "guide.md").write_text("# Guide\n", encoding="utf-8")
            (references / ".DS_Store").write_bytes(b"\0\0")
            (references / "scratch.tmp").write_text("temp\n", encoding="utf-8")
            self.skill_file.write_text(
                "---\nname: example\ndescription: Example skill\n---\n"
                "# Example\n\nRead [guide](references/guide.md).\n",
                encoding="utf-8",
            )
            with redirect_stdout(StringIO()):
                check_skills.main()

            (references / "orphan.md").write_text("# Orphan\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "unreferenced file"):
                check_skills.main()

    def test_surfaces_git_failure_instead_of_silently_falling_back(self):
        (self.root / ".git").mkdir()
        references = self.skill_file.parent / "references"
        references.mkdir()
        (references / "guide.md").write_text("# Guide\n", encoding="utf-8")
        self.skill_file.write_text(
            "---\nname: example\ndescription: Example skill\n---\n"
            "# Example\n\nRead [guide](references/guide.md).\n",
            encoding="utf-8",
        )
        with self.assertRaisesRegex(RuntimeError, "git ls-files failed"):
            check_skills.main()

    def test_validates_agent_metadata(self):
        path = self.skill_file.parent / "agents/openai.yaml"
        path.parent.mkdir()
        for source in ("{}", "interface: {}", "interface:\n  display_name: Example"):
            with self.subTest(source=source):
                path.write_text(source, encoding="utf-8")
                with redirect_stdout(StringIO()):
                    check_skills.main()
        for source in ("", "[]", "interface: []", "interface: null"):
            with self.subTest(source=source):
                path.write_text(source, encoding="utf-8")
                with self.assertRaises(TypeError):
                    check_skills.main()
        for dup_source in (
            "interface:\n  display_name: A\n  display_name: B\n",
            "interface:\n  display_name: 123\ninterface:\n  display_name: OK\n",
        ):
            with self.subTest(dup_source=dup_source):
                path.write_text(dup_source, encoding="utf-8")
                with self.assertRaisesRegex(ValueError, "Duplicate key"):
                    check_skills.main()
        for field in ("display_name", "short_description", "default_prompt"):
            for value in ('""', '" "', "null", "42", "false", "true", "[text]", "{text: value}"):
                with self.subTest(field=field, value=value):
                    path.write_text(f"interface:\n  {field}: {value}\n", encoding="utf-8")
                    with self.assertRaisesRegex(ValueError, f"interface.{field}"):
                        check_skills.main()
