"""Find code names in a question that no indexed source contains."""

import re

WORD = re.compile(r"\w+")

HAS_LETTER = re.compile(r"[A-Za-z]")

CODE_NAME_CANDIDATE = re.compile(r"[A-Za-z_]\w*(?:(?:\.|::)[A-Za-z_]\w*)*")

INNER_CAPITAL = re.compile(r"[a-z][A-Z]|[A-Z][a-z]+[A-Z]")

NAME_SEPARATOR = re.compile(r"\.|::")


def parts(name):
    return [p for p in NAME_SEPARATOR.split(name) if p]


def is_code_name(token):
    ps = parts(token)
    if len(ps) > 1:
        return all(len(p) >= 2 for p in ps)
    p = ps[0]
    return ("_" in p.strip("_") and HAS_LETTER.search(p) is not None) or INNER_CAPITAL.search(
        p
    ) is not None


def code_names(question):
    return list(dict.fromkeys(t for t in CODE_NAME_CANDIDATE.findall(question) if is_code_name(t)))


def known_words(texts):
    known = set()
    for t in texts:
        known.update(WORD.findall(t.lower()))
    return known


def unknown_names(question, known):
    return [n for n in code_names(question) if any(p.lower() not in known for p in parts(n))]
