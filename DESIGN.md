---
name: Minload Studio
description: A desktop media workspace where every job rides one petrol line from Source to Saved.
colors:
  rail: "#0d0f11"
  ground: "#131618"
  ground-top: "#171b1e"
  panel-top: "#182529"
  panel: "#141e22"
  raised: "#1b282d"
  hover: "#213238"
  inset: "#0c1113"
  line: "#243136"
  line-strong: "#33454c"
  track: "#252f33"
  ink: "#e6eef0"
  ink-2: "#a3b5bb"
  ink-3: "#7f959d"
  petrol: "#33b8c9"
  petrol-hi: "#5ccbd8"
  petrol-deep: "#11788a"
  petrol-wash: "#123139"
  petrol-line: "#1f5862"
  ink-on-petrol: "#03181c"
  amber: "#e8b65a"
  amber-wash: "#2a2517"
  amber-line: "#5a4a24"
  scarlet: "#f07468"
  scarlet-wash: "#2f1a1b"
  scarlet-line: "#64302d"
typography:
  page:
    fontFamily: "Overpass"
    fontSize: "26px"
    fontWeight: 700
    letterSpacing: "-0.3px"
  large:
    fontFamily: "Overpass"
    fontSize: "19px"
    fontWeight: 600
  title:
    fontFamily: "Overpass"
    fontSize: "16px"
    fontWeight: 600
  body:
    fontFamily: "Overpass"
    fontSize: "14px"
    fontWeight: 400
  small:
    fontFamily: "Overpass"
    fontSize: "13px"
    fontWeight: 400
  meta:
    fontFamily: "Overpass"
    fontSize: "12px"
    fontWeight: 400
    fontFeature: "tnum"
  caps:
    fontFamily: "Overpass"
    fontSize: "11px"
    fontWeight: 700
    letterSpacing: "1.3px"
  data:
    fontFamily: "Overpass Mono"
    fontSize: "12px"
    fontWeight: 400
rounded:
  control: "7px"
  panel: "11px"
  pill: "12px"
spacing:
  xs: "4px"
  sm: "8px"
  md: "12px"
  station: "14px"
  lg: "16px"
  panel: "20px"
  sheet: "24px"
  gutter: "28px"
components:
  button-primary:
    backgroundColor: "{colors.petrol}"
    textColor: "{colors.ink-on-petrol}"
    typography: "{typography.body}"
    rounded: "{rounded.control}"
    height: "38px"
    padding: "0 15px"
  button-primary-hover:
    backgroundColor: "{colors.petrol-hi}"
  button-secondary:
    backgroundColor: "{colors.raised}"
    textColor: "{colors.ink}"
    rounded: "{rounded.control}"
    height: "38px"
  button-secondary-hover:
    backgroundColor: "{colors.hover}"
  button-ghost:
    backgroundColor: "transparent"
    textColor: "{colors.ink-2}"
    rounded: "{rounded.control}"
    height: "38px"
  button-danger-hover:
    backgroundColor: "{colors.scarlet-wash}"
    textColor: "{colors.scarlet}"
  button-compact:
    height: "30px"
    typography: "{typography.small}"
  chip:
    backgroundColor: "{colors.raised}"
    textColor: "{colors.ink-2}"
    typography: "{typography.small}"
    rounded: "{rounded.control}"
    height: "32px"
  chip-selected:
    backgroundColor: "{colors.petrol-wash}"
    textColor: "{colors.ink}"
  field:
    backgroundColor: "{colors.inset}"
    textColor: "{colors.ink}"
    typography: "{typography.body}"
    rounded: "{rounded.control}"
    height: "38px"
    padding: "0 12px"
  tag:
    backgroundColor: "{colors.raised}"
    textColor: "{colors.ink-2}"
    typography: "{typography.meta}"
    rounded: "{rounded.pill}"
    height: "24px"
  panel:
    backgroundColor: "{colors.panel}"
    rounded: "{rounded.panel}"
    padding: "20px"
  nav-item-active:
    backgroundColor: "{colors.petrol-wash}"
    textColor: "{colors.ink}"
    height: "42px"
  rail:
    backgroundColor: "{colors.rail}"
    width: "228px"
---

# Design System: Minload Studio

## Overview

**Creative North Star: "The Night Line"**

Minload is a transit diagram drawn in graphite-petrol enamel. A job is a journey: Source, Inspect, Output, Queue and Saved are stations on one disciplined line across the top of the work area, the line lights station by station as the user advances, and every job in Activity rides its own miniature of that line. History reads as an arrivals board, Engines as a service-status board.

The world is dark only (the light theme was removed). Grounds step from a charcoal rail through a graphite work ground to petrol-tinted enamel panels, each tier a hair lighter and cooler than the last. One line ink, petrol cyan derived from the logo, carries the route, the current stop, the primary action, focus and progress; nothing else is cyan. Amber and scarlet appear only when something is degraded or has failed. Density is calm desktop: one prominent panel at a time, later stations collapsed to a single quiet row that names what unlocks them.

