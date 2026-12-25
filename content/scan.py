#!/usr/bin/env python3
"""Scan text for the signs that make it read as machine-written.

  python3 content/scan.py article.md page.html notes.txt     files, or folders of them
  python3 content/scan.py https://your-site.test/article     live pages
  python3 content/scan.py --lang de artikel.md               de es fr it nl pl sv
  cat draft.md | python3 content/scan.py -                   standard input, read as Markdown

Three results per text, always reported apart:
  hard      leftovers that never belong in published copy: chatbot talk, placeholders, tool tokens, chat-tool
            tracking parameters, leaked Markdown, a sentence that stops half way. One is enough to fail.
  density   watched words per 1,000 words (a shorter text counts as 1,000). Fails at --threshold, default 3.
  patterns  sentence patterns. Fails when one is used 3 times or 3 different ones appear.

The English words and pattern names are read from content/signs.md, the other languages from content/lang/.
Exit 0 no hard sign, 3 a hard sign (with --strict: any failure), 2 bad argument, 1 a source or rule file cannot be read.
Python 3.9 or newer, standard library only. Read only; the network is used only for the URLs you pass.
"""
import argparse
import collections
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from html.parser import HTMLParser

HERE = os.path.dirname(os.path.abspath(__file__))
RULES_FILE = os.path.join(HERE, "signs.md")
LANG_DIR = os.path.join(HERE, "lang")

I = re.I

HARD_ANY = [  # looked for everywhere, code included
    ("tracking", re.compile(r"\b(?:utm_source=(?:chatgpt\.com|openai|copilot\.com)|referrer=grok\.com)", I)),
    ("tool token", re.compile(r"oaicite|contentReference|\bturn\d+(?:search|news|view|file)\d+\b|cite", I)),
    ("placeholder", re.compile(r"\bINSERT_[A-Z0-9_]*\b")),
]

EXAMPLE_RE = re.compile(r"(?:https?://|\bwww\.)example\.(?:com|org|net)\b[^\s)\]\"'>]*|\bexample\.(?:com|org|net)/[^\s)\]\"'>]*")

# example.com named as the target of a test run ("curl http://example.com returned 200", "crawled https://example.com
# end to end") is the real test domain, not a placeholder: a test word within CONTEXT_PAD characters of it.
TEST_CONTEXT_RE = re.compile(
    r"\b(?:return(?:s|ed)?|exit(?:s|ed)?|status|HTTP|curl|wget|fetch\w*|crawl\w*|scrap\w*|navigat\w*|load\w*|open\w*"
    r"|connect\w*|request\w*|GET|POST|HEAD|verif\w*|against|tests?|tested|ping\w*|prox(?:y|ied)|browser|screenshot"
    r"|e2e|end[ -]to[ -]end|CLI|reach(?:ed|es)?|Example Domain|egress|resolv\w*|visit(?:s|ed)?|clon\w*|render\w*"
    r"|download\w*|start_url|url=)\b", I)

CONTEXT_PAD = 80

HARD_TEXT = [  # prose and titles only
    ("placeholder", re.compile(
        r"\b(?:19|20)[0-9X]{2}-XX-XX\b|\b(?:19|20)XX\b|\bYYYY-MM-DD\b|\bXX/XX/(?:19|20)\d\d\b"
        r"|(?<!\[)\[(?:your|insert|add|enter|brand|company|product|author|name|date|link|url|source|citation needed"
        r"|placeholder|tbd|todo|xx+|city|state|price|model|number|title)\b[^\[\]]{0,40}\](?![(\]])", I)),
    ("chatbot", re.compile(
        r"\bI hope this helps\b|\bCertainly!|\bOf course!|\bAs an AI(?: language model| model| assistant|,)|\bas of my last (?:knowledge )?(?:update|training)"
        r"|\blet me know\b|\bYou'?re absolutely right\b|\bWould you like me to\b|\bI'?m sorry, but\b"
        r"|\bmore detailed breakdown\b|\bas a large language model\b"
        # agent narration: a coding agent's working talk left in the copy
        r"|\blet me (?:compile|check|verify)\b|\bnow let me\b|\bI['’]ll now\b|\bI have full verification\b", I)),
]

CHATBOT_RX = HARD_TEXT[1][1]

FENCE_RE = re.compile(r"```")

BOLD_PAIR_RE = re.compile(r"\*\*[^*\n]+?\*\*")

STARS_RE = re.compile(r"\*\*")

# Code shapes inside prose, blanked before the example.com and ** checks (quoted commands are not prose):
CODE_SPAN_RES = [
    re.compile(r"```.*?```", re.S),                                  # fenced block (the fence itself is still a HARD hit)
    re.compile(r"`[^`\n]{1,400}`"),                                   # `code span`
    re.compile(r"(?<![\w'])'[^'\n]{1,400}?(?<=\S)'(?![\w'])"),         # 'quoted command' (not it's, don't)
    re.compile(r"(?<![\w\"])\"[^\"\n]{1,400}?(?<=\S)\"(?![\w\"])"),   # "quoted command"
    re.compile(r"[^\s'\"`]*(?:\*\*/|/\*\*)[^\s'\"`]*"),               # file glob: src/**/*.ts, !**/*Tests.java, tests/**
    re.compile(r"\*{3,}"),                                            # masked secret or log banner: ********, *****
    re.compile(r"\*\*(?=\s+glob)", I),                                # "does not expand ** glob patterns"
    re.compile(r"(?<![\w*])\*\*(?=[a-z_]\w*\b)(?![^*\n]{0,80}\*\*)"),  # Python **kwargs (no closing pair)
]

