---
name: signs-of-ai-writing-and-design
description: Check a draft, a page or a site design for the signs that make it look machine-made, then repair them. Use before publishing copy or a new page, or when someone says a text or a layout looks generated.
---
# Signs of AI (Writing & Design)

## Content
1. Run `python3 content/scan.py <file, folder or URL>` (`--lang` for de, es, fr, it, nl, pl, sv).
2. Hard signs: repair every one. A placeholder gets its real value or the sentence goes; never invent the value.
3. Density and patterns: read content/signs.md and rewrite the sentence, not the word. If a claim has no fact behind it, delete it.
4. Read the text once yourself for the "fix on sight" table and the four patterns the scanner cannot judge.
5. Run the scanner again. Do not change facts, quotes, names or numbers to make it pass.

## Design
1. Run `python3 design/scan.py --shots <folder> <URL>` and open the pictures of both widths.
2. For each sign seen, decide: does the subject ask for it? Keep it and say why, or replace it with something this page's subject does ask for.
3. Always repair D24 (faint text) and sideways scroll.
4. Judge D27 to D32 and "What we check beyond the look" in design/signs.md by eye.
5. Check contrast in the open menu, on hover and on keyboard focus by hand.
6. If the origin of a picture matters, ask the user to check it with SynthID Detector (design/signs.md, last section). Do not upload their files yourself. "Nothing found" is reported as unknown.

## Report
List what was found, what was repaired, what was kept and why, and what was not measured. Never claim a text or design was made by a person or a machine: these signs cannot show that.
