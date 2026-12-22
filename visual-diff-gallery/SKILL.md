---
name: visual-diff-gallery
description:
  Build or refresh one HTML gallery of visible UI changes or requested screens and states using
  screenshots and short videos.
---

# Visual diff gallery

The user's request overrides these defaults. Capture or refresh only when asked; later code edits
and reviews do not trigger a refresh. Reuse existing captures for presentation changes.

## 1. Choose

Use the scope, screens, states, or comparison requested for the gallery. By default, inspect
uncommitted changes with `git diff HEAD --` and `git ls-files --others --exclude-standard` from the
repository root.

Trace visual changes through shared components to every affected screen and state, including
loading, fallback, errors, and focus; skip copy-only changes unless they affect layout. Prefer
screenshots. Use a short, silent recording only when stills cannot convey the motion or timing
(capture one interaction from trigger to settled state, usually 2-5 seconds, at the smallest
readable size). Keep a capture only when it shows the requested state or change (a loaded screen
cannot prove a loading flash disappeared, and a recording can miss a brief flash). Show each
distinct result once per screen, adding variants (such as width, height, theme, or language) only
when they change the appearance. If nothing qualifies, say why and stop.

## 2. Capture

Capture the real current UI after any requested reviews and fixes, with enough surrounding context
to judge spacing. Trigger and verify transient states at capture, and label simulated conditions.
For a requested before-and-after comparison, capture both sides with the same data, framing, and
viewport, and say which side is missing if one cannot be captured.

## 3. Render and check

Keep the captures and `gallery.json` in one directory outside the repository. Supported formats are
PNG, JPG/JPEG, WebP, and AVIF for images, and MP4 (preferred) or WebM for short videos (up to 12 MiB
of raw video per gallery), with paths resolved relative to `gallery.json`. On refresh, update the
same manifest to match the requested scope: reuse current captures, replace stale ones, and drop
obsolete ones. Write one entry per screen in the user's language, labeling each item by its variant
or with `""` for a screen's only capture:

```json
[
  {
    "title": "Checkout",
    "change": "The total stays visible when the payment button wraps.",
    "media": { "390 px": "phone.png", "Desktop": "desktop.png", "Transition": "open.mp4" }
  }
]
```

Run [the renderer](scripts/render.py) with
`python3 <skill-dir>/scripts/render.py <dir>/gallery.json`. Open the generated `gallery.html`, play
every clip, and verify every capture matches its caption and shows the requested change or state.
Return one link to `gallery.html` and note any gaps, including changes captures cannot show.