# Abrupt cutoff: a text field or paragraph that stops on a joiner or trails off mid-sentence.
CUTOFF_RE = re.compile(r"(?:,\s*(?:and|or)|\sand|,)\s*$", I)

ELLIPSIS_END_RE = re.compile(r"[\w,;]\s?(?:\.{3}|…)[\"'”’)\]]*\s*$")

TRUNCATED_ID_RE = re.compile(r"(?:^|\s|\()[^\s(]*(?:\d|[._/:+=])[^\s]*?(?:\.{3}|…)[\"'”’)\]]*\s*$")

CUTOFF_MIN_WORDS, ELLIPSIS_MIN_WORDS = 3, 6  # short UI strings ("Loading...", "Show more…") are not paragraphs


def mask_code(text, fill=" "):
    """text with code spans, quoted commands, file globs and star runs replaced by `fill` (same length, offsets kept)."""
    for rx in CODE_SPAN_RES:
        text = rx.sub(lambda m: fill * len(m.group(0)), text)
    return text


def example_hits(text):
    """example.com links in prose: not inside code or quotes, and not the named target of a test run."""
    out = []
    masked = mask_code(text)
    for m in EXAMPLE_RE.finditer(masked):
        around = text[max(0, m.start() - CONTEXT_PAD):m.start()] + " " + text[m.end():m.end() + CONTEXT_PAD]
        if TEST_CONTEXT_RE.search(around):
            continue
        out.append(("placeholder", m.group(0), snippet(text, m.start(), m.end())))
    return out


def cutoff_hits(text):
    """Paragraphs (lines) of one text value that end on ', and', ', or', ' and', a comma, or a mid-sentence '...'."""
    out, pos = [], 0
    for line in text.split("\n"):
        start, pos = pos, pos + len(line) + 1
        # a quote or code span ('// Start ...', 'BUILD SUCCESS') stands as one word: it is neither a cutoff nor a joiner
        s = mask_code(reader_text(line), "Q").rstrip()
        if not s or s.lstrip().startswith(("|", "```")):
            continue
        n = count_words(s)
        m = CUTOFF_RE.search(s)
        if m and n >= CUTOFF_MIN_WORDS:
            out.append(("cutoff", m.group(0).strip(), snippet(text, start + max(0, len(line) - 60), start + len(line), 0)))
            continue
        m = ELLIPSIS_END_RE.search(s)
        if m and TRUNCATED_ID_RE.search(s):
            continue  # a shortened hash, key or path ("a502dd...", "cryptography.hazmat...") is display truncation
        if m and n >= ELLIPSIS_MIN_WORDS:
            out.append(("cutoff", m.group(0).strip()[1:].strip(), snippet(text, start + max(0, len(line) - 60), start + len(line), 0)))
    return out


def snippet(text, start, end, pad=40):
    a, b = max(0, start - pad), min(len(text), end + pad)
    return ("..." if a else "") + " ".join(text[a:b].split()) + ("..." if b < len(text) else "")


def hard_hits(kind, text):
    """[(class, matched text, snippet)] of the hard signs in one block of a text.

    kind: "text" for prose, "title" for a title, heading or description, "code" for a code block."""
    out = []
    for name, rx in HARD_ANY:
        for m in rx.finditer(text):
            out.append((name, m.group(0), snippet(text, m.start(), m.end())))
    if kind == "code":  # a quoted command or log is not prose; chatbot talk still counts
        for m in CHATBOT_RX.finditer(text):
            out.append(("chatbot", m.group(0), snippet(text, m.start(), m.end())))
        return out
    out += example_hits(text)
    for name, rx in HARD_TEXT:
        for m in rx.finditer(text):
            out.append((name, m.group(0), snippet(text, m.start(), m.end())))
    for m in FENCE_RE.finditer(text):
        out.append(("markdown", m.group(0), snippet(text, m.start(), m.end())))
    left = mask_code(text)
    if kind == "text":  # **x** renders as bold in prose; what is left over shows as asterisks
        left = BOLD_PAIR_RE.sub(lambda m: " " * len(m.group(0)), left)
    for m in STARS_RE.finditer(left):
        out.append(("markdown", "**", snippet(text, m.start(), m.end())))
    if kind == "text":
        out += cutoff_hits(text)
    return out


class RulesError(Exception):
    pass


def _section(md, heading):
    m = re.search(r"^###\s+" + re.escape(heading) + r"\b[^\n]*\n(.*?)(?=^#{2,3}\s|\Z)", md, re.M | re.S)
    return m.group(1) if m else ""


