"""Input check: clean a question and limit its length."""

import unicodedata


class Rejected(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status


def clean_text(text, max_chars, field="question", allow_empty=False):
    text = "".join(
        ch for ch in str(text) if ch in "\n\t" or unicodedata.category(ch) not in ("Cc", "Cf")
    ).strip()
    if not text and not allow_empty:
        raise Rejected(400, f"'{field}' is empty")
    if len(text) > max_chars:
        raise Rejected(413, f"'{field}' is {len(text)} characters; the limit is {max_chars}")
    return text
