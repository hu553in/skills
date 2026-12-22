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
MP4_BYTES = b"\x00\x00\x00\x18ftypmp42\x00\x00\x00\x00mp42isom"
WEBM_BYTES = b"\x1a\x45\xdf\xa3\x01\x00\x00\x00"


class RenderGalleryTests(unittest.TestCase):
    def run_render(self, manifest_path: Path) -> str:
        stdout = StringIO()
        with (
            patch.object(sys, "argv", ["render.py", str(manifest_path)]),
            redirect_stdout(stdout),
        ):
            render.main()
        return stdout.getvalue().strip()

    def test_renders_escaped_trimmed_html_and_binds_images_and_videos(self) -> None:
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "light.png").write_bytes(PNG_BYTES)
            (root / " dark.png").write_bytes(ALT_PNG_BYTES)
            (root / "drag.mp4").write_bytes(MP4_BYTES)
            (root / "open.webm").write_bytes(WEBM_BYTES)
            manifest = root / "gallery.json"
            manifest.write_text(
                json.dumps(
                    [
                        {
                            "title": '  Hero <script>"bad"</script>  ',
                            "change": "  Tighter <b>header</b> spacing  ",
                            "media": {
                                '  Desktop   "light"  ': "light.png",
                                "Mobile <dark>": " dark.png",
                                "Dragging <motion>": "drag.mp4",
                                "Opening": "open.webm",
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
            mp4_payload = b64encode(MP4_BYTES).decode("ascii")
            webm_payload = b64encode(WEBM_BYTES).decode("ascii")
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
            self.assertIn(
                "<figure><figcaption>Dragging &lt;motion&gt;</figcaption>"
                '<video controls muted playsinline preload="metadata" '
                'aria-label="Hero &lt;script&gt;&quot;bad&quot;&lt;/script&gt; '
                '(Dragging &lt;motion&gt;)" '
                f'src="data:video/mp4;base64,{mp4_payload}"></video></figure>',
                html,
            )
            self.assertIn(
                "<figure><figcaption>Opening</figcaption>"
                '<video controls muted playsinline preload="metadata" '
                'aria-label="Hero &lt;script&gt;&quot;bad&quot;&lt;/script&gt; '
                '(Opening)" '
                f'src="data:video/webm;base64,{webm_payload}"></video></figure>',
                html,
            )

    def test_rejects_empty_non_array_duplicate_and_malformed_entries(self) -> None:
        cases = [
            ("[]", "No media to show."),
            ("{}", "Gallery manifest must be a JSON array."),
            ('["bad"]', "Each section must be a JSON object."),
            (
                '[{"title": 123, "change": "ok", "media": {"a": "a.png"}}]',
                "Each section needs a title",
            ),
            (
                '[{"title": "ok", "change": "ok", "media": {}}]',
                "Each section needs a title",
            ),
            (
                '[{"title": "ok", "change": "ok", "media": {"a": 123}}]',
                "Media paths must be non-empty strings.",
            ),
            (
                '[{"title": "ok", "change": "ok", "media": {"a": "   "}}]',
                "Media paths must be non-empty strings.",
            ),
            (
                '[{"title": "ok", "change": "ok", "media": {"Desktop": "a.png", "Desktop": "b.png"}}]',
                "Duplicate key: 'Desktop'",
            ),
            (
                '[{"title": "ok", "change": "ok", "media": {"Desktop light": "a.png", "Desktop   light": "b.png"}}]',
                "Duplicate key: 'Desktop light'",
            ),
            (
                '[{"title": "ok", "change": "ok", "media": {"": "a.png", "   ": "b.png"}}]',
                "Duplicate key: ''",
            ),
            (
                '[{"title": "ok", "change": "ok", "media": {"": "a.png", "After": "b.png"}}]',
                "Multi-item sections require non-empty labels.",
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

    def test_rejects_missing_empty_and_unsupported_media(self) -> None:
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "empty.png").write_bytes(b"")
            (root / "empty.mp4").write_bytes(b"")
            (root / "notes.txt").write_text("hi", encoding="utf-8")
            (root / "shot.png.gz").write_bytes(b"gz")
            output = root / "gallery.html"
            output.write_text("existing", encoding="utf-8")
            for filename, expected in [
                ("missing.png", "Cannot read media"),
                ("bad\x00name.png", "Cannot read media"),
                ("\ud800.png", "Cannot read media"),
                ("empty.png", "Empty media"),
                ("empty.mp4", "Empty media"),
                ("notes.txt", "Unsupported media"),
                ("shot.png.gz", "Unsupported media"),
            ]:
                with self.subTest(filename=filename):
                    manifest = root / "gallery.json"
                    manifest.write_text(
                        json.dumps(
                            [
                                {
                                    "title": "Home",
                                    "change": "Adjusted padding",
                                    "media": {"Desktop": filename},
                                }
                            ]
                        ),
                        encoding="utf-8",
                    )
                    with self.assertRaises(SystemExit) as ctx:
                        self.run_render(manifest)
                    self.assertIn(expected, str(ctx.exception))
                    self.assertEqual(output.read_text(encoding="utf-8"), "existing")

    def test_enforces_cumulative_video_size_limit_and_preserves_existing_gallery(
        self,
    ) -> None:
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "first.mp4").write_bytes(b"a" * 64)
            (root / "second.webm").write_bytes(b"b" * 36)
            (root / "extra.mp4").write_bytes(b"c")
            manifest = root / "gallery.json"
            output = root / "gallery.html"

            with patch.object(render, "MAX_VIDEO_BYTES", 100):
                entries = [
                    {
                        "title": "Motion",
                        "change": "Smooth expand",
                        "media": {
                            "First": "first.mp4",
                            "Second": "second.webm",
                        },
                    }
                ]
                manifest.write_text(json.dumps(entries), encoding="utf-8")
                out_path = Path(self.run_render(manifest))
                existing_html = out_path.read_text(encoding="utf-8")
                self.assertIn("data:video/mp4;base64,", existing_html)
                self.assertIn("data:video/webm;base64,", existing_html)

                entries.append(
                    {
                        "title": "Drawer",
                        "change": "Too big across sections",
                        "media": {"Extra": "extra.mp4"},
                    }
                )
                manifest.write_text(json.dumps(entries), encoding="utf-8")
                with self.assertRaises(SystemExit) as ctx:
                    self.run_render(manifest)
                self.assertIn("Total video size exceeds", str(ctx.exception))
                self.assertEqual(output.read_text(encoding="utf-8"), existing_html)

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
                '[{"title": "\\ud800", "change": "ok", "media": {"a": "a.png"}}]',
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
                '[{"title": "Home", "change": "ok", "media": {"a": "a.png"}}]',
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
            (root / "clip.mp4").write_bytes(MP4_BYTES)
            manifest = root / "gallery.json"
            manifest.write_text(
                json.dumps(
                    [
                        {
                            "title": "Home",
                            "change": "Adjusted spacing",
                            "media": {"": "a.png"},
                        },
                        {
                            "title": "Accordion",
                            "change": "Smooth height transition",
                            "media": {"": "clip.mp4"},
                        },
                    ]
                ),
                encoding="utf-8",
            )

            out_path = Path(self.run_render(manifest))
            html = out_path.read_text(encoding="utf-8")
            png_payload = b64encode(PNG_BYTES).decode("ascii")
            mp4_payload = b64encode(MP4_BYTES).decode("ascii")
            self.assertNotIn("<figcaption>", html)
            self.assertIn(
                f'<figure><img alt="Home" src="data:image/png;base64,{png_payload}"></figure>',
                html,
            )
            self.assertIn(
                '<figure><video controls muted playsinline preload="metadata" '
                f'aria-label="Accordion" src="data:video/mp4;base64,{mp4_payload}"></video></figure>',
                html,
            )


if __name__ == "__main__":
    unittest.main()