def _split_terms(cell):
    """'highlight (verb), underscore (verb)' -> [('highlight', 'verb'), ('underscore', 'verb')]; commas inside () kept."""
    parts, cur, depth = [], "", 0
    for ch in cell:
        depth += (ch == "(") - (ch == ")")
        if ch == "," and depth == 0:
            parts.append(cur)
            cur = ""
        else:
            cur += ch
    parts.append(cur)
    out = []
    for t in parts:
        t = t.strip().strip("`\"")
        note = " ".join(re.findall(r"\(([^)]*)\)", t)).strip()
        term = " ".join(re.sub(r"\([^)]*\)", " ", t).split()).lower()
        if term:
            out.append((term, note))
    return out


def _table_first_cells(section, header):
    cells = []
    for line in section.splitlines():
        line = line.strip()
        if not line.startswith("|"):
            continue
        first = line.strip("|").split("|")[0].strip()
        if not first or set(first) <= set("-: ") or first.lower() == header:
            continue
        cells.append(first)
    return cells


def parse_rules(md):
    """{'A': [(term, note)], 'B': [(term, note)], 'patterns': [name]} from the text of the rule file."""
    a = []
    for cell in _table_first_cells(_section(md, "List A"), "word or phrase"):
        a += _split_terms(cell)
    m = re.search(r":\s*(.+?)\.(?:\s|$)", _section(md, "List B"), re.S)
    b = _split_terms(m.group(1)) if m else []
    patterns = _table_first_cells(_section(md, "Patterns"), "pattern")
    return {"A": a, "B": b, "patterns": patterns}


def norm_name(name):
    return " ".join(re.sub(r"[^a-z0-9]+", " ", name.lower()).split())

# How a listed word is matched when its note or meaning needs more than its inflections (the lists stay in the file).
SPECIAL = {
    "additionally": r"(?:(?<=[.!?]\s)|(?<=^))Additionally\b",  # "opening a sentence": case-sensitive, sentence start
    # "abstract" landscape only: not screen orientation or garden landscaping
    "landscape": r"(?<!in\s)landscapes?(?!\s*(?:mode|orientation|photos?|lighting|lights?|fabric|design|edging|timbers?|rake|rakes|blade))",
    # "key (adjective)": a modifier before a lowercase word that is not a function word or a noun it forms a compound
    # with (key lock, key action, key travel), and not after a number ("61 key") or a word naming a real key.
    "key": (r"(?<!\d\s)(?<!backup\s)(?<!spare\s)(?<!physical\s)(?<!override\s)(?<!emergency\s)(?<!master\s)key"
            r"(?=\s+(?!(?:and|or|to|for|with|in|on|of|that|is|are|was|were|can|will|from|at|by|as|it|they|this|the"
            r"|a|an|lock|locks|locking|action|actions|count|sensitivity|velocity|bed|beds|range|ranges|travel|switch"
            r"|switches|caps?|board|boards|fob|fobs|press|presses|stroke|strokes|chain|chains|ring|rings|layout"
            r"|rollover|feel|height|card|cards|pad|pads|code|codes|weight|weighting|weighted|type|types|safe|safes"
            r"|entry|override|slot|slots|hole|holes|cabinet|cabinets|box|boxes|backup|size|sizes|surface|response"
            r"|mapping|remapping|labels?|legends?|light|lights|lighting|wobble|spacing|tester|puller|organizer|hider|hiders"
            r"|storage|holder|holders|hook|hooks|duplicate|copy|copies|blank|blanks|cutter|cutting|tag|tags)\b)[a-z])"),
}

FUNCTION_WORDS = {"with", "to", "of", "in", "for", "on", "at", "by", "as"}


def inflect(word):
    """Regex of one listed word with its common inflections (delve: delves, delved, delving; boasts: boast, boasted)."""
    w = re.escape(word)
    if word.endswith(("ing", "ed", "ly", "ies", "ss")) or len(word) < 4:
        return w
    if word.endswith("e"):
        return re.escape(word[:-1]) + r"(?:e|es|ed|ing|ement|ements)"
    if word.endswith("y"):
        return re.escape(word[:-1]) + r"(?:y|ies|ied)"
    if word.endswith("s"):
        return re.escape(word[:-1]) + r"(?:s|ed|ing)?"
    return w + r"(?:s|es|ed|ing|ly)?"


def term_regex(term):
    """Compiled regex of one list term (a word or a phrase); phrases inflect their last word with a plural s only."""
    if term in SPECIAL:
        flags = re.M if term == "additionally" else I | re.M
        body = SPECIAL[term]
    else:
        words = term.replace("-", " ").split()
        if len(words) == 1:
            body = inflect(words[0])
        else:
            last = re.escape(words[-1]) + ("" if words[-1] in FUNCTION_WORDS else "s?")
            body = r"[\s-]+".join([re.escape(x) for x in words[:-1]] + [last])
        flags = I | re.M
    if term != "additionally":
        body = r"(?<![\w'-])(?:" + body + r")(?![\w-])"
    return re.compile(body, flags)


class Rules:
    def __init__(self, parsed):
        self.a = [(t, n, term_regex(t)) for t, n in parsed["A"]]
        self.b = [(t, n, term_regex(t)) for t, n in parsed["B"]]
        self.file_patterns = parsed["patterns"]


