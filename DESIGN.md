---
name: Edge Showcase (@edge/ui-kit)
description: Shared console system for six on-device ML apps; charcoal and paper, one status green, every number measured or absent.
colors:
  ink-900: "#212121"
  ink-800: "#2b2c2f"
  ink-700: "#313131"
  ink-500: "#4d4d4d"
  ink-400: "#6f6f6f"
  ink-300: "#999999"
  ink-200: "#cfcfcf"
  ink-100: "#e6e6e6"
  paper-0: "#ffffff"
  paper-50: "#fafafa"
  paper-100: "#f6f6f6"
  accent: "#1faa55"
  focus: "#ffd600"
  warn: "#b26a00"
  danger: "#b3261e"
  text-on-dark-muted: "#c9c9c9"
  track: "#d7d7d7"
typography:
  wordmark:
    fontFamily: "Rubik Variable, Rubik, ui-sans-serif, system-ui, sans-serif"
    fontSize: "2rem"
    fontWeight: 700
    lineHeight: 1
    letterSpacing: "0.135em"
  metric-xl:
    fontFamily: "Rubik Variable, Rubik, ui-sans-serif, system-ui, sans-serif"
    fontSize: "3.875rem"
    fontWeight: 800
    lineHeight: 1
    letterSpacing: "-0.02em"
    fontFeature: "tnum"
  metric:
    fontFamily: "Rubik Variable, Rubik, ui-sans-serif, system-ui, sans-serif"
    fontSize: "2.875rem"
    fontWeight: 700
    lineHeight: "2.75rem"
    letterSpacing: "0.035em"
    fontFeature: "tnum"
  headline:
    fontFamily: "Rubik Variable, Rubik, ui-sans-serif, system-ui, sans-serif"
    fontSize: "2.5625rem"
    fontWeight: 700
    lineHeight: 1.1
    letterSpacing: "0.125em"
  title:
    fontFamily: "Rubik Variable, Rubik, ui-sans-serif, system-ui, sans-serif"
    fontSize: "1.5625rem"
    fontWeight: 700
    lineHeight: 1.1
    letterSpacing: "0.125em"
  stage-label:
    fontFamily: "Rubik Variable, Rubik, ui-sans-serif, system-ui, sans-serif"
    fontSize: "1.5625rem"
    fontWeight: 700
    lineHeight: "1.625rem"
    letterSpacing: "0.175em"
  count-name:
    fontFamily: "Rubik Variable, Rubik, ui-sans-serif, system-ui, sans-serif"
    fontSize: "1.8125rem"
    fontWeight: 700
    lineHeight: "3.25rem"
    letterSpacing: "0.2em"
  identity:
    fontFamily: "Rubik Variable, Rubik, ui-sans-serif, system-ui, sans-serif"
    fontSize: "1.1875rem"
    fontWeight: 600
    lineHeight: 1
    letterSpacing: "0.14em"
  body:
    fontFamily: "Rubik Variable, Rubik, ui-sans-serif, system-ui, sans-serif"
    fontSize: "1.0625rem"
    fontWeight: 400
    lineHeight: 1.5
    fontFeature: "tnum"
  body-sm:
    fontFamily: "Rubik Variable, Rubik, ui-sans-serif, system-ui, sans-serif"
    fontSize: "0.9375rem"
    fontWeight: 400
    lineHeight: 1.5
    fontFeature: "tnum"
  caption:
    fontFamily: "Rubik Variable, Rubik, ui-sans-serif, system-ui, sans-serif"
    fontSize: "0.8125rem"
    fontWeight: 400
    lineHeight: 1.5
  label:
    fontFamily: "Rubik Variable, Rubik, ui-sans-serif, system-ui, sans-serif"
    fontSize: "0.75rem"
    fontWeight: 700
    lineHeight: 1.9
    letterSpacing: "0.175em"
  button:
    fontFamily: "Rubik Variable, Rubik, ui-sans-serif, system-ui, sans-serif"
    fontSize: "0.8125rem"
    fontWeight: 500
    letterSpacing: "0.175em"
  tag:
    fontFamily: "Rubik Variable, Rubik, ui-sans-serif, system-ui, sans-serif"
    fontSize: "1.0625rem"
    fontWeight: 700
    lineHeight: "1.875rem"
  mono:
    fontFamily: "ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace"
    fontSize: "0.92em"
