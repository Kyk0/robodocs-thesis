"""Check an answer: its citation numbers and the code names it uses."""

import re

from robodocs.rag.checks import name_check

CODE_BLOCK = re.compile(r"```.*?(?:```|$)", re.S)

INLINE_CODE = re.compile(r"`[^`\n]*`")

URL = re.compile(r"https?://\S+")

CITATION = re.compile(r"(?<![\w\[])\[(\d{1,3}(?:\s*,\s*\d{1,3})*)\](?!\()")

PLACEHOLDER_NAME = re.compile(
    r"^(?:your|my|some|example|foo|bar|baz|dummy|sample)(?:_|$)|_name$|_here$", re.I
)


def citations(answer):
    prose = INLINE_CODE.sub(" ", CODE_BLOCK.sub(" ", answer))
    nums = [int(x) for m in CITATION.findall(prose) for x in m.split(",")]
    return list(dict.fromkeys(nums))


def identifiers(answer):
    return name_check.code_names(URL.sub(" ", answer))


def check(answer, hits, index_known=None):
    by_n = {h["n"]: h for h in hits}
    cited = citations(answer)
    known = name_check.known_words(h["title"] + "\n" + h["text"] for h in hits)
    names = identifiers(answer)
    missing = [x for x in names if any(p.lower() not in known for p in name_check.parts(x))]
    placeholders = [x for x in missing if PLACEHOLDER_NAME.search(x)]
    unverified = [x for x in missing if x not in placeholders]
    elsewhere = [
        x
        for x in unverified
        if index_known is not None and all(p.lower() in index_known for p in name_check.parts(x))
    ]
    return {
        "citations": cited,
        "valid_citations": [n for n in cited if n in by_n],
        "invalid_citations": [n for n in cited if n not in by_n],
        "cited_urls": list(dict.fromkeys(by_n[n]["url"] for n in cited if n in by_n)),
        "identifiers": names,
        "not_verified": unverified,
        "placeholders": placeholders,
        "not_verified_but_in_index": elsewhere,
    }
