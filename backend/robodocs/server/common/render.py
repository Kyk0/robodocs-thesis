"""Answer Markdown to safe HTML, with citations turned into links."""

import html
import re

import nh3
from markdown_it import MarkdownIt

from robodocs.rag.checks.verifier import CITATION

MD = MarkdownIt("commonmark", {"html": False}).enable(["table", "strikethrough"]).disable("image")

TAGS = {
    "p",
    "br",
    "hr",
    "h1",
    "h2",
    "h3",
    "h4",
    "h5",
    "h6",
    "strong",
    "em",
    "s",
    "del",
    "code",
    "pre",
    "blockquote",
    "ul",
    "ol",
    "li",
    "a",
    "table",
    "thead",
    "tbody",
    "tr",
    "th",
    "td",
}
ATTRS = {
    "*": set(),
    "a": {"href"},
    "ol": {"start"},
    "code": {"class"},
    "th": {"style"},
    "td": {"style"},
}
SCHEMES = {"http", "https", "mailto"}
TAG = re.compile(r"(<[^>]*>)")


def link_citations(out, prefix):
    p = html.escape(prefix, quote=True)

    def link(m):
        nums = [x.strip() for x in m.group(1).split(",")]
        if len(nums) == 1:
            return f'<a href="#{p}{nums[0]}">[{nums[0]}]</a>'
        return "[" + ", ".join(f'<a href="#{p}{n}">{n}</a>' for n in nums) + "]"

    parts, skip = TAG.split(out), 0
    for i, part in enumerate(parts):
        if i % 2:
            name = re.match(r"</?(\w+)", part)
            if name and name.group(1) in ("code", "a"):
                skip += -1 if part.startswith("</") else 1
        elif not skip:
            parts[i] = CITATION.sub(link, part)
    return "".join(parts)


def to_html(text, cite_prefix=None):
    out = MD.render(text or "")
    out = nh3.clean(
        out,
        tags=TAGS,
        attributes=ATTRS,
        url_schemes=SCHEMES,
        link_rel="noopener noreferrer nofollow",
        filter_style_properties={"text-align"},
    )
    return link_citations(out, cite_prefix) if cite_prefix else out