rounded:
  none: "0"
  tag: "0.3125rem"
  media: "1.125rem"
  card: "1.375rem"
  pill: "62.4375rem"
spacing:
  space-2: "0.5rem"
  space-3: "0.75rem"
  space-4: "1rem"
  space-5: "1.375rem"
  space-6: "1.75rem"
  space-7: "2.5rem"
  space-8: "4rem"
  gutter: "1.25rem"
components:
  app-bar:
    backgroundColor: "{colors.ink-800}"
    textColor: "{colors.paper-0}"
    typography: "{typography.wordmark}"
    height: "4rem"
    padding: "0 2.25rem"
  status-pill:
    textColor: "{colors.paper-0}"
    typography: "{typography.identity}"
    rounded: "{rounded.pill}"
    height: "2.5rem"
    padding: "0 1.125rem 0 1rem"
  status-dot-live:
    backgroundColor: "{colors.accent}"
    rounded: "{rounded.pill}"
    size: "0.875rem"
  section-title:
    textColor: "{colors.ink-400}"
    typography: "{typography.headline}"
  section-title-md:
    textColor: "{colors.ink-400}"
    typography: "{typography.title}"
  card:
    backgroundColor: "{colors.paper-0}"
    rounded: "{rounded.card}"
    padding: "{spacing.space-6}"
  card-device:
    backgroundColor: "{colors.ink-700}"
    textColor: "{colors.paper-0}"
    rounded: "{rounded.card}"
    padding: "{spacing.space-6}"
  pipeline-stage:
    backgroundColor: "{colors.paper-0}"
    textColor: "{colors.ink-900}"
    typography: "{typography.metric}"
    padding: "1.375rem 1.375rem 1.5rem"
  pipeline-stage-emphasis:
    backgroundColor: "{colors.ink-800}"
    textColor: "{colors.paper-0}"
    typography: "{typography.metric}"
    padding: "1.375rem 1.375rem 1.5rem"
  pipeline-bar:
    backgroundColor: "{colors.track}"
    rounded: "{rounded.tag}"
    height: "0.5625rem"
    width: "13rem"
  feed:
    backgroundColor: "{colors.ink-900}"
    rounded: "{rounded.media}"
  feed-tag:
    backgroundColor: "{colors.ink-900}"
    textColor: "{colors.paper-0}"
    typography: "{typography.tag}"
    rounded: "{rounded.tag}"
    padding: "0 0.625rem"
  button:
    textColor: "{colors.ink-500}"
    typography: "{typography.button}"
    rounded: "{rounded.none}"
    height: "2.75rem"
    padding: "0 1.5rem"
  button-hover:
    backgroundColor: "{colors.ink-500}"
    textColor: "{colors.paper-0}"
  button-active:
    backgroundColor: "{colors.ink-900}"
    textColor: "{colors.paper-0}"
  button-pressed:
    backgroundColor: "{colors.ink-900}"
    textColor: "{colors.paper-0}"
  button-dark:
    textColor: "{colors.paper-0}"
    typography: "{typography.button}"
    rounded: "{rounded.none}"
    height: "2.75rem"
  button-dark-hover:
    backgroundColor: "{colors.paper-0}"
    textColor: "{colors.ink-900}"
  chip-on:
    backgroundColor: "{colors.ink-500}"
    textColor: "{colors.paper-0}"
    typography: "{typography.caption}"
    rounded: "{rounded.none}"
    height: "2.25rem"
    padding: "0 0.875rem"
  chip-off:
    textColor: "{colors.ink-400}"
    typography: "{typography.caption}"
    rounded: "{rounded.none}"
    height: "2.25rem"
    padding: "0 0.875rem"
  select:
    backgroundColor: "{colors.paper-0}"
    textColor: "{colors.ink-900}"
    typography: "{typography.body-sm}"
    rounded: "{rounded.none}"
    height: "2.5rem"
    padding: "0 2.125rem 0 0.75rem"
  table-header:
    textColor: "{colors.ink-400}"
    typography: "{typography.label}"
    padding: "0.75rem 1rem"
  table-cell:
    textColor: "{colors.ink-900}"
    typography: "{typography.body-sm}"
    padding: "0.75rem 1rem"
  notice:
    backgroundColor: "{colors.paper-0}"
    textColor: "{colors.ink-900}"
    typography: "{typography.body-sm}"
    rounded: "{rounded.none}"
    padding: "1rem 1.375rem"
---

