# Design: outcome-herd

Written before any code, chart or page. Everything in the repo follows it.

## Idea

The site is a short technical report, set like a NASA technical note or a
Tufte page. It answers one question: do the wallets that look skilled on
Hyperliquid HIP-4 outcome markets keep beating the market price after you
follow them, blind, with costs? The numbers carry the page. Nothing on it
sells anything.

Left out on purpose: kicker lines, taglines, emoji, card grids, stat tiles,
gradients, glows, shadows, rounded pills, animation, dark-mode neon.

## Colour

One accent. Same burnt orange as the profile banner.

| Token | Hex | Use |
|---|---|---|
| `paper` | `#F7F4EE` | page |
| `ink` | `#1A1712` | text, axes, data marks |
| `muted` | `#5E584D` | secondary text, gridline labels (7.1:1 on paper) |
| `rule` | `#1A1712` at 16% | hairlines, gridlines |
| `accent` | `#C45C26` | one focal mark per chart, links on hover, the single rule under the title |

The accent marks the one thing a chart is about (the copy rule's result, the
diagonal is ink). Gains and losses are not coloured; the sign is written.
Ink on paper is about 15:1. No other colours.

## Type

Two families, no more.

- **Source Serif Pro** (400, 600, italic) for headings and body text. Shipped as local files in `site/fonts/` (SIL OFL), so the page needs no font service.
- **IBM Plex Mono** (400, 500) for numbers in tables, code, wallet ids and chart labels.

Numbers use tabular figures. Scale in px: `13 / 15 / 18 / 24 / 40`.
40 is used once, for the project name.

## Layout

- One column, 680 px measure for prose; tables and charts may run to 960 px.
- Spacing scale in px: `4 / 8 / 16 / 24 / 32 / 64`.
- Side notes go in the right margin on wide screens and inline below 900 px.
- Mobile: single column, tables scroll sideways inside their own box, charts scale with `viewBox`.

## Hero

The project name, `outcome-herd`, in Source Serif Pro 600 at 40 px, a 64 x 4 px
accent rule under it, and nothing else. No subtitle, no kicker. The first
paragraph below it states the finding in plain words.

## Charts

Hand-written SVG, drawn from the result JSON at build time.

- Hairline axes, no chart border, no background fill, no gridlines beyond 3 to 5 light ones.
- Direct labels on the data instead of legends.
- Every chart has a one-line caption saying what it shows and the sample size.
- The 45-degree "price equals frequency" line on calibration charts is a thin ink dash.
- Error bars or bands are 95% intervals and say so.

## Diagrams

One pipeline diagram, following the diagram-design rules: editorial SVG,
at most 9 nodes, right-angle connectors only, labels on masks, accent on one
node (the preregistration lock), no shadows, radius 6 or less.

## README

1. One banner (the name in Source Serif outlines, light and dark).
2. Four badges: paper / untested, read-only, Python, licence.
3. Two plain paragraphs: what it is and what it found.
4. How to run it, the files, the limits.

## Voice

Plain, short, honest. Null results are written as null results. Every result
page says "paper / untested, not financial advice". No "intelligent", no
"AI-powered", no em dashes, no hype words. Wallets are shown as `0x1234…abcd`.