It refuses the centred form column with a numbered stepper and the flat card dashboard.

**Key Characteristics:**
- One petrol line ink; amber and scarlet only with meaning.
- Four enamel tiers with top-lit gradients and hairline borders.
- The route strip is the signature and appears on every task page.
- Overpass throughout; tracked caps only on station labels and column heads.
- Authored one-stroke line icons, recoloured live.
- Motion is short, eased out, and drops to zero when the OS turns animations off.

## Colors

A near-monochrome graphite-petrol ground with one cyan line and two warning inks held in reserve.

### Primary
- **Line Petrol** (petrol): the route's lit track, passed stations, the primary button, focus rings (2 px, 3 px outside the control), progress bars, toggles when on. **Petrol Bright** (petrol-hi) is its hover and its glyph colour on dark (active nav icon, selected chip icon, links). **Petrol Deep** (petrol-deep) starts the route gradient, fills a checked toggle and is the text-selection colour. **Petrol Wash** / **Petrol Line** are the selected-state fill and border (active nav item, selected chip, current station panel border, running job border). **Ink on Petrol** is text on the primary button.

### Tertiary (meaning only)
- **Signal Amber** (amber, with amber-wash fill and amber-line border): degraded or attention. Setup needed, cancelled or stopped jobs, a warn station, the nav dot on Engines when downloads are not ready.
- **Fault Scarlet** (scarlet, with scarlet-wash and scarlet-line): failure only. A failed station and the leg into it, a failed job card, danger buttons on hover, error toasts.

### Neutral
- **Charcoal Rail** (rail): the left navigation rail, darkest tier, under a short gradient from #111416.
- **Graphite Ground** (ground, ground-top): the work area, washed from ground-top at the top edge into ground by 35%.
- **Enamel Panel** (panel-top to panel): raised panels, gradient top to 45%. **Raised** (raised) for secondary buttons, chips, tags; **Hover** (hover) one step up.
- **Inset** (inset): fields, segmented tracks, log well, the darkest surface inside a panel.
- **Hairline** (line) and **Hairline Strong** (line-strong): borders a step lighter than their surface; strong for hover and ahead-station rings. **Track** (track): unlit route and progress track.
- **Porcelain** (ink), **Mist** (ink-2), **Slate** (ink-3): primary, secondary and tertiary text. Slate also marks disabled text and queued status.

### Named Rules
**The One Line Rule.** Petrol is the line ink. If an element is cyan it is the route, the current stop, the primary action, focus or progress. Decoration never borrows it.

**The Meaning-Only Rule.** Amber means attention or stopped; scarlet means failed. Neither is used for emphasis, brand or variety, and every amber/scarlet surface uses its own wash + line pair, never a raw fill.

## Typography

**Body Font:** Overpass (Regular, Medium, SemiBold, Bold; self-hosted, OFL)
**Label/Mono Font:** Overpass Mono (Regular, SemiBold), for paths, file names and the engine log

**Character:** Overpass is a wayfinding sans descended from highway signage, so the station signs, titles and body all speak one voice. The mono face appears only where the text is data.

### Hierarchy
- **Page** (Bold 700, 26 px, -0.3 px tracking): page title in the top bar, one per page, with a 13 px Mist subtitle beneath. No label above it.
- **Large** (SemiBold, 19 px): sheet titles, the Welcome panel, preview titles, empty states.
- **Title** (SemiBold, 16 px): station panel titles, Arrival headline.
- **Body** (Regular, 14 px): default text, buttons, fields, nav labels.
- **Small** (13 px): secondary lines, chips, compact buttons, callout body, toasts.
- **Meta** (12 px, tabular figures): job meta, station details, tags, percentages, sizes, times.
- **Caps** (Bold 700, 11 px, 1.3 px tracking, uppercase, Slate by default): station labels on the route strip and table column heads only.
- **Data** (Overpass Mono, 12 px): paths and file names, middle-elided.

### Named Rules
**The Station Sign Rule.** Tracked uppercase belongs to station names and column heads. Nothing else is set in caps: no kickers, eyebrows or section labels above headings.

**The Tabular Rule.** Every time, size, speed, ETA and percentage uses tabular figures (`tnum`) so numbers do not jitter while a job runs.

## Layout

Fixed desktop shell, minimum window 1000 x 660 (opens at up to 1440 x 880). A 228 px rail on the left (logo, five nav items at 42 px, service status card at the foot). The work area has a 72 px top bar whose title shares the content lane's left edge, so each page has one spine. The content lane is centred, 900 px wide (1040 px on History), never closer than 28 px to the work-area edges. At window widths of 1260 px and above, Activity can be pinned as a 348 px right column; below that it is a 360 px drawer that slides over the work area with a scrim. Rhythm is 4 / 8 / 12 / 14 / 16 / 20 / 24: 8 between buttons in a row, 14 between rows inside an open station, 20 panel padding, 24 sheet padding. Station panel heads are 58 px tall with the station dot centred 22 px from the left edge.

