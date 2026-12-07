"""
The search lexicon, in one place so you can edit it as you learn the corpus.

Each strand is a list of regular expressions (case-insensitive unless noted).
Edit freely - every script reads from here.

Strands and how they are used
-----------------------------
direct      Explicit legal / slang terms. Any hit -> keyword case.
molly       Subculture terms. "Molly" is also a common woman's name in the
            Proceedings, so a bare "Molly" is NOT matched; only forms that are
            almost never names (molly-house, mollies, "a molly", ...). Review
            these hits by hand anyway.
euphemism   Circumlocutions the court used for same-sex acts. Phrase-level only,
            because single words like "abominable" are used for many crimes.
indecency   Later-19th-century charge language. Most "indecent assault" cases
            involve women and girls, so this strand only counts as a keyword
            case when the defendant AND victim are both recorded as male.
blackmail   Threats to accuse someone of sodomy (an 18th-century extortion
            pattern). Reported as its own strand; these trials are often
            tagged as extortion or threats, not as sexual offences.
censorship  Phrases signalling that the printed Proceedings withheld the
            evidence. Not used to select cases; used to measure silence.
"""
import re

STRANDS = {
    "direct": [
        r"\bsodom(y|ies|ite|ites|itical|itically|ize|ized)?\b",
        r"\bbugger(y|ies|ed|ing|s)?\b",
    ],
    "molly": [
        r"\bmoll(y|ey)[- ]?houses?\b",
        r"\bmollies\b",
        r"\b(a|the|called|call'd|call him|call'd him)\s+moll(y|ey)\b",
        r"\bmollying\b",
    ],
    "euphemism": [
        r"\bunnatural\s+(crime|offence|practice|act|sin|vice|passion|desire)s?\b",
        r"\b(detestable|abominable|horrid)\s+(sin|crime|offence|act|vice|practice)s?\b",
        r"\bnot\s+(fit\s+)?to\s+be\s+named\b",
        r"\binfamous\s+(crime|offence)s?\b",
        r"\b(against|contrary\s+to)\s+the\s+order\s+of\s+nature\b",
        r"\bsin\s+against\s+nature\b",
        r"\bcrime\s+against\s+nature\b",
    ],
    "indecency": [
        r"\bgross\s+indecency\b",
        r"\bindecent(ly)?\s+assault(ed|ing)?\b",
        r"\bindecent\s+(practices?|familiarit(y|ies))\b",
    ],
    "blackmail": [
        r"\b(threat\w*|accus\w*|charg\w*|swear\w*)\b.{0,80}\b(sodom\w*|bugger\w*|unnatural|infamous\s+crime)",
    ],
    "censorship": [
        r"\b(un|not\s+)fit\s+(for|to\s+be)\s+publi(cation|shed)\b",
        r"\bimproper\s+(for|to\s+be)\s+publi(cation|shed)\b",
        r"\btoo\s+(indecent|gross|shocking|offensive)\s+(for|to\s+be)\s+(publi\w+|print\w*|detail\w*)\b",
        r"\b(of\s+)?(an?\s+)?(too\s+)?indecent\s+(a\s+)?nature\b",
        r"\bthe\s+(evidence|particulars|details)\b.{0,60}\b(unfit|improper|not\s+fit|cannot\s+be|could\s+not\s+be)\b",
    ],
}

# Strands whose hit alone makes a trial a "keyword case".
SELECTING_STRANDS = ["direct", "molly", "euphemism"]

# Offence subcategory codes for the "tagged" lens. Matched with a regex because
# the exact code spellings vary across XML releases; 02_parse.py prints every
# sexual-offence subcategory it finds so you can confirm this catches the right ones.
TAGGED_SUBCAT_PATTERN = re.compile(r"sodom", re.I)

# Simple terms for the live-API cross-check (01_download.py probe).
API_PROBE_TERMS = [
    "sodomy", "sodomite", "sodomitical", "buggery", "molly",
    "mollies", "unnatural crime", "unnatural offence", "infamous crime",
    "unfit for publication", "gross indecency",
]

COMPILED = {k: [re.compile(p, re.I | re.S) for p in v] for k, v in STRANDS.items()}


def strand_hits(text):
    """Return {strand: number of matches} for one trial text."""
    return {k: sum(len(p.findall(text)) for p in pats) for k, pats in COMPILED.items()}


def all_matches(text, strands=None):
    """Yield (strand, match) for every match, for keyword-in-context export."""
    for k, pats in COMPILED.items():
        if strands and k not in strands:
            continue
        for p in pats:
            for m in p.finditer(text):
                yield k, m
