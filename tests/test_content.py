#!/usr/bin/env python3
"""python3 tests/test_content.py"""
import contextlib
import importlib.util
import io
import json
import os
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
spec = importlib.util.spec_from_file_location("content_scan", os.path.join(ROOT, "content", "scan.py"))
scan = importlib.util.module_from_spec(spec)
spec.loader.exec_module(scan)

RULES = scan.load_rules(scan.RULES_FILE)
LANGS = {f[:-5]: scan.load_lang_rules(os.path.join(scan.LANG_DIR, f)) for f in sorted(os.listdir(scan.LANG_DIR))}
CLEAN = ("The desk is 120 cm wide and holds two monitors. Its frame is steel, and the top is laminated board. "
         "Assembly took 40 minutes with the included hex tool. The keyboard tray slides out 30 cm. "
         "Pick it if you need a wide top for under 300 dollars; skip it if you want a standing desk.")
DE_CLEAN = ("Der Schreibtisch ist 120 cm breit und trägt zwei Monitore. Der Rahmen ist aus Stahl, die Platte aus "
            "beschichteter Spanplatte. Die Montage dauert laut Hersteller 40 Minuten. Die Tastaturablage fährt 30 cm aus.")


def one(text, lang=None):
    return scan.scan_body({"blocks": [text]}, RULES, lang_rules=LANGS[lang] if lang else None)


def hard_classes(kind, text):
    return [c for c, _, _ in scan.hard_hits(kind, text)]


def a_terms(text):
    return [t for t, _, _, _ in scan.word_hits(text, RULES.a)]


def b_terms(text):
    return [t for t, _, _, _ in scan.word_hits(text, RULES.b)]


def patterns(text):
    return [n for n, _, _, _ in scan.pattern_hits(text)]