## Elevation & Depth

A hybrid: depth comes first from tonal tiers (rail < ground < panel < raised), then from three cues on a raised surface: a top-lit vertical gradient, a 1 px hairline border, and a faint 1 px inner highlight (#0dffffff) along the top edge. Soft offset shadows (Qt RectangularShadow) sit only under surfaces that genuinely float or hold the active task.

### Shadow Vocabulary
- **Panel** (offset y 10, blur 28, spread -6, #80000000): raised panels; on station panels only while they are the current stop.
- **Toast** (offset y 8, blur 24, spread -4, #99000000): transient notices.
- **Drawer** (offset x -10, blur 36, spread -6, #cc000000): the narrow-window Activity drawer.
- **Sheet** (offset y 18, blur 48, spread -8, #cc000000): modal sheets over a #b3040a0c scrim.

### Named Rules
**The Current-Stop Lift Rule.** Only the active station panel is lifted; passed and ahead stations sit flat on the ground with a hairline. Lift marks where the user is.

## Shapes

Two corner radii carry nearly everything: 7 px on controls (buttons, chips, fields, segmented track, inset wells) and 11 px on containers (panels, job cards, callouts). Tags are full pills (12 px on a 24 px height). Stations, the train and status dots are circles; the train is an 18 x 10 capsule. Focus rings sit 3 px outside a control at radius + 3, so they never shift layout. Icons are authored on a 24-unit grid as single open strokes, round caps and joins, 1.5 px at 16 px and below, 1.7 px above.

## Components

### Buttons
Tactile and quiet; one vocabulary for the whole app.
- **Shape:** 7 px radius, 38 px tall (30 px compact), SemiBold label, optional leading or trailing 17 px icon (15 px compact); icon-only buttons are square and always carry a tooltip.
- **Primary:** petrol gradient (petrol lightened 7% at top to petrol), lighter petrol hairline, Ink on Petrol label. One per panel, bottom-right of the active panel.
- **Secondary:** raised-to-panel gradient with a hairline; hover steps to the hover tone and line-strong border.
- **Ghost:** no fill or border until hover; Mist label.
- **Danger:** scarlet label; scarlet wash and line on hover.
- **States:** pressed scales the content to 0.97 over 120 ms; disabled fades to 42% (primary) or 60%; keyboard focus shows the 2 px petrol ring outside.

### Chips
- **Style:** raised fill, hairline, 32 px (46 px with a note line beneath), Small SemiBold Mist label.
- **State:** selected is petrol wash with a petrol border and Porcelain label; hover lifts to the hover tone. Chips behave as radio options for formats, qualities and filters.

### Segmented control
Inset track with a hairline; a petrol-wash thumb with a petrol-line border slides to the chosen option (200 ms, ease out). Arrow keys move the selection.

### Cards / Containers
- **Panel:** 11 px radius, enamel gradient, hairline, inner top highlight, 20 px padding, Panel shadow when lifted.
- **Station panel:** a stop rendered as a working panel. Ahead: one 58 px row with a hollow dot, Mist title and a Slate hint naming what unlocks it. Current: porcelain-ringed dot, petrol-line border, lifted; content fades in over 340 ms. Passed: filled petrol dot, a summary line. Failed / warn: scarlet or amber dot and border.
- **Job card:** one job in transit on panel, raised with a petrol-line border while running, scarlet wash when failed; a 28 px inset icon tile, title, kind · profile meta, status word in its status colour, its MiniRoute, tabular progress and size · speed · ETA, then compact actions (Open, Show in folder, Retry, log, Cancel). Cancelled and failed jobs stay on the board until cleared.
- **Callout:** inline message tied to its step; wash + line + ink of its tone (amber attention, scarlet failure, petrol confirmation, neutral raised), 20 px icon, SemiBold heading, Small Mist body, actions on the right.
- **Arrival:** the end of the line. A 40 px interchange ring (4 px Porcelain border, or amber/scarlet when stopped or failed), what arrived and where, the file name in mono, then Open, Show in folder and a ghost "New download".

### Inputs / Fields
- **Style:** inset fill, hairline, 7 px radius, 38 px, 12 px side padding (36 px with a leading 16 px Slate icon). Read-only path fields use Overpass Mono at 12 px.
- **Focus:** border becomes 2 px petrol. Hover moves the border to line-strong. Placeholder is Slate.
- **Toggle:** 38 x 22 pill; inset and hairline when off, petrol-deep fill with petrol border when on; the 16 px knob slides over 200 ms. Optional Small Slate note beneath the label.

### Navigation
The rail: 228 px, charcoal gradient, hairline on its right edge. Logo and "Minload / Studio <version>" at the top, five 42 px nav items (18 px icon, Body label, Medium; SemiBold when active). Active is petrol wash with a petrol-line border and a petrol-bright icon; hover is the panel tone. An 8 px amber dot flags Engines when setup is needed. Ctrl+1 to Ctrl+5 switch pages; the tooltip shows the shortcut. The foot carries a service-status card: a headline ("All lines running", amber "Setup needed"), one row per engine with an 8 px status dot (filled petrol when ready, amber ring when missing, Slate ring for optional Deno) and its tabular version.

### Route strip (signature)
The job's route as one disciplined line with five stations, 90 px tall, spanning the content lane. A 6 px track (track) runs between the first and last stop; the lit part is a horizontal petrol-deep to petrol gradient that grows to the furthest reached station over 520 ms. Labels sit 26 px below the track: Caps name plus a 12 px tabular detail line; first label left-aligned, last right-aligned, the rest centred. Every station is clickable.
- **Ahead:** 14 px hollow ring, ground fill, 2 px line-strong border (Slate on hover); Slate label.
- **Current:** 22 px porcelain interchange ring (4 px Porcelain border, ground fill) inside a persistent 34 px petrol halo (#2233b8c9 fill, #6633b8c9 border); Porcelain label.
- **Passed:** 14 px filled petrol dot with a petrol-bright border; Mist label.
- **Working:** the current ring with a 6 px petrol-bright core; the train (18 x 10 Porcelain capsule, petrol-bright border) rides the lit edge toward the next stop as progress climbs, over 520 ms.
- **Failed / Warn:** 20 px ring in scarlet or amber on its wash with an x or minus glyph; only the leg into that station shifts from petrol to scarlet or amber.
- **Arrival pulse:** when a station becomes current, one 2 px petrol ring expands from 1x to 2.3x and fades from 0.7 to 0 over 700 ms. Skipped under reduced motion.

**MiniRoute** is the same line in miniature on each job card: three 10 px stops (queued, working, saved) on a 3 px track, the lit edge following progress over 340 ms, amber or scarlet at the middle stop when stopped or failed.

### Feedback
- **Tag:** 24 px static pill, meta SemiBold tabular text, tone neutral / petrol / amber / scarlet using that tone's wash and line.
- **Bar:** 4 px track in the line ink; indeterminate runs a 28% segment across in 1300 ms, or holds still at 55% opacity under reduced motion.
- **Skeleton:** raised block with a slow 1400 ms sheen; static under reduced motion.
- **Toast:** 46 px, 10 px radius, bottom-centre, rises 12 px and fades in; 4.2 s, errors 9 s with a dismiss button.
- **Sheet:** 480 px modal (820 px for the engine log), 14 px radius, enamel gradient, line-strong border; fades and scales from 0.97. Verb labels: "Clear history", "Keep working", never OK.

### Motion
Tokens: fast 120 ms (state colour and press, always on), base 200 ms (thumbs, knobs, marker size, sheet scale), slow 340 ms (station reveal, MiniRoute, progress, drawer), travel 520 ms (the lit route and the train). Easing is OutCubic. Base, slow and travel become 0 when Windows "Show animations" is off (read via SystemParametersInfo; `MINLOAD_REDUCE_MOTION` overrides). Page switches cross-fade over 160 ms.

## Do's and Don'ts

### Do:
- **Do** reserve petrol for the route, current stop, primary action, focus and progress; one primary button per active panel.
- **Do** pair amber and scarlet with their wash and line tokens, and only when something is degraded, stopped or failed.
- **Do** build raised surfaces from the tier stack: top-lit gradient, 1 px hairline a step lighter, and the Panel shadow only when the surface floats or is the current stop.
- **Do** keep controls at 38 px (30 px compact) with 7 px corners, and containers at 11 px.
- **Do** set every changing number in tabular figures and every path in Overpass Mono, middle-elided.
- **Do** draw new icons on the 24-unit grid as one open stroke with round caps, recoloured from tokens.
- **Do** gate every animation beyond 120 ms state changes on `Theme.reduce`.
- **Do** align the page title to the content lane (900 px, 1040 px on History) so each page has one spine.

### Don't:
- **Don't** put a kicker, eyebrow or caps label above a heading; tracked caps are for station labels and column heads only.
- **Don't** use colour without meaning: no cyan accents, tinted icons or coloured cards for variety.
- **Don't** use filled, duotone or emoji icons, or icon fonts.
- **Don't** add a light theme or theme switch; the world is dark only.
- **Don't** replace the route with a numbered stepper or a centred form column, or lay pages out as a flat card dashboard.
- **Don't** lift passed or ahead stations; only the current stop floats.