def load_rules(path):
    try:
        with open(path, encoding="utf-8") as fh:
            parsed = parse_rules(fh.read())
    except OSError as e:
        raise RulesError(f"{path}: unreadable ({e})")
    if not parsed["A"] or not parsed["B"]:
        raise RulesError(f"{path}: parsing found {len(parsed['A'])} List A and {len(parsed['B'])} List B words "
                         "(headings '### List A' and '### List B' changed?)")
    names = {norm_name(n) for n in parsed["patterns"]}
    missing = [n for n in PATTERNS if norm_name(n) not in names]
    if missing:
        raise RulesError(f"{path}: the pattern table no longer names {', '.join(missing)}; align PATTERNS with the file")
    return Rules(parsed)


class LangRules:
    """The sign lists of one language (ai-signs-<lang>.json): list_a and list_b entries are {"en", "regex"}; the
    patterns carry the English table's names; hard holds the language's chatbot phrases; joiners the words a cut-off
    line ends on. Every regex is matched case-insensitively as a whole word."""

    def __init__(self, data):
        self.lang = data["lang"]
        self.capital_is_name = not data.get("nouns_capitalized", False)
        wrap = lambda r: re.compile(r"(?<![\w'-])(?:" + r + r")(?![\w-])", I | re.M)
        self.a = [(e["regex"], e.get("en", ""), wrap(e["regex"])) for e in data["list_a"]]
        self.b = [(e["regex"], e.get("en", ""), wrap(e["regex"])) for e in data.get("list_b", [])]
        self.patterns = [(name, re.compile(rx, I | re.M)) for name, rx in data["patterns"].items()]
        hard = data.get("hard", [])
        self.hard = re.compile("|".join(f"(?:{r})" for r in hard), I) if hard else None
        j = data.get("joiners", "")
        self.cutoff = re.compile(r"(?:,\s*(?:" + j + r")|\s(?:" + j + r")|,)\s*$", I) if j else None
        unknown = [n for n in data["patterns"] if norm_name(n) not in {norm_name(k) for k in PATTERNS}]
        if unknown:
            raise RulesError(f"{data['lang']}: pattern names not in the English table: {', '.join(unknown)}")

    def hard_hits(self, text, cutoff=True):
        out = []
        if self.hard is not None:
            for m in self.hard.finditer(text):
                out.append(("chatbot", m.group(0), snippet(text, m.start(), m.end())))
        if cutoff and self.cutoff is not None:
            for line in text.split("\n"):
                s = mask_code(reader_text(line), "Q").rstrip()
                m = self.cutoff.search(s)
                if m and count_words(s) >= CUTOFF_MIN_WORDS and not CUTOFF_RE.search(s):  # English joiners: hard_hits
                    out.append(("cutoff", m.group(0).strip(), snippet(s, max(0, len(s) - 60), len(s), 0)))
        return out


def load_lang_rules(path):
    try:
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, ValueError) as e:
        raise RulesError(f"{path}: unreadable ({e})")
    if not data.get("list_a") or not data.get("patterns"):
        raise RulesError(f"{path}: no list_a or no patterns")
    try:
        return LangRules(data)
    except (KeyError, re.error) as e:
        raise RulesError(f"{path}: bad entry ({e})")

# Patterns of the rule file's pattern table (content/signs.md), keyed by its names (checked against the file at load time). The table rows
# Reflexive group of 3, Elegant variation, Lead that defines a list and Same-shaped sentences are not measured here.
PATTERNS = {
    "Puffery about significance": (
        r"\b(?:stands?|stood) as a testament\b|\bis a (?:testament|reminder)\b"
        r"|\bplay(?:s|ed|ing)? an? (?:crucial|pivotal|vital|key|significant|central) role\b"
        r"|\b(?:underscor|highlight)(?:es|ed|s|ing)? (?:its|the|their) (?:importance|significance)\b|\breflects? broader\b"
        r"|\b(?:enduring|lasting) legacy\b|\bsetting the stage for\b|\bmarks? a (?:shift|turning point)\b"
        r"|\b(?:in an? )?evolving landscape\b|\bfocal point\b|\bindelible mark\b|\bdeeply rooted\b"
        r"|\bha(?:s|ve) shaped (?:the )?(?:conversations?|debates?|discussions?)\b|\bsparked (?:discussions?|debates?)\b"),
    "Trailing -ing analysis clause": (
        r",\s+(?:highlighting|underscoring|emphasi[sz]ing|showcasing|ensuring|reflecting|symbolizing"
        r"|contributing to|fostering|enhancing)\b"),
    "Vague connection": r"\b(?:associated with|in connection with|in association with)\b",
    "Weasel attribution": (r"\b(?:experts (?:argue|say|agree|note|suggest)|observers (?:note|say)|industry reports"
                           r"|many users (?:note|say|report)|some critics|several sources)\b"),
    "Contrast formula": (r"\bnot (?:just|only|merely) [^.;:!?]{1,80}?,? but\b|\b(?:it'?s|it is) not [^.;:!?]{1,40}?, (?:it'?s|it is)\b"
                         r"|\bno \w+, no \w+, just\b"),  # "rather than" is reviewer judgment only (rule file)
    "Avoiding is and has": r"\b(?:serv(?:e|es|ed|ing)|stand(?:s|ing)?|stood|function(?:s|ed|ing)?) as\b",
    "Hedging about information": (
        r"\bbased on (?:the )?available (?:information|data)\b|\bwhile specific details are limited\b"
        r"|\bnot widely (?:documented|available|reported)\b|\bin the provided (?:sources|search results|text)\b"
        r"|\b(?:it'?s|it is) (?:important|worth|crucial|essential) to (?:note|remember|understand|consider)\b"
        r"|\bit is crucial to remember\b|\bworth noting\b"),
    "Summary ending": r"(?:(?<=^)|(?<=[.!?]\s)|(?<=\n))(?:In summary|In conclusion|Overall|To sum up),",
    '"Despite challenges" ending': (r"\bDespite (?:its|their|these|the) [^.]{0,80}?\b(?:challenges|limitations|setbacks)\b"
                                    r"|\bfaces? (?:several|many|numerous|some) challenges\b|\bchallenges and (?:the )?future outlook\b"),
    "Directory padding": (r"\b(?:listings?|records?|directories|databases?) (?:identify|identifies|list|lists) [^.]{1,40}? as\b"
                          r"|\bmaintains an active (?:digital|online|social media) presence\b"),
}