# Design System: Edge Showcase (@edge/ui-kit)

Source of truth: `foundation/ui-kit/src/styles/tokens.css`, `base.css`, `kit.css`. First consumer: PocketVision desktop twin (`pocketvision/twin/web`). Recorded from the build on 2026-12-07; where PRODUCT.md and the build differ, the build is recorded and the difference is noted.

**Platform-neutral reading.** Every token is a value plus a role. CSS custom-property names are given alongside for the web kit; the Jetpack Compose theme maps the same roles at 1rem = 16sp for type and 16dp for space and radius. Letter-spacing in em converts as em multiplied by the font size in sp. Hex values are canonical on both platforms.

## Overview

**Creative North Star: "The Instrument Panel"**

A live console that reads like a calibrated instrument: a charcoal bar that names what is running, a camera feed as the subject, and one strip that lays out a frame's journey stage by stage, with the model call filled in charcoal. Everything is achromatic Rubik on white and near-white paper, matched to davidgadyan.com; color appears only to say a source is live, or to mark where the keyboard is.

Density is high but slow to read: very few elements per viewport, set large, in bold tracked capitals, so the screen survives being watched in a screen recording. Numbers are the content, and a number exists only if a recorded run produced it; otherwise the interface says, in plain lowercase words, "not yet measured". Desktop-twin results and device results are kept in separate panels with different grounds so the two can never be read as one.

Motion exists only to report state. The live dot breathes; pipeline share bars rescale. Nothing else moves.

**Key Characteristics:**
- Rubik for everything; uppercase with wide tracking for names, labels and metrics; sentence case for prose.
- Achromatic ink and paper; green is a status signal, never decoration.
- The pipeline strip (capture / letterbox / inference / decode / overlay) is the signature of every live screen.
- Measured or absent: real values with tabular figures, or the literal "not yet measured".
- Square controls, rounded containers, one soft card shadow.

## Colors

An achromatic charcoal-and-paper ink scale with one functional green and one focus yellow; color carries meaning, never mood.

| Role | Token | Value | CSS name |
|---|---|---|---|
| Ground (page) | paper-100 | #f6f6f6 | `--ground` |
| Surface (cards, notices, selects) | paper-0 | #ffffff | `--surface` |
| Row hover | paper-50 | #fafafa | `--paper-50` |
| Bar (app bar, emphasis stage) | ink-800 | #2b2c2f | `--bar` |
| Device-record surface | ink-700 | #313131 | `--ink-700` |
| Text | ink-900 | #212121 | `--text` |
| Text muted (titles, labels, captions) | ink-400 | #6f6f6f | `--text-muted` |
| Text on dark | paper-0 | #ffffff | `--text-on-dark` |
| Text on dark, muted | text-on-dark-muted | #c9c9c9 | `--text-on-dark-muted` |
| Line (row rules) | ink-100 | #e6e6e6 | `--line` |
| Line strong (stage dividers) | ink-200 | #cfcfcf | `--line-strong` |
| Meter track | track | #d7d7d7 | `--track` |
| Live status | accent | #1faa55 | `--accent` |
| Focus ring | focus | #ffd600 | `--focus` |
| Warning status | warn | #b26a00 | `--warn` |
| Error status | danger | #b3261e | `--danger` |

