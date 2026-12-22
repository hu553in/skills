import importlib.util
import json
import sys
import unittest
from base64 import b64encode
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

SCRIPT = Path(__file__).resolve().parents[1] / "visual-diff-gallery/scripts/render.py"
SPEC = importlib.util.spec_from_file_location("visual_diff_gallery_render", SCRIPT)
assert SPEC is not None and SPEC.loader is not None
render = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(render)

PNG_BYTES = (
    b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
    b"\x08\x06\x00\x00\x00\x1f\x15\xc4\x89\x00\x00\x00\nIDATx\x9cc\x00\x01"
    b"\x00\x00\x05\x00\x01\r\n-\xb4\x00\x00\x00\x00IEND\xaeB`\x82"
)
ALT_PNG_BYTES = PNG_BYTES + b"\x00"


class RenderGalleryTests(unittest.TestCase):
    def run_render(self, manifest_path: Path) -> str:
        stdout = StringIO()
        with (
            patch.object(sys, "argv", ["render.py", str(manifest_path)]),
            redirect_stdout(stdout),
        ):
            render.main()
        return stdout.getvalue().strip()

    def test_renders_escaped_trimmed_html_and_binds_each_image(self) -> None:
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "light.png").write_bytes(PNG_BYTES)
            (root / " dark.png").write_bytes(ALT_PNG_BYTES)
            manifest = root / "gallery.json"
            manifest.write_text(
                json.dumps(
                    [
                        {
                            "title": '  Hero <script>"bad"</script>  ',
                            "change": "  Tighter <b>header</b> spacing  ",
                            "images": {
                                '  Desktop   "light"  ': "light.png",
                                "Mobile <dark>": " dark.png",
                            },
                        }
                    ]
                ),
                encoding="utf-8",
            )

            out_path = Path(self.run_render(manifest))
            self.assertEqual(out_path, (root / "gallery.html").resolve())
            html = out_path.read_text(encoding="utf-8")
            light_payload = b64encode(PNG_BYTES).decode("ascii")
            dark_payload = b64encode(ALT_PNG_BYTES).decode("ascii")
            self.assertNotIn("<script>", html)
            self.assertIn(
                "<h2>Hero &lt;script&gt;&quot;bad&quot;&lt;/script&gt;</h2>", html
            )
            self.assertIn("<p>Tighter &lt;b&gt;header&lt;/b&gt; spacing</p>", html)
            self.assertIn(
                "<figure><figcaption>Desktop &quot;light&quot;</figcaption>"
                '<img alt="Hero &lt;script&gt;&quot;bad&quot;&lt;/script&gt; '
                '(Desktop &quot;light&quot;)" '
                f'src="data:image/png;base64,{light_payload}"></figure>',
                html,
            )
            self.assertIn(
                "<figure><figcaption>Mobile &lt;dark&gt;</figcaption>"
                '<img alt="Hero &lt;script&gt;&quot;bad&quot;&lt;/script&gt; '
                '(Mobile &lt;dark&gt;)" '
                f'src="data:image/png;base64,{dark_payload}"></figure>',
                html,
            )

    def test_rejects_empty_non_array_duplicate_and_malformed_entries(self) -> None:
        cases = [
            ("[]", "No screenshots to show."),
            ("{}", "Gallery manifest must be a JSON array."),
            ('["bad"]', "Each section must be a JSON object."),
            (
                '[{"title": 123, "change": "ok", "images": {"a": "a.png"}}]',
                "Each section needs a title",
            ),
            (
                '[{"title": "ok", "change": "ok", "images": {}}]',
                "Each section needs a title",
            ),
            (
                '[{"title": "ok", "change": "ok", "images": {"a": 123}}]',
                "Image paths must be non-empty strings.",
            ),
            (
                '[{"title": "ok", "change": "ok", "images": {"a": "   "}}]',
                "Image paths must be non-empty strings.",
            ),
            (
                '[{"title": "ok", "change": "ok", "images": {"Desktop": "a.png", "Desktop": "b.png"}}]',
                "Duplicate key: 'Desktop'",
            ),
            (
                '[{"title": "ok", "change": "ok", "images": {"Desktop light": "a.png", "Desktop   light": "b.png"}}]',
                "Duplicate key: 'Desktop light'",
            ),
            (
                '[{"title": "ok", "change": "ok", "images": {"": "a.png", "   ": "b.png"}}]',
                "Duplicate key: ''",
            ),
            (
                '[{"title": "ok", "change": "ok", "images": {"": "a.png", "After": "b.png"}}]',
                "Multi-image sections require non-empty labels.",
            ),
        ]
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            for idx, (payload, expected) in enumerate(cases):
                with self.subTest(payload=payload):
                    manifest = root / f"bad-{idx}.json"
                    manifest.write_text(payload, encoding="utf-8")
                    with self.assertRaises(SystemExit) as ctx:
                        self.run_render(manifest)
                    self.assertIn(expected, str(ctx.exception))

    def test_rejects_missing_empty_and_unsupported_images(self) -> None:
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "empty.png").write_bytes(b"")
            (root / "notes.txt").write_text("hi", encoding="utf-8")
            (root / "shot.png.gz").write_bytes(b"gz")
            output = root / "gallery.html"
            output.write_text("existing", encoding="utf-8")
            for filename, expected in [
                ("missing.png", "Cannot read image"),
                ("bad\x00name.png", "Cannot read image"),
                ("\ud800.png", "Cannot read image"),
                ("empty.png", "Empty image"),
                ("notes.txt", "Unsupported image"),
                ("shot.png.gz", "Unsupported image"),
            ]:
                with self.subTest(filename=filename):
                    manifest = root / "gallery.json"
                    manifest.write_text(
                        json.dumps(
                            [
                                {
                                    "title": "Home",
                                    "change": "Adjusted padding",
                                    "images": {"Desktop": filename},
                                }
                            ]
                        ),
                        encoding="utf-8",
                    )
                    with self.assertRaises(SystemExit) as ctx:
                        self.run_render(manifest)
                    self.assertIn(expected, str(ctx.exception))
                    self.assertEqual(output.read_text(encoding="utf-8"), "existing")

    def test_rejects_non_json_manifest_and_non_utf8_manifest(self) -> None:
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            html_manifest = root / "gallery.html"
            html_manifest.write_text("[]", encoding="utf-8")
            with self.assertRaises(SystemExit) as ctx:
                self.run_render(html_manifest)
            self.assertIn("Usage:", str(ctx.exception))
            self.assertEqual(html_manifest.read_text(encoding="utf-8"), "[]")

            bad_utf8 = root / "gallery.json"
            bad_utf8.write_bytes(b"\xff\xfe")
            with self.assertRaises(SystemExit) as ctx:
                self.run_render(bad_utf8)
            self.assertIn("Cannot read", str(ctx.exception))

    def test_preserves_existing_gallery_and_cleans_temp_file_on_write_failure(
        self,
    ) -> None:
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "a.png").write_bytes(PNG_BYTES)
            output = root / "gallery.html"
            output.write_text("existing", encoding="utf-8")
            manifest = root / "gallery.json"
            manifest.write_text(
                '[{"title": "\\ud800", "change": "ok", "images": {"a": "a.png"}}]',
                encoding="utf-8",
            )
            with self.assertRaises(SystemExit) as ctx:
                self.run_render(manifest)
            self.assertIn("Cannot write", str(ctx.exception))
            self.assertEqual(output.read_text(encoding="utf-8"), "existing")
            self.assertEqual(
                sorted(p.name for p in root.iterdir()),
                ["a.png", "gallery.html", "gallery.json"],
            )

            output.unlink()
            output.mkdir()
            manifest.write_text(
                '[{"title": "Home", "change": "ok", "images": {"a": "a.png"}}]',
                encoding="utf-8",
            )
            with self.assertRaises(SystemExit) as ctx:
                self.run_render(manifest)
            self.assertIn("Cannot write", str(ctx.exception))
            self.assertTrue(output.is_dir())
            self.assertEqual(
                sorted(p.name for p in root.iterdir()),
                ["a.png", "gallery.html", "gallery.json"],
            )

    def test_omits_figcaption_for_single_blank_label(self) -> None:
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "a.png").write_bytes(PNG_BYTES)
            manifest = root / "gallery.json"
            manifest.write_text(
                json.dumps(
                    [
                        {
                            "title": "Home",
                            "change": "Adjusted spacing",
                            "images": {"": "a.png"},
                        }
                    ]
                ),
                encoding="utf-8",
            )

            out_path = Path(self.run_render(manifest))
            html = out_path.read_text(encoding="utf-8")
            payload = b64encode(PNG_BYTES).decode("ascii")
            self.assertNotIn("<figcaption>", html)
            self.assertIn(
                f'<figure><img alt="Home" src="data:image/png;base64,{payload}"></figure>',
                html,
            )


if __name__ == "__main__":
    unittest.main()