PATTERN_LIMIT = 3  # rule file density signals 2 and 3

PATTERN_RX = [(name, re.compile(rx, I | re.M)) for name, rx in PATTERNS.items()]

VERB_NOTE_DET = re.compile(r"(?:\b(?:a|an|the|its|their|this|these|those|our|your|his|her|key|main|top)\s+)$", I)

MD_LINK_RE = re.compile(r"\[([^\]\n]{1,300})\]\([^)\s]*\)")

WIKI_LINK_RE = re.compile(r"\[\[([^\]|]{1,200})\|[^\]]{1,200}\]\]")

URL_RE = re.compile(r"https?://[^\s)\]\"'>]+|www\.[^\s)\]\"'>]+")

TAG_RE = re.compile(r"<!--.*?-->|<[^>]+>", re.S)

TOKEN_RE = re.compile(r"[^\W_](?:[\w'’-]*[^\W_])?")


def reader_text(text):
    """The words a reader sees: link targets, URLs and HTML tags blanked, link labels kept."""
    text = MD_LINK_RE.sub(lambda m: m.group(1), text)
    text = WIKI_LINK_RE.sub(lambda m: m.group(1), text)
    text = TAG_RE.sub(" ", text)
    return URL_RE.sub(" ", text)


def count_words(text):
    return len(TOKEN_RE.findall(text))


def proper_noun(text, start):
    """True when a watched word is capitalized inside a sentence: a name ("CNN Underscored", "Key West"), not a word choice."""
    if not text[start:start + 1].isupper():
        return False
    before = text[:start].rstrip(" \t\"'(“‘")
    return bool(before) and before[-1] not in ".!?:;\n"


def _longest_first(cands):
    """Drop hits that overlap a longer hit: [(label, match, start, end)] in text order."""
    cands.sort(key=lambda c: (-(c[3] - c[2]), c[2]))
    taken, out = [], []
    for label, word, a, b in cands:
        if any(a < tb and ta < b for ta, tb in taken):
            continue
        taken.append((a, b))
        out.append((label, word, a, b))
    return sorted(out, key=lambda h: h[2])


def word_hits(text, terms, capital_is_name=True):
    """[(term, match, start, end)] of one word list in reader text; overlaps count once ("is a testament to" once).
    capital_is_name False (German, where every noun is capitalized): a capitalized hit inside a sentence still counts."""
    cands = []
    for term, note, rx in terms:
        for m in rx.finditer(text):
            if m.end() == m.start() or (capital_is_name and proper_noun(text, m.start())):
                continue
            if "verb" in note.split() and VERB_NOTE_DET.search(text[max(0, m.start() - 12):m.start()]):
                continue  # "(verb)" in the file: "the highlights", "a key highlight" are nouns
            cands.append((term, m.group(0), m.start(), m.end()))
    return _longest_first(cands)


def pattern_hits(text, pattern_rx=None):
    cands = [(name, m.group(0), m.start(), m.end()) for name, rx in (pattern_rx or PATTERN_RX) for m in rx.finditer(text)
             if m.end() > m.start()]
    return _longest_first(cands)


def density(hits, words):
    """List A hits per 1,000 words; a text under 1,000 words counts as 1,000 (rule file, density signal 1)."""
    return round(hits * 1000.0 / max(words, 1000), 2)


def pattern_verdict(counts, limit=3):
    """True (fails) when one pattern is used `limit` or more times or `limit` or more different patterns appear."""
    return bool(counts) and (max(counts.values()) >= limit or len(counts) >= limit)

SKIP_TAGS = {"script", "style", "noscript", "template", "svg", "iframe", "canvas", "select", "object"}

VOID_TAGS = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source", "track", "wbr"}

BLOCK_TAGS = {"p", "div", "li", "ul", "ol", "dl", "dt", "dd", "td", "th", "tr", "table", "thead", "tbody", "tfoot",
              "caption", "blockquote", "figure", "figcaption", "section", "article", "aside", "header", "footer", "main",
              "nav", "summary", "details", "form", "fieldset", "legend", "label", "button", "hr", "address", "h1", "h2",
              "h3", "h4", "h5", "h6", "pre", "body"}

