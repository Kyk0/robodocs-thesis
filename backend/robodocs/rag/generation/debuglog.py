"""Error-log questions: pick the error lines of a pasted log and build the search query."""

import re

ERROR_LINE = re.compile(
    r"error|exception|fail|fatal|cannot|can't|could not|unable|not found|no such|"
    r"no module|undefined|what\(\)|terminate called|segmentation|abort|denied|invalid|"
    r"warn|missing|refused|timed? ?out",
    re.I,
)

TRACEBACK_HEADER = re.compile(r"^\s*traceback \(most recent call last\)", re.I)

LOG_TIMESTAMP = re.compile(r"\d{4}-\d\d-\d\d[ T]\d\d:\d\d:\d\d(?:[.,]\d+)?(?:Z|[+-]\d\d:?\d\d)?")

LOG_UPTIME = re.compile(r"\[\s*\d+(?:\.\d+)?\s*\]")

HEX_NUMBER = re.compile(r"\b0x[0-9a-fA-F]+\b")

IPV4_ADDRESS = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}(?::\d+)?\b")

IPV6_ADDRESS = re.compile(r"\b(?:[0-9a-fA-F]{1,4}:){3,7}[0-9a-fA-F]{1,4}\b")

LOG_NOISE = (LOG_TIMESTAMP, LOG_UPTIME, HEX_NUMBER, IPV4_ADDRESS, IPV6_ADDRESS)

FILE_PATH = re.compile(r"(?<![\w.])(?:[A-Za-z]:)?(?:[/\\][\w.+@~-]+){2,}")

PATH_SEPARATOR = re.compile(r"[/\\]")


DEBUG_QUERY_CHARS = 500

PARTS = ("Likely cause", "How to check", "Fix", "Sources")


def debug_section_heading(part: str) -> re.Pattern[str]:
    return re.compile(rf"^\s*(?:#+\s*|\*\*)?{re.escape(part)}\b", re.I | re.M)


def clean_line(line):
    for rx in LOG_NOISE:
        line = rx.sub(" ", line)
    line = FILE_PATH.sub(lambda m: PATH_SEPARATOR.split(m.group())[-1], line)
    return " ".join(line.split())


def error_lines(log):
    lines = log.splitlines()
    keep = []
    for i, line in enumerate(lines):
        if ERROR_LINE.search(line) and not TRACEBACK_HEADER.match(line):
            keep.append(line)
            keep += [x for x in lines[i + 1 : i + 3] if x[:1] in (" ", "\t") and x.strip()]
    if not keep:
        keep = [x for x in lines if x.strip()][-5:]
    out = []
    for line in map(clean_line, keep):
        if line and line not in out:
            out.append(line)
    return out


def search_query(log):
    text = " | ".join(error_lines(log))
    return text[:DEBUG_QUERY_CHARS].rstrip(" |")


def sections(answer):
    found = []
    for part in PARTS:
        if debug_section_heading(part).search(answer):
            found.append(part)
    return found