### Primary
- **Live Signal Green** (#1faa55): the one accent. Fills the status dot when a source is live (camera running, sample loaded and inferring) and drives the dot's breathing halo. Nothing else.

### Neutral
- **Charcoal Bar** (#2b2c2f): the app bar and the emphasised pipeline stage (inference). The darkest field on a live screen.
- **Ink** (#212121): body text, meter fills, the feed's letterbox field, table header rules, the pressed button.
- **Device Charcoal** (#313131): the ground of any panel holding records from a physical device.
- **Graphite** (#4d4d4d): default button outline and label, active chip fill, select outline, lead and prose text.
- **Muted Ink** (#6f6f6f): section titles, stage labels, table headers, captions, the "not yet measured" text. Passes AA on both white and #f6f6f6.
- **Ash** (#999999): idle dot, dashed outline of an off chip, scrollbar thumb.
- **Rules** (#cfcfcf, #e6e6e6, #d7d7d7): stage dividers, table row rules, meter tracks.
- **Paper** (#ffffff, #fafafa, #f6f6f6): surface, row hover, page ground.

### Status (functional, not accents)
- **Focus Yellow** (#ffd600): the 3px focus outline only.
- **Amber** (#b26a00) and **Signal Red** (#b3261e): warning and error dots; red also borders error notices.

**The Status-Only Green Rule.** Green appears only as a status dot (and its halo) beside a word that says the same thing. If removing the green loses information, the design is wrong.

**The Yellow Means Keyboard Rule.** #ffd600 is reserved for the focus outline. It never fills, highlights or decorates.

**The Twin Is Paper, Device Is Charcoal Rule.** Desktop-twin records sit on white cards; device records sit on Device Charcoal with inverted type. The two grounds never swap, and the two record sets never share a table.

## Typography

**Display Font:** Rubik Variable (bundled via @fontsource-variable/rubik; fallback Rubik, ui-sans-serif, system-ui)
**Body Font:** Rubik Variable
**Label/Mono Font:** ui-monospace stack, only for file names, versions and paths

**Character:** One geometric-soft sans at very different weights and trackings: heavy tabular numerals and wide-tracked capitals for the instrument readings, plain 400-weight sentence case for explanation. Rubik is bundled so every app renders identically offline.

The scale is fixed rem steps (ratio about 1.2): 0.75, 0.8125, 0.9375, 1.0625, 1.1875, 1.5625, 1.8125, 2.5625, 2.875, 3.875rem (`--fs-12` through `--fs-62`, named for their pixel size at 16px).

### Hierarchy
- **Wordmark** (700, 2rem, 0.135em, uppercase): the app name in the app bar. One per screen.
- **Metric XL** (800, 3.875rem, -0.02em, tabular): live counts.
- **Metric** (700, 2.875rem, 0.035em, uppercase, tabular): pipeline stage latencies ("70.0 MS").
- **Headline** (700, 2.5625rem, 1.1, 0.125em, uppercase, muted): section titles, with the short thick rule above.
- **Title** (700, 1.5625rem, 0.125em, uppercase): panel titles (Desktop twin, Device record); stage labels use the same size at 0.175em.
- **Count name** (700, 1.8125rem, 0.2em, uppercase): class names beside counts.
- **Identity** (600, 1.1875rem, 0.14em, uppercase): what is running (model, runtime, precision, input size) in the app bar, and the status pill.
- **Body** (400, 1.0625rem, 1.5, tabular): default text. Leads and prose cap at 70ch.
- **Body small** (400, 0.9375rem): tables, facts, notices, selects.
- **Caption** (400, 0.8125rem): table notes, the strip caption, chip text.
- **Label** (700, 0.75rem, 0.175em, uppercase, muted): table column headers, fact terms, field labels, stacked-table cell labels.
- **Button** (500, 0.8125rem, 0.175em, uppercase).

**The Tracked Caps Rule.** Names, labels and readings are uppercase and widely tracked (0.1em to 0.2em); prose, captions, select values and the not-measured phrase are sentence case with no tracking. Never mix within one element.

**The Measured or Absent Rule.** Every number on screen comes from a recorded run, shown with tabular figures and no invented precision (below 100 ms one decimal, at or above 100 ms none). Without a record the slot shows the literal words "not yet measured" (`NOT_MEASURED`), in Muted Ink, sentence case, at body size and weight 500 inside the pipeline strip, never a zero, dash or placeholder figure. A table row with no run says so in words ("No run recorded on this machine yet.").

**The Tabular Rule.** `font-variant-numeric: tabular-nums` is set on the body, so changing latencies never jitter.

## Layout

A console, not a page. With `html[data-scale="console"]` the root size follows the viewport between about 1100px and 1600px wide (`clamp(0.82rem, 100vw / 84, 1.1875rem)`, 16px at 1344px), so the composition holds at any desktop width and in recordings. Below 1100px the root returns to the user's size and structure changes instead.

**Live screen order (every app):** app bar (4rem tall) naming the app, what is running, and a status pill at the end; then the feed and its side panel (feed about 862:420 against the counts card, 1.4375rem gap); then the pipeline strip with a one-line caption above; then controls; then the record sections. Controls sit below the strip, never over the feed.

**Spacing rhythm:** 0.5 / 0.75 / 1 / 1.375 / 1.75 / 2.5 / 4rem steps, page gutter 1.25rem (1rem under 480px). Record sections are a single column, max-width 84rem, 4rem apart, title to content 1.75rem; card padding 1.75rem.

**Responsive behavior (observed):**
- Under 1180px: the app bar wraps; the identity row drops below the wordmark and scrolls horizontally; wordmark steps to 1.5rem.
- Under 1100px: console scale off; metric and title steps shrink (3.875 to 3rem, 2.875 to 2.125rem, 2.5625 to 2rem).
- Under 900px: feed and counts stack (feed 4:3); counts go two-up; the pipeline strip becomes one row per stage (label left, value right, bar full width beneath, dividers horizontal); two-up panels stack.
- Under 37.5rem (600px): tables with stacking enabled reflow so each row becomes a block of label/value pairs; no column ever hides off-screen.
- Under 480px: counts single column; feed tags step down to 0.8125rem.

**The Pipeline Strip Rule.** Every app's live screen carries one pipeline strip, one column per stage of the frame's journey (capture / letterbox / inference / decode / overlay for vision; the app's own stages otherwise), each with its measured latency and its share of the frame as a bar. The model-call stage is filled in Charcoal Bar. It is a strip of facts, never a decorative diagram.

**The Feed Is the Subject Rule.** The feed (camera, waveform, map) gets the largest field on the first viewport. Panels sit beside it, controls below it, and only detection boxes and tags overlay it.

**The Reflow Rule.** Tables never truncate or hide columns: they scroll inside their own wrapper on wide screens and reflow to label/value blocks below 37.5rem.

## Elevation & Depth

Mostly flat with one soft lift. Cards (feed side panel, pipeline strip, record panels) carry a single low, diffuse shadow; everything else is flat and separated by tone (paper on #f6f6f6 ground, charcoal fields) or by 1 to 2px rules.

### Shadow Vocabulary
- **Card** (`box-shadow: 0 0.625rem 1.875rem -1.125rem rgba(33,33,33,0.35), 0 1px 2px rgba(33,33,33,0.05)`): every card container. No other resting shadow exists.
- **Live halo** (`box-shadow: 0 0 0 0.3125rem rgba(31,170,85,0.28)` at peak): animated on the live dot only.
- **Idle ring** (`inset 0 0 0 2px currentColor`): the hollow idle dot.

**The One Shadow Rule.** Containers have one shadow, at rest, and it never changes on hover. Depth for state comes from fills (charcoal stage, pressed button), not from lifting.

## Shapes

Square controls inside rounded containers. Buttons, chips, selects and notices have square corners (0) with 2px outlines; cards are generously rounded (1.375rem, 22px), the feed slightly less (1.125rem, 18px), detection tags and meter bars barely (0.3125rem). The full pill is reserved for the status pill and dots.

Recurring geometry: a short thick bar above each section title (5.25rem by 0.4375rem; 3.625rem by 0.375rem for medium titles) and above each pipeline stage label. Detection boxes are 2px white strokes with a 1px translucent ink outline so they read on any image.

PRODUCT.md records card radius as 16px from the website; the build ships 22px and is recorded here as the system value.

**The Square Control, Round Container Rule.** Anything you press is square; anything that holds content is rounded; only status is a pill.

## Components

### Buttons
Quiet outlined capitals that fill on contact.
- **Shape:** square (0), 2px outline in currentColor, min height 2.75rem, 0 1.5rem padding.
- **Default:** transparent fill, Graphite outline and label, Button type.
- **Hover / Active:** fill Graphite with white label (hover), Ink (active); 180ms ease-out on background and color only. Focus: 3px yellow outline, 2px offset.
- **Pressed (toggle):** Ink fill, white label, `aria-pressed`.
- **Dark tone:** white outline and label on charcoal; hover inverts to white fill and Ink label.
- **Disabled:** 45% opacity, transparent fill, not-allowed cursor. **Busy:** progress cursor and a label that says what is running ("Benchmark running").

### Chips (class filters)
- **Style:** square, 2.25rem tall, caption type. On: Graphite fill, white text, solid outline. Off: transparent, dashed Ash outline, Muted Ink text, still pressable.
- Preceded by a Label-style group name ("Show classes").

### Cards / Containers
- **Corner Style:** 1.375rem.
- **Background:** white for twin and neutral content; Device Charcoal for device records (table rules at 16% white, headers in muted on-dark).
- **Shadow Strategy:** the single Card shadow.
- **Internal Padding:** 1.75rem (1.375rem by 1rem under 900px).

### Inputs / Fields
- **Style:** label in Label type stacked above the control; select is square, 2px Graphite outline, white fill, body-small text, 2.5rem tall; range input tinted Ink.
- **Focus:** the global 3px yellow outline.

### Navigation (app bar)
- Charcoal Bar, 4rem tall, wordmark left, the running configuration as tracked capitals (model, runtime, precision, input size), status pill at the end. The bar always says what is running; it carries no links.

### Status Pill and Dot
- Pill: 2px currentColor outline, full radius, 2.5rem tall, a 0.875rem dot plus words ("TWIN · SAMPLE"). Tones: live (green, breathing), idle (hollow ring), warn (amber), error (red).
- **The Dot Plus Words Rule.** Status is always a dot and a label; color is never the only carrier.

### Section Title
- Muted Ink, 700, uppercase, 0.125em tracking, short thick rule above in currentColor. Large (headline) for sections, medium (title) for panels; dark tone on charcoal.

### Pipeline Strip (signature)
- One card, a grid of equal columns (one per stage). Each stage: tracked stage label with its short rule, latency in Metric type, and a meter (13rem max, 0.5625rem tall, Ink on #d7d7d7) whose fill is `scaleX(share)` with transform origin left, 180ms ease-out. Stages divided by 2px Line Strong rules inset 1rem top and bottom.
- The emphasised stage (the model call) is filled Charcoal Bar with white label, value and meter, and drops its dividers.
- Empty stage: "not yet measured" in Muted Ink, sentence case. Meter is exposed as `role="meter"` with the stage's share in percent.

### Feed Stage
- Media-radius figure on an Ink field; image, video or canvas fills it (cover by default, contain on request). Overlay holds detection boxes and charcoal tags (`class 0.91`, bold, 0.3125rem radius). Tags are placed so they never cover each other: above the box, inside its top edge, below, inside its bottom edge, then stepping down inside the box, in descending confidence order.
- Messages inside the feed (permission, no camera, errors) are a centered charcoal plate, max 46ch, white title and muted body, with a dark-tone button.

### Counts
- Rows of Metric XL numeral and Count-name class, 3.25rem rhythm; overflow becomes a plain sentence ("and 1 more class"); empty state in Muted Ink body.

### Tables and Facts
- Header cells: Label type, Muted Ink, 2px Ink rule beneath. Rows: body-small, 1px Line rule, Paper 50 hover. Numeric columns right-aligned and kept on one line; text cells wrap. Caption and note above in caption type.
- Facts (model info, run conditions): term in Label type, value in body-small; versions, artifacts and paths in mono.

### Notice
- Square, 2px Ink border (Signal Red for errors), white fill, dot plus text. States honest limits in the UI.

**The Motion Is State Rule.** Only two things animate: the live dot's halo (2.4s ease-out loop) and meter fills (transform scaleX, 180ms ease-out). Button fills transition color only. Nothing enters, slides or fades for effect, and `prefers-reduced-motion` reduces all durations to near zero.

## Do's and Don'ts

### Do:
- **Do** build every web UI from `@edge/ui-kit` and its tokens; the Compose theme takes the same hex values and roles at 1rem = 16sp/dp.
- **Do** put one pipeline strip on every live screen, model-call stage in Charcoal Bar.
- **Do** render every metric through the measured-or-absent path: a recorded value with tabular figures, or the literal "not yet measured".
- **Do** keep desktop-twin records on white cards and device records on Device Charcoal, in separate tables, each with a note saying which it is.
- **Do** say what is running in the app bar: model, runtime, precision, input size, plus a status pill with dot and words.
- **Do** set `data-scale="console"` on the html element of live consoles.
- **Do** enable stacking on every data table so it reflows to label/value blocks below 37.5rem.
- **Do** keep controls below the strip and outside the feed.

### Don't:
- **Don't** use green for anything but a live status dot, and never without its label.
- **Don't** use #ffd600 for anything but the focus outline.
- **Don't** show an estimated, placeholder or zero figure where no run exists, and don't show FPS or "real-time" claims without a device record.
- **Don't** put twin and device numbers in one table, or style them so they could be confused.
- **Don't** round buttons, chips, selects or notices; don't make anything except status a pill.
- **Don't** add hover lifts or extra shadows; the card shadow is the only one.
- **Don't** animate anything that is not reporting state, and don't animate width or height (meters use transform).
- **Don't** introduce a second typeface or system display font; Rubik is bundled for every app.