def run(*argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            code = scan.main(list(argv))
        except SystemExit as e:
            code = e.code
    return code, out.getvalue(), err.getvalue()


class RulesFileTest(unittest.TestCase):
    def test_every_pattern_is_in_the_list_and_measured(self):
        self.assertEqual({scan.norm_name(n) for n in RULES.file_patterns}, {scan.norm_name(n) for n in scan.PATTERNS})
        self.assertGreaterEqual(len(RULES.a), 30)

    def test_changed_headings_fail_loudly(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "signs.md")
            with open(p, "w", encoding="utf-8") as fh:
                fh.write("# nothing here\n")
            with self.assertRaises(scan.RulesError):
                scan.load_rules(p)


class HardTest(unittest.TestCase):
    def test_placeholder_date(self):
        self.assertIn("placeholder", hard_classes("text", "Updated on 2025-XX-XX by the team."))
        self.assertIn("placeholder", hard_classes("text", "Released in 20XX."))

    def test_placeholder_insert_token_and_example(self):
        self.assertIn("placeholder", hard_classes("text", "INSERT_SOURCE_URL"))
        self.assertIn("placeholder", hard_classes("text", "See https://example.com/page for details."))
        self.assertEqual(hard_classes("text", "A store at example.com, for instance, has a page."), [])

    def test_placeholder_brackets(self):
        self.assertIn("placeholder", hard_classes("text", "Written by [Your Name] for [Brand]."))
        self.assertEqual(hard_classes("text", "Read the [IRS guide](https://www.irs.gov/x) first."), [])
        self.assertEqual(hard_classes("text", "See note [1] and the [[Kohl's|https://kohls.com]] page."), [])

    def test_chatbot(self):
        for t in ("I hope this helps!", "Certainly! Here is the list.", "As an AI language model, I cannot.",
                  "As of my last knowledge update, the price was 20 dollars.", "Let me know if you need more."):
            self.assertIn("chatbot", hard_classes("text", t), t)
        self.assertEqual(hard_classes("text", "It is marketed as an AI PC with 32GB RAM."), [])

    def test_tool_token(self):
        self.assertIn("tool token", hard_classes("text", "It weighs 2 kg.:contentReference[oaicite:1]{index=1}"))

    def test_markdown_leaks(self):
        self.assertIn("markdown", hard_classes("title", "The **best** chair"))
        self.assertEqual(hard_classes("text", "This is **bold** text."), [])
        self.assertIn("markdown", hard_classes("text", "Odd ** left here."))
        self.assertIn("markdown", hard_classes("text", "```json\n{}\n```"))


class AgentNarrationTest(unittest.TestCase):
    def test_narration_is_chatbot(self):
        for t in ("Everything works. Let me compile the final report.", "Good. Now let me produce the final answer.",
                  "Let me check the logs.", "let me verify the build", "I'll now run the tests.",
                  "I have full verification. Let me compile the results.", "I’ll now write it."):
            self.assertIn("chatbot", hard_classes("text", t), t)

    def test_reader_copy_not_narration(self):
        for t in ("The checklist lets me check off each step.", "Let me checkout the branch is not a phrase we use.",
                  "Ask the store to let them verify the serial number.", "A check: verify the warranty before you buy.",
                  "Compile times drop by 30 percent.", "The tool will now compile on ARM.", "Now, let it cool for 10 minutes.",
                  "He was ill now and then."):
            self.assertNotIn("chatbot", hard_classes("text", t), t)


class CutoffTest(unittest.TestCase):
    def test_cutoffs(self):
        for t in ("Why: Meets our Programming rule for $229.99, and", "It ships with a cable, or",
                  "Pick it for travel and", "The desk comes in black, white,",
                  "It fits ~3x more turns in long sessions, and fits more turns in...",
                  "Desks, chairs, lamps, shelves, cable trays and…", "First line is fine.\nThe second paragraph stops on a joiner, and"):
            self.assertIn("cutoff", hard_classes("text", t), t)

    def test_not_cutoffs(self):
        for t in (CLEAN, "Loading...", "Show more…", "Black and", "Wait for it... then press start. It works.",
                  "The run printed 'put: foo => bar' and 'get: foo => bar'",
                  "The hash was a502dd... in the lock file, and the build used cryptography.hazmat...",
                  "It printed 'gentle-shell 3.7.0, pi 0.87.1, home isolated...'",
                  "The log says `Started Pinot, and`", "Sizes: S, M, L and XL."):
            self.assertNotIn("cutoff", hard_classes("text", t), t)


class CodeShapeTest(unittest.TestCase):
    """Commands and file globs are not placeholders or Markdown."""

    def test_example_com_in_commands_and_tests(self):
        for t in ("curl -x http://127.0.0.1:8082 http://example.com returned 200",
                  "moli fetch --dump markdown https://example.com exited 0 and returned Markdown",
                  "`hti --url https://example.org -S verify.png -q` produced a PNG",
                  "AsyncWebCrawler.arun('https://example.com') returned success=True",
                  "all 18 unit tests pass, and it clones real websites (verified with https://example.com).",
                  "end to end scrape of https://example.com via HTTP returns clean HTML",
                  "browser.create_session with start_url=https://example.com returned status=active"):
            self.assertNotIn("placeholder", hard_classes("text", t), t)

    def test_example_com_placeholder_still_found(self):
        self.assertIn("placeholder", hard_classes("text", "Read our full guide at https://example.com/guide for details."))
        self.assertIn("placeholder", hard_classes("text", "https://example.com/test"))

    def test_stars_in_code_shapes(self):
        for t in ("npm test script used test/**/*.test.mjs glob which Node 18 could not resolve",
                  "Dashboard test glob lib/**/*.test.mjs not expanded by sh",
                  "mvn test -Dtest='!**/*Tests.java' exited 0", "tsuml2 --glob ./src/demo/**/*.ts produced SVG",
                  "Node 18 --test does not expand ** glob patterns", "mock get() functions lacked **kwargs so they failed",
                  "POST /api/settings masked api_key as ********", "logged '***** Quick start setup complete *****'",
                  "Run `ls src/**` first.", 'The pattern "src/**/*.ts" matches every file.'):
            self.assertNotIn("markdown", hard_classes("text", t), t)

    def test_stars_leak_still_found(self):
        self.assertIn("markdown", hard_classes("text", "Full pytest: **8396 passed, 1 failed"))
        self.assertIn("markdown", hard_classes("title", "The **best** chair"))
        self.assertIn("markdown", hard_classes("text", "Odd ** left here."))

    def test_apostrophes_do_not_hide_prose(self):
        self.assertIn("markdown", hard_classes("text", "It's a chair with ** left over, and it doesn't fold."))


class WordTest(unittest.TestCase):
    def test_word_boundaries(self):
        self.assertEqual(b_terms("The keyboard has a numpad and a keychain loop."), [])
        self.assertEqual(b_terms("Key travel is 1.5 mm and key caps are PBT. A backup key opens it."), [])
        self.assertEqual(a_terms("The books were shelved; Delft blue tiles; a robustness score."), [])
        self.assertEqual(a_terms("Turn it to landscape mode."), [])
        self.assertEqual(a_terms("We delved into it and it boasted a big screen."), ["delve", "boasts"])
        self.assertEqual(b_terms("The key factor is weight."), ["key"])

    def test_list_b_not_in_list_a(self):
        self.assertEqual(a_terms("What matters is a practical, steady, dependable chair; prioritize comfort."), [])
        self.assertEqual(sorted(b_terms("What matters is a practical, steady, dependable chair; prioritize comfort.")),
                         ["dependable", "matters", "practical", "prioritize", "steady"])

    def test_notes(self):
        self.assertEqual(a_terms("It is light. Additionally it folds."), ["additionally"])
        self.assertEqual(a_terms("It is light and folds additionally."), [])
        self.assertEqual(a_terms("Read the highlights of the year."), [])           # "(verb)": a noun after "the"
        self.assertEqual(a_terms("Reviews highlight the hinge."), ["highlight"])
        self.assertEqual(a_terms("The desk is a testament to craft."), ["is a testament to"])   # overlap counts once

    def test_capitalized_name_inside_sentence_not_counted(self):
        self.assertEqual(a_terms("The rule is confirmed per CNN Underscored and the Robust Pro."), [])
        self.assertEqual(a_terms("Robust frames last. Crucial: check the warranty."), ["robust", "crucial"])


class PatternTest(unittest.TestCase):
    def test_patterns(self):
        cases = {
            "The chair serves as a reading seat.": "Avoiding is and has",
            "It ships in a box, highlighting its value.": "Trailing -ing analysis clause",
            "It is not just a chair, but a statement.": "Contrast formula",
            "It's important to note that it squeaks.": "Hedging about information",
            "It is cheap. Overall, a good buy.": "Summary ending",
            "Despite its many challenges, it sells.": '"Despite challenges" ending',
            "Costs associated with shipping are extra.": "Vague connection",
            "Experts say it lasts.": "Weasel attribution",
            "The desk plays a pivotal role in the room.": "Puffery about significance",
        }
        for text, name in cases.items():
            self.assertIn(name, patterns(text), text)

    def test_pattern_verdict(self):
        self.assertFalse(scan.pattern_verdict({}))
        self.assertFalse(scan.pattern_verdict({"Contrast formula": 2, "Vague connection": 1}))
        self.assertTrue(scan.pattern_verdict({"Contrast formula": 3}))
        self.assertTrue(scan.pattern_verdict({"a": 1, "b": 1, "c": 1}))

    def test_pattern_fail_apart_from_density(self):
        r = one(CLEAN + " It is not just A, but B. It is not just C, but D. It is not just E, but F.")
        self.assertEqual((r["watched_hits"], r["fail_density"], r["fail_patterns"], r["fail"]), (0, False, True, True))


class DensityTest(unittest.TestCase):
    def test_density_math(self):
        self.assertEqual(scan.density(3, 1000), 3.0)
        self.assertEqual(scan.density(3, 2000), 1.5)
        self.assertEqual(scan.density(3, 120), 3.0)      # a short text counts as 1,000 words
        self.assertEqual(scan.density(0, 0), 0.0)

    def test_body_results(self):
        r = one(" ".join(["word"] * 1500) + " crucial robust pivotal. It matters. It matters. It matters.")
        self.assertEqual((r["watched_hits"], r["density"], r["fail_density"]), (3, 1.99, False))
        self.assertEqual(r["weak_repeats"], {"matters": 3})
        r = one("A crucial, robust and pivotal pick.")
        self.assertEqual((r["density"], r["fail_density"]), (3.0, True))
        r = one(CLEAN)
        self.assertEqual((r["watched_hits"], r["patterns"], r["hard"], r["fail"]), (0, {}, [], False))

    def test_tracking_parameters(self):
        for u in ("https://a.org/x?utm_source=chatgpt.com", "https://a.org/?referrer=grok.com"):
            self.assertIn("tracking", hard_classes("text", u))
        self.assertEqual(hard_classes("text", "https://b.org/?utm_source=newsletter"), [])

    def test_unsupported_language_is_not_scored(self):
        r = one("Các loại máy nén khí như Hitachi, Kobelco, Airman, Mitsui Seiki và nhiều hãng khác…")
        self.assertEqual((r["scored"], r["density"], r["hard"], r["fail"]), (False, None, [], False))


PAGE = """<!doctype html><html><head><title>Wide desk</title><meta name="description" content="A wide desk.">
<style>.x{color:red}</style><script>var s = "I hope this helps";</script></head><body>
<nav><a href="/">Home</a><p>Menu text, and</p></nav>
<main><h1>Wide desk</h1><p>The desk is 120 cm wide. Run <code>curl https://example.com/api</code> to test it.</p>
<p hidden>Hidden text, and</p><div aria-hidden="true">I hope this helps</div>
<pre>$ npm test -- src/**/*.ts
Everything works. Let me compile the final report.
Loaded 3 files...</pre>
<ul><li>Steel frame</li><li>Two monitors fit</li></ul></main>
<footer><p>Footer outside main, and</p></footer></body></html>"""


class SourceTest(unittest.TestCase):
    def test_html_keeps_visible_main_text(self):
        b = scan.html_body(PAGE)
        self.assertEqual((b["title"], b["headings"]), ("Wide desk", ["Wide desk"]))
        text = " ".join(b["blocks"])
        self.assertIn("Run [code] to test it.", text)
        for gone in ("Menu text", "Hidden text", "I hope this helps", "Footer outside", "color:red"):
            self.assertNotIn(gone, text)
        r = scan.scan_body(b, RULES)
        self.assertEqual({(h["class"], h["field"][:4]) for h in r["hard"]}, {("chatbot", "code")})

    def test_markdown(self):
        md = ("---\ntitle: x, and\n---\n# Wide **desk**\n\nA wrapped line, \nthen its end.\n\n- one item\n- two items\n\n"
              "| Size, | Price |\n|---|:--:|\n| 120 cm | 300 |\n\n```sh\nls **\n```\n\nUse `a, and`\n> quoted text\n")
        b = scan.markdown_body(md)
        self.assertEqual(b["headings"], ["Wide **desk**"])
        self.assertIn("A wrapped line, then its end.", b["blocks"])
        for block in ("one item", "two items", "120 cm", "300"):
            self.assertIn(block, b["blocks"])
        self.assertEqual(b["pre_code"], ["ls **", "a, and"])

    def test_clean_markdown_has_no_hard_sign(self):
        r = scan.scan_body(scan.markdown_body("# Desk\n\n**Wide** and steel.\n\n```\nls\n```\n"), RULES)
        self.assertEqual(r["hard"], [])

    def test_unclosed_fence_keeps_its_text_as_code(self):
        self.assertEqual(scan.markdown_body("text\n```\ncode line\n")["pre_code"], ["code line"])

    def test_plain_text_shows_markdown_marks(self):
        r = scan.scan_body(scan.text_body("Odd ** left here."), RULES)
        self.assertEqual([h["class"] for h in r["hard"]], ["markdown"])


class CliTest(unittest.TestCase):
    def test_exit_codes_and_json(self):
        with tempfile.TemporaryDirectory() as d:
            for name, text in (("ok.md", CLEAN), ("bad.md", "Certainly! Here it is."), ("dense.md", "A crucial, robust, pivotal pick.")):
                with open(os.path.join(d, name), "w", encoding="utf-8") as fh:
                    fh.write(text)
            at = lambda n: os.path.join(d, n)
            self.assertEqual(run(at("ok.md"))[0], 0)
            self.assertEqual(run(at("bad.md"))[0], 3)
            self.assertEqual(run(at("dense.md"))[0], 0)
            self.assertEqual(run("--strict", at("dense.md"))[0], 3)
            code, out, _ = run("--json", d)
            self.assertEqual((code, len(json.loads(out))), (3, 3))
            self.assertEqual(run(at("missing.md"))[0], 1)
            self.assertEqual(run("--threshold", "0", at("ok.md"))[0], 2)

    def test_empty_folder_is_an_error(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(run(d)[0], 1)


class LangTest(unittest.TestCase):
    def test_every_language_names_every_pattern(self):
        self.assertEqual(sorted(LANGS), ["de", "es", "fr", "it", "nl", "pl", "sv"])
        for lang, r in LANGS.items():
            self.assertEqual({n for n, _ in r.patterns}, set(scan.PATTERNS), lang)
            self.assertGreaterEqual(len(r.a), 20, lang)

    def test_german(self):
        r = one(DE_CLEAN, "de")
        self.assertEqual((r["hard"], r["watched_hits"], r["fail"]), ([], 0, False))
        r = one(DE_CLEAN + " Ein nahtloses, entscheidendes und robustes Gerät mit wertvollem Zusammenspiel.", "de")
        self.assertTrue(r["fail_density"])
        r = one("Der Laptop hat 32GB RAM und", "de")
        self.assertEqual([h["match"] for h in r["hard"]], ["und"])

    def test_other_languages(self):
        samples = {"fr": ("J'espère que cela vous aide.", "Un écran robuste et une autonomie cruciale."),
                   "it": ("Spero che questo ti aiuti.", "Un telaio robusto e una scelta fondamentale."),
                   "es": ("¡Por supuesto! Aquí está.", "Un chasis robusto y una opción crucial."),
                   "nl": ("Ik hoop dat dit helpt.", "Een robuust chassis en een cruciale keuze."),
                   "pl": ("Mam nadzieję, że to pomoże.", "Solidna obudowa i kluczowy wybór."),
                   "sv": ("Jag hoppas att detta hjälper.", "Ett robust chassi och ett avgörande val.")}
        for lang, (chat, words) in samples.items():
            self.assertIn("chatbot", [h["class"] for h in one(chat, lang)["hard"]], lang)
            self.assertEqual(one(words, lang)["watched_hits"], 2, lang)


if __name__ == "__main__":
    unittest.main()