HEADING_TAGS = {"h1", "h2", "h3", "h4", "h5", "h6"}

CODE_TAGS = {"pre", "code", "kbd", "samp"}

INLINE_CODE_MARK = "[code]"  # stands for inline code in a sentence: no word, no cutoff, no hard sign


class PageText(HTMLParser):
    """Visible text of one page as blocks: [(kind, text, in_main, in_nav)] with kind text, heading or code."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.blocks, self.buf, self.code_buf = [], [], []
        self.title, self.description, self.has_main = "", "", False
        self.skip_tag, self.skip_depth = None, 0
        self.code_depth = self.main_depth = self.nav_depth = 0
        self.heading = None
        self.in_title = False

    def _flush(self):
        text = " ".join("".join(self.buf).split())
        self.buf = []
        if text and text.replace(INLINE_CODE_MARK, "").strip():
            self.blocks.append(("heading" if self.heading else "text", text, self.main_depth > 0, self.nav_depth > 0))

    def _flush_code(self):
        text = "".join(self.code_buf).strip()
        self.code_buf = []
        if text:
            self.blocks.append(("code", text, self.main_depth > 0, self.nav_depth > 0))

    def handle_starttag(self, tag, attrs):
        if self.skip_tag:
            if tag == self.skip_tag:
                self.skip_depth += 1
            return
        a = dict(attrs)
        style = (a.get("style") or "").replace(" ", "").lower()
        hidden = "hidden" in a or a.get("aria-hidden") == "true" or "display:none" in style
        if tag == "meta" and (a.get("name") or "").lower() == "description":
            self.description = (a.get("content") or "").strip()
        if tag == "title":
            self.in_title = True
            return
        if (tag in SKIP_TAGS or hidden) and tag not in VOID_TAGS:
            self.skip_tag, self.skip_depth = tag, 1
            return
        if tag in CODE_TAGS:
            if self.code_depth == 0 and tag == "pre":
                self._flush()
            elif self.code_depth == 0:
                self.buf.append(" " + INLINE_CODE_MARK + " ")
            self.code_depth += 1
            return
        if self.code_depth:
            if tag == "br":
                self.code_buf.append("\n")
            return
        if tag in BLOCK_TAGS:
            self._flush()
        if tag == "br":
            self.buf.append(" ")
        if tag == "main":
            self.main_depth += 1
            self.has_main = True
        elif tag == "nav":
            self.nav_depth += 1
        if tag in HEADING_TAGS:
            self.heading = tag

    def handle_endtag(self, tag):
        if self.skip_tag:
            if tag == self.skip_tag:
                self.skip_depth -= 1
                if self.skip_depth <= 0:
                    self.skip_tag = None
            return
        if tag == "title":
            self.in_title = False
            return
        if tag in CODE_TAGS and self.code_depth:
            self.code_depth -= 1
            if self.code_depth == 0:
                self._flush_code()
            return
        if self.code_depth:
            return
        if tag in BLOCK_TAGS:
            self._flush()
        if tag in HEADING_TAGS:
            self.heading = None
        if tag == "main" and self.main_depth:
            self.main_depth -= 1
        elif tag == "nav" and self.nav_depth:
            self.nav_depth -= 1

    def handle_data(self, data):
        if self.in_title:
            self.title += data
        elif self.skip_tag:
            return
        elif self.code_depth:
            self.code_buf.append(data)
        else:
            self.buf.append(data)

    def close(self):
        super().close()
        self._flush_code()
        self._flush()


def page_body(html):
    """One HTML page as an article body: title, description, blocks (text), headings, pre_code (code; chatbot check
    only). Visible text only: script, style, hidden and similar elements dropped; the <main> element when the page has
    one, else the whole body without <nav>."""
    p = PageText()
    p.feed(html)
    p.close()
    keep = [b for b in p.blocks if b[2]] if p.has_main else [b for b in p.blocks if not b[3]]
    body = {"title": " ".join(p.title.split()), "description": p.description,
            "blocks": [t for k, t, _, _ in keep if k == "text"],
            "headings": [{"heading": t} for k, t, _, _ in keep if k == "heading"],
            "pre_code": [t for k, t, _, _ in keep if k == "code"]}
    return {k: v for k, v in body.items() if v}


# Markdown and plain text -------------------------------------------------------------------------------------------
MD_FENCE_LINE = re.compile(r"^\s{0,3}(```+|~~~+)")
MD_HEADING = re.compile(r"^\s{0,3}#{1,6}\s+(.*?)\s*#*\s*$")
MD_ITEM = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s+(?:\[[ xX]\]\s+)?")
MD_RULE = re.compile(r"^\s*(?:(?:-\s*){3,}|(?:\*\s*){3,}|(?:_\s*){3,}|=+|\|?[\s:|-]*-[\s:|-]*\|[\s:|-]*)$")
MD_CODE = re.compile(r"(`+)(?!`)(.+?)(?<!`)\1(?!`)", re.S)


def markdown_body(text):
    """One Markdown text as a body: headings, prose blocks (wrapped lines joined), code blocks apart."""
    body = {"blocks": [], "headings": [], "pre_code": []}
    lines = text.replace("\r\n", "\n").split("\n")
    if lines and lines[0].strip() == "---":  # front matter
        for i in range(1, len(lines)):
            if lines[i].strip() in ("---", "..."):
                lines = lines[i + 1:]
                break
    buf, code, fence = [], [], None

    def flush():
        if buf:
            block = " ".join(buf)
            body["pre_code"] += [m.group(2) for m in MD_CODE.finditer(block)]
            block = MD_CODE.sub(" " + INLINE_CODE_MARK + " ", block)
            block = " ".join(block.split())
            if block.replace(INLINE_CODE_MARK, "").strip():
                body["blocks"].append(block)
            buf.clear()

    for line in lines:
        m = MD_FENCE_LINE.match(line)
        if fence:
            if m and m.group(1).startswith(fence):
                body["pre_code"].append("\n".join(code))
                code, fence = [], None
            else:
                code.append(line)
            continue
        if m:
            flush()
            fence = m.group(1)
            continue
        h = MD_HEADING.match(line)
        if h:
            flush()
            body["headings"].append(MD_CODE.sub(INLINE_CODE_MARK, h.group(1)))
        elif not line.strip() or MD_RULE.match(line):
            flush()
        elif line.lstrip().startswith("|"):  # a table row: every cell is its own block
            flush()
            for cell in re.split(r"(?<!\\)\|", line.strip().strip("|")):
                buf.append(cell.strip())
                flush()
        else:
            line = re.sub(r"^\s*(?:>\s?)+", "", line)
            if MD_ITEM.match(line):
                flush()
                line = MD_ITEM.sub("", line)
            buf.append(line.strip())
    flush()
    if code:
        body["pre_code"].append("\n".join(code).rstrip())
    return {k: v for k, v in body.items() if v}


def text_body(text):
    """Plain text: paragraphs are blocks. Markdown marks stay, because a plain text shows them to the reader."""
    blocks = [" ".join(p.split()) for p in re.split(r"\n\s*\n", text)]
    return {"blocks": [b for b in blocks if b]}


def body_parts(body):
    """[(kind, field, text)] of one body."""
    parts = [("title", k, body[k]) for k in ("title", "description") if body.get(k)]
    parts += [("title", f"heading {i + 1}", t) for i, t in enumerate(body.get("headings", []))]
    parts += [("text", f"block {i + 1}", t) for i, t in enumerate(body.get("blocks", []))]
    parts += [("code", f"code {i + 1}", t) for i, t in enumerate(body.get("pre_code", []))]
    return parts


def looks_english(text):
    letters = [c for c in text if c.isalpha()]
    return not letters or sum(1 for c in letters if ord(c) > 127) / len(letters) <= 0.15


# One text ----------------------------------------------------------------------------------------------------------
def scan_body(body, rules, threshold=3.0, lang_rules=None, examples=3):
    """The scan of one text. A text that is clearly not English is scored only with its own --lang lists."""
    parts = body_parts(body)
    prose = [(kind, field, reader_text(t)) for kind, field, t in parts if kind != "code"]
    words = sum(count_words(t) for _, _, t in prose)
    scored = lang_rules is not None or looks_english(" ".join(t for _, _, t in prose))
    hard = []
    for kind, field, text in parts:
        hits = hard_hits(kind, text)
        if lang_rules is not None:
            hits += lang_rules.hard_hits(text, cutoff=kind == "text")
        if lang_rules is not None or not scored:  # a closing ellipsis means "and so on" in several languages
            hits = [h for h in hits if not (h[0] == "cutoff" and h[1].endswith(("...", "\u2026")))]
        hard += [{"class": c, "match": m, "field": field, "snippet": s} for c, m, s in hits]
    a, b, p = collections.Counter(), collections.Counter(), collections.Counter()
    quotes, pattern_quotes = [], {}
    if scored:
        terms_a, terms_b = (lang_rules.a, lang_rules.b) if lang_rules else (rules.a, rules.b)
        pattern_rx = lang_rules.patterns if lang_rules else None
        capital = lang_rules.capital_is_name if lang_rules else True
        for kind, _, text in prose:
            for term, _, s, e in word_hits(text, terms_a, capital):
                a[term] += 1
                if len(quotes) < examples:
                    quotes.append(snippet(text, s, e, 30))
            if kind == "text":  # labels such as "Key specs" are not prose
                for term, _, _, _ in word_hits(text, terms_b, capital):
                    b[term] += 1
            for name, _, s, e in pattern_hits(text, pattern_rx):
                p[name] += 1
                pattern_quotes.setdefault(name, snippet(text, s, e, 30))
    hits = sum(a.values())
    dens = density(hits, words) if scored else None
    fail_density = bool(scored and dens >= threshold)
    fail_patterns = bool(scored and pattern_verdict(p, PATTERN_LIMIT))
    return {"words": words, "scored": scored, "hard": hard, "watched": dict(a.most_common()), "watched_hits": hits,
            "watched_quotes": quotes, "density": dens, "weak_repeats": {t: n for t, n in b.items() if n >= 3},
            "patterns": dict(p.most_common()), "pattern_quotes": pattern_quotes,
            "fail_density": fail_density, "fail_patterns": fail_patterns,
            "fail": bool(hard) or fail_density or fail_patterns}


# Sources -----------------------------------------------------------------------------------------------------------
MD_EXT, HTML_EXT, TXT_EXT = (".md", ".markdown", ".mdx"), (".html", ".htm"), (".txt",)
USER_AGENT = "Mozilla/5.0 (compatible; signs-of-ai)"
FETCH_TIMEOUT, FETCH_GAP = 30, 0.5


class SourceError(Exception):
    pass


def html_body(html):
    b = page_body(html)
    b["headings"] = [h["heading"] for h in b.get("headings", [])]
    return b


def fetch_url(url, timeout=FETCH_TIMEOUT):
    try:
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "text/html"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.read().decode(r.headers.get_content_charset() or "utf-8", errors="replace")
    except (urllib.error.URLError, OSError, ValueError, LookupError) as e:
        raise SourceError(f"{url}: fetch failed ({e})")


def read_file(path):
    try:
        with open(path, encoding="utf-8", errors="replace") as fh:
            text = fh.read()
    except OSError as e:
        raise SourceError(f"{path}: unreadable ({e})")
    ext = os.path.splitext(path)[1].lower()
    if ext in HTML_EXT:
        return html_body(text)
    return text_body(text) if ext in TXT_EXT else markdown_body(text)


def expand(target):
    """One file, or every text file under a folder (hidden folders and node_modules skipped)."""
    if not os.path.isdir(target):
        return [target]
    found = []
    for d, dirs, files in os.walk(target):
        dirs[:] = sorted(x for x in dirs if not x.startswith(".") and x != "node_modules")
        found += [os.path.join(d, f) for f in sorted(files) if f.lower().endswith(MD_EXT + HTML_EXT + TXT_EXT)]
    if not found:
        raise SourceError(f"{target}: no .md, .html or .txt file")
    return found


def load(sources):
    out, fetched = [], False
    for s in sources:
        if s == "-":
            out.append(("stdin", markdown_body(sys.stdin.read())))
        elif re.match(r"https?://", s, I):
            if fetched:
                time.sleep(FETCH_GAP)
            fetched = True
            out.append((s, html_body(fetch_url(s))))
        else:
            out += [(p, read_file(p)) for p in expand(s)]
    return out


# Report ------------------------------------------------------------------------------------------------------------
def report(results, threshold, examples, out=print):
    for name, r in results:
        out(f"{'FAIL' if r['fail'] else 'ok':4}  {name}  ({r['words']} words)")
        for h in r["hard"][:examples]:
            out(f"      hard      {h['class']}: {h['snippet']}  [{h['field']}]")
        if len(r["hard"]) > examples:
            out(f"      hard      and {len(r['hard']) - examples} more (--examples)")
        if not r["scored"]:
            out("      not English: only the hard signs were checked; pass --lang for a supported language")
            continue
        if r["watched_hits"]:
            top = ", ".join(f"{t} x{n}" for t, n in list(r["watched"].items())[:8])
            out(f"      density   {r['density']} per 1,000 words, limit {threshold:g}: {top}")
        for p, n in r["patterns"].items():
            out(f"      pattern   {p} x{n}: {r['pattern_quotes'][p]}")
        if r["weak_repeats"]:
            out("      repeated  " + ", ".join(f"{t} x{n}" for t, n in r["weak_repeats"].items()))
    out(f"\n{len(results)} texts, {sum(1 for _, r in results if r['hard'])} with a hard sign, "
        f"{sum(1 for _, r in results if r['fail_density'])} over the density limit, "
        f"{sum(1 for _, r in results if r['fail_patterns'])} over the pattern limit")


def main(argv=None):
    ap = argparse.ArgumentParser(description="Scan text for the signs that make it read as machine-written.")
    langs = sorted(f[:-5] for f in os.listdir(LANG_DIR) if f.endswith(".json"))
    ap.add_argument("source", nargs="+", help="file, folder, URL, or - for standard input")
    ap.add_argument("--lang", choices=langs, help="score with this language's lists instead of the English ones")
    ap.add_argument("--threshold", type=float, default=3.0, help="watched words per 1,000 words that fail (default 3)")
    ap.add_argument("--examples", type=int, default=5, help="hard signs printed per text (default 5)")
    ap.add_argument("--strict", action="store_true", help="exit 3 on density and pattern failures too")
    ap.add_argument("--json", action="store_true", help="print the full result as JSON")
    args = ap.parse_args(argv)
    if args.threshold <= 0:
        ap.error("--threshold must be above 0")
    try:
        rules = load_rules(RULES_FILE)
        lang_rules = load_lang_rules(os.path.join(LANG_DIR, args.lang + ".json")) if args.lang else None
        results = [(n, scan_body(b, rules, args.threshold, lang_rules)) for n, b in load(args.source)]
    except (RulesError, SourceError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps([{"source": n, **r} for n, r in results], ensure_ascii=False, indent=2))
    else:
        report(results, args.threshold, args.examples)
    bad = any(r["fail"] if args.strict else r["hard"] for _, r in results)
    return 3 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
