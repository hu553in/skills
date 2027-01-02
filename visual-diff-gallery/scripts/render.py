import json
import sys
from base64 import b64encode
from html import escape
from pathlib import Path
from tempfile import NamedTemporaryFile

TYPES = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
    ".avif": "image/avif",
    ".mp4": "video/mp4",
    ".webm": "video/webm",
}
MAX_VIDEO_BYTES = 12 * 1024 * 1024
HEADER = """<!doctype html>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Visual diff gallery</title>
<style>
body { background:#101114; color:#f5f6fa; font:16px/1.5 system-ui,sans-serif;
       max-width:1440px; margin:auto; padding:clamp(12px,3vw,40px); overflow-wrap:anywhere }
section + section { margin-top:36px; border-top:1px solid #383a42; padding-top:28px }
h2 { margin:0; font-size:21px }
p { margin:4px 0 18px; color:#c8cbd4; max-width:80ch }
div { display:flex; flex-wrap:wrap; gap:20px; align-items:start }
figure { margin:0; flex:1 1 420px; min-width:0 }
figcaption { margin-bottom:6px; color:#bcc2d0; font-size:14px }
img, video { display:block; max-width:100%; height:auto; outline:1px solid #484b55 }
</style>"""


def unique_keys(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for raw_key, value in pairs:
        key = " ".join(raw_key.split())
        if key in result:
            raise SystemExit(f"Duplicate key: {key!r}")
        result[key] = value
    return result


def require_text(value: object, message: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise SystemExit(message)
    return value.strip()


def load_entries(source: Path) -> list[dict[str, object]]:
    try:
        raw = source.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as error:
        raise SystemExit(f"Cannot read {source}: {error}") from error
    try:
        entries = json.loads(raw, object_pairs_hook=unique_keys)
    except ValueError as error:
        raise SystemExit(f"Invalid JSON in {source}: {error}") from error
    if not isinstance(entries, list):
        raise SystemExit("Gallery manifest must be a JSON array.")
    if not entries:
        raise SystemExit("No media to show.")
    if not all(isinstance(entry, dict) for entry in entries):
        raise SystemExit("Each section must be a JSON object.")
    return entries


def main() -> None:  # noqa: PLR0912, PLR0915 - linear CLI pipeline validates manifest, encodes media, and writes atomically
    args = sys.argv[1:]
    if len(args) != 1 or Path(args[0]).suffix.lower() != ".json":
        raise SystemExit("Usage: python3 render.py gallery.json")
    source = Path(args[0])
    entries = load_entries(source)

    page = [HEADER]
    video_bytes = 0
    for entry in entries:
        section_error = "Each section needs a title, a change and at least one media item."
        title = escape(require_text(entry.get("title"), section_error))
        change = escape(require_text(entry.get("change"), section_error))
        media = entry.get("media")
        if not isinstance(media, dict) or not media:
            raise SystemExit(section_error)
        if len(media) > 1 and "" in media:
            raise SystemExit("Multi-item sections require non-empty labels.")
        page.append(f"<section><h2>{title}</h2><p>{change}</p><div>")
        for label, raw_filename in media.items():
            if not isinstance(raw_filename, str) or not raw_filename.strip():
                raise SystemExit("Media paths must be non-empty strings.")
            path = source.parent / raw_filename
            mime = TYPES.get(path.suffix.lower())
            if mime is None:
                raise SystemExit(f"Unsupported media: {path}")
            is_video = mime.startswith("video/")
            remaining = MAX_VIDEO_BYTES - video_bytes
            try:
                if is_video:
                    with path.open("rb") as file:
                        raw_bytes = file.read(remaining + 1)
                else:
                    raw_bytes = path.read_bytes()
            except (OSError, ValueError) as error:
                raise SystemExit(f"Cannot read media {path}: {error}") from error
            if not raw_bytes:
                raise SystemExit(f"Empty media: {path}")
            if is_video:
                if len(raw_bytes) > remaining:
                    raise SystemExit("Total video size exceeds 12 MiB limit.")
                video_bytes += len(raw_bytes)
            data = b64encode(raw_bytes).decode("ascii")
            escaped_label = escape(label)
            caption = f"<figcaption>{escaped_label}</figcaption>" if escaped_label else ""
            alt = f"{title} ({escaped_label})" if escaped_label else title
            if is_video:
                element = (
                    f'<video controls muted playsinline preload="metadata" '
                    f'aria-label="{alt}" src="data:{mime};base64,{data}"></video>'
                )
            else:
                element = f'<img alt="{alt}" src="data:{mime};base64,{data}">'
            page.append(f"<figure>{caption}{element}</figure>")
        page.append("</div></section>")

    output = source.with_suffix(".html")
    tmp_path: Path | None = None
    try:
        content = ("\n".join(page) + "\n").encode("utf-8")
        with NamedTemporaryFile(dir=output.parent, prefix=f".{output.name}.", delete=False) as tmp:
            tmp_path = Path(tmp.name)
            tmp.write(content)
        tmp_path.replace(output)
    except (OSError, UnicodeError) as error:
        if tmp_path is not None:
            tmp_path.unlink(missing_ok=True)
        raise SystemExit(f"Cannot write {output}: {error}") from error
    print(output.resolve())


if __name__ == "__main__":
    main()
