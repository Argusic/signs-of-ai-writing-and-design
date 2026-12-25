# Signs of AI (Writing & Design)

Find the signs that make a page read, or look, as if a machine made it. Two scanners and the two lists behind them:

- **Content**: leftovers from a chatbot, watched words and worn sentence patterns, in English and 7 other languages.
- **Design**: 26 signs measured in a real browser, and 6 more for a person to judge.

We built it to check the pages we publish at [Argusic](https://argusic.com). It is an editing tool. It does not detect who wrote a text, and it should never be used to accuse a writer.

## Content

Python 3.9 or newer, nothing to install.

```sh
python3 content/scan.py article.md
python3 content/scan.py posts/ https://your-site.test/article
python3 content/scan.py --lang de artikel.md
cat draft.md | python3 content/scan.py -
```

```
FAIL  draft.md  (15 words)
      hard      cutoff: It costs 300 dollars and  [block 2]
      density   3.0 per 1,000 words, limit 3: robust x1, crucial x1, vibrant x1
      pattern   Avoiding is and has x1: ...ust, crucial and vibrant desk serves as a hub.
```

| Result | Meaning | Exit code |
|---|---|---|
| hard | Something that never belongs in published copy: chatbot talk, a placeholder, a tool token, a stray `**`, a sentence that stops half way | 3 |
| density | 3 or more watched words per 1,000 words | 0, or 3 with `--strict` |
| pattern | One pattern 3 times, or 3 different patterns | 0, or 3 with `--strict` |

Languages: `de es fr it nl pl sv`. Read the full list and the repairs in [content/signs.md](content/signs.md). To change the English words, edit the tables there: the scanner reads them.

## Design

```sh
pip install playwright && playwright install chromium
python3 design/scan.py https://your-site.test/
python3 design/scan.py --shots shots/ --max 5 page.html
```

Each page is opened at 390 and 1366 px. The scanner reads computed styles, so it sees what the browser draws, whatever framework wrote the CSS. It reports gradients, one card style on everything, pale icon circles, pills, glow, default typefaces, faint text and more, each with the element or text it saw.

No Python? Paste [design/probe.js](design/probe.js) into the browser console and run `aiSignsProbe()`.

Read all 32 signs in [design/signs.md](design/signs.md). A sign means "look here", not "wrong".

To check the origin of a picture, see [the SynthID step](design/signs.md#check-where-a-picture-came-from). It is done by hand on an outside site; the scanner does not upload anything.

## Use it with a coding agent

[SKILL.md](SKILL.md) is a ready skill: copy this folder into your agent's skills folder and ask it to check a draft or a page.

## Use it in a chat assistant

Works with any assistant that can open a link or read an attached file, such as ChatGPT, Claude, Gemini or Grok. Paste one of these prompts. If your assistant cannot open links, download [content/signs.md](content/signs.md), attach it, and replace the link with "the attached file".

**Write something new**

```text
Read these rules first:
https://raw.githubusercontent.com/Argusic/signs-of-ai-writing-and-design/main/content/signs.md
If you cannot open the link, say so and stop. Do not guess the rules.

Write [type of content] about [topic] for [audience], in [language], about [length].
Use only these facts: [paste your facts and sources]

- Follow the rules in the file. Never invent a number, quote or source.
- If a fact is missing, ask me or leave it out.
- After writing, check the draft against the hard signs, List A and the patterns, and fix what you find.
- Return the final text, then a short list of what you fixed.
```

**Repair a text you already have**

```text
Read these rules first:
https://raw.githubusercontent.com/Argusic/signs-of-ai-writing-and-design/main/content/signs.md
If you cannot open the link, say so and stop. Do not guess the rules.

Edit the text below with those rules.

- Quote each sign you find and name the rule it matches.
- Rewrite the sentence, not only the word. If a sentence has no fact behind it, delete it and tell me.
- Keep every fact, number, name, quote and link as it is. Add nothing new.
- Leave plain sentences alone. One watched word is not a problem.
- Return the edited text, then the list of changes.

Text: [paste your text]
```

An assistant judges by reading, so it can miss signs. For a repeatable check, run `content/scan.py` on the result. The word list in that file is English; for the 7 other languages, attach the matching file from [content/lang](content/lang) too.

## Limits

- The limits (3 words per 1,000, 4 cards with one shadow, and so on) are working limits we chose. They are not measured error rates.
- Good human writing can trip the density check, and careful machine writing can pass it.
- The design scanner reads the page at rest. Check menus, hover and keyboard focus yourself.
- Text on a picture or a gradient is counted as not measured, never guessed.

## Tests

```sh
python3 tests/test_content.py
python3 tests/test_design.py
```

## License

Copyright 2026 Argusic. Two licenses, by kind of file:

| Files | License | What it asks |
|---|---|---|
| Code: every `.py` and `.js` file, and `tests/` | [MIT](LICENSE) | Keep the copyright and license notice in copies |
| Lists and text: every `.md` file, and `content/lang/` | [CC BY 4.0](LICENSE-docs) | Credit Argusic, link to the license and say what you changed |

Credit line you can copy: "Signs of AI (Writing & Design) by [Argusic](https://argusic.com), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)".
