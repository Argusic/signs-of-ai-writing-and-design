# Signs of machine-made design

The list behind `design/scan.py` and `design/probe.js`. D numbers match the scanner's output.

## How to judge
- One sign is a choice. A page that collects six or seven is the page a generator gives everyone.
- Every sign is fine when the subject asks for it. A code editor may use a monospace face; a newspaper may use hairlines. Ask: would this page look different if the business were different?
- Conventional navigation is not a sign. People expect the logo, menu and search where they usually are.
- "Seen" in the scanner's output means "look here", not "wrong". D24 is the exception: text people cannot read is a defect whoever made it.

## Measured by the scanner
| ID | Sign | What the scanner looks for |
|---|---|---|
| D1 | The cream, serif and terracotta look | Pale warm page color, a serif H1 and an orange-brown accent, all three |
| D2 | The black page with one loud accent | Near-black page color and a single saturated link or button hue |
| D3 | Newspaper lines with square corners everywhere | 4 or more full-width 1px rules and no rounded corner on any card, button or field |
| D4 | One card recipe for everything | The same corner radius on all of 3 or more kinds of element, plus one shadow repeated on 4 or more boxes |
| D5 | Gradient washes | A gradient behind any block at least 200 px wide and 80 px high |
| D6 | A small spaced capital label above the headings | An uppercase, letter-spaced line directly before 2 or more headings |
| D7 | Details joined with middle dots | 3 or more lines using " · " |
| D8 | Tinted near-black instead of black | Body text that is almost black with a visible color cast |
| D9 | Monospace labels on a page that is not about code | Monospace text outside code blocks, 3 or more places |
| D10 | An arrow after every link | An arrow ends 3 or more links, and at least a third of them |
| D11 | One colored word in the headline | A part of an H1 or H2 in a different color or style |
| D12 | 01, 02, 03 on things that have no order | 3 or more two-digit markers standing alone |
| D13 | The default typeface | Inter, Roboto, Open Sans or Lato on the body or H1 |
| D14 | Purple gradient | Any large gradient with a purple stop |
| D15 | Everything centered | More than half of the headings and paragraphs centered |
| D16 | Icons in pale circles | 3 or more small round tinted boxes holding an icon |
| D17 | A row of stars | Star characters: check that a real, sourced rating stands behind them |
| D18 | Boxes inside boxes | 3 or more fully bordered boxes inside another bordered box |
| D19 | A thick colored edge on cards | A colored left or top border of 3 px or more on 2 or more boxes that differs from the other sides |
| D20 | Frosted glass | Background blur on 1 or more boxes that do not float over content |
| D21 | Pills everywhere | 6 or more small rounded tags: does each tell the reader something? |
| D22 | Glow | A colored, spread-out shadow with no offset, on boxes or text |
| D23 | Numbers as words in headings and buttons | "three", "five" and so on where a digit fits |
| D24 | Text too faint to read | Contrast under 4.5 to 1, or under 3 to 1 for large text |
| D25 | Emoji as icons | Emoji in headings, buttons or list items |
| D26 | Motion that means nothing | An endless animation, or animation with no reduced-motion rule in readable stylesheets |

The counts are working limits we chose so that a single use stays quiet. They are not measured rates.

## For the reader's eye
No script can settle these. Look at the full page at phone and desktop width.

| ID | Sign | Ask |
|---|---|---|
| D27 | The standard running order: hero, logos, features, quotes, prices, questions, final button | Could a competitor swap in its name and publish the page unchanged? |
| D28 | A strip of huge numbers with tiny captions | Where does each number come from, and does the reader need it? |
| D29 | Proof nobody can check: round totals, gray generic logos, praise from "Sarah K." | Is there a source to open? |
| D30 | Stand-ins for pictures: initials in a circle, gray frames, empty boxes | Where is the real photo or screenshot? |
| D31 | Drawings made of labeled boxes | Would a screenshot of the real thing explain it better? |
| D32 | Blocks with no job | What does the reader do with this block? No answer means delete it |

## What we check beyond the look
- **Phone first.** At 390 px nothing scrolls sideways and the menu opens. The scanner reports sideways scroll.
- **Every state.** Contrast holds in the open menu, on hover and on keyboard focus, not only in the resting page. Check these by hand.
- **One thing to remember.** Name the one element of this page that a visitor could describe tomorrow. If you cannot, the page has no design yet.
- **Next to its siblings.** Put your last two pages beside this one. The same page in another color is the same page.
- **The mark fits the trade.** A generic spark, orbit or hexagon says nothing about what you do.
- **Clean pictures.** No site name or slogan baked into photos and share images.

## Check where a picture came from
Some AI tools put an invisible watermark in the pictures, video and audio they make. [SynthID Detector](https://synthid.com/) looks for the SynthID watermark, used by Google and several partners ([how it works](https://deepmind.google/models/synthid/)). This is a check by hand: the scanner does not call it.

1. Upload the original file, not a screenshot of the page.
2. Upload only files you may share: they go to an outside service.
3. Write down the result next to the picture.

| Result | What it means |
|---|---|
| Watermark found | The file was made or edited with a tool that uses SynthID. That is a fact about its origin, not a fault: label it if your rules ask for that |
| Nothing found | Unknown. The tool may not use SynthID, or the mark may be lost. It does not show that a person made the picture |
