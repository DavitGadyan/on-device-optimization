---
version: 1
slug: "pocketvision-twin-web-src-app-tsx"
primary_target: "pocketvision/twin/web/src/App.tsx"
related_targets: ["pocketvision/twin/web/src/Screen.tsx"]
---

# PocketVision desktop twin: live console

Scope: the twin's single page, `pocketvision/twin/web`. Visitor mode: Operate. This screen sets the live-screen pattern for the other five apps.

Audience and job: hiring engineers watching a recording first, customer engineers hands-on second. They need to see what is running, on what, at what precision and how fast, and trust it.

Content: live camera or sample image with real detections, per-class counts, per-stage latency of the last frame, exported variants with accuracy, twin and device latency records in separate panels, model facts, session summary, measurement definitions.

Constraints: no number without a record; twin never shares a table with a device; brand follows davidgadyan.com (Rubik, achromatic ink scale, green status dot only).

Approved comp: `.impeccable/mocks/decision/pipeline.png` (user, 2026-12-07). Its figures are illustrative; the build shows only measured values.

Decisions that depart from the comp, stated: Rubik is used where font-match ranked Golos Text first for the wordmark (brand commitment); all stage labels are one grey (the comp darkens two of five inconsistently); count rows sort by count then name; detection boxes come from the model, so their positions follow the frame.

Open: none for this surface.

## Direction contract

THESIS: The frame's journey is the layout. Capture, letterbox, inference, decode and overlay stand as five columns with their own latency; refuses the feed-plus-sidebar-of-stat-tiles console.

OWN-WORLD: Rubik throughout; charcoal `#2b2c2f` identity bar; white 22px-radius cards on `#f6f6f6`; bold wide-tracked uppercase titles under a short thick rule; one charcoal-filled cell; green only as a status dot.

STORY: The viewer reads what is running in the bar, sees it detect, sees where each millisecond goes, then scrolls to variants and records and finds the device column honestly empty.

FIRST VIEWPORT: 64px bar (wordmark, model, runtime, precision, input, twin pill). Feed 64% wide at 2:1 with white boxes and charcoal tags; counts card beside it with large numerals. Full-width five-column pipeline band below, inference cell charcoal. Controls start the second viewport.

FORM: Pipeline strip, candidate 6 of 7; seed key fae6c9c2.

FINISH: unreviewed and undocumented is unfinished; this build ends with the finish review, the verdict, DESIGN.md, and every shipping raster carrying its provenance
