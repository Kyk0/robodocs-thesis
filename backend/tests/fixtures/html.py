"""Inspecting rendered HTML for active content."""

from html.parser import HTMLParser

ALLOWED_TAGS = {
    "p", "br", "hr", "strong", "em", "s", "del", "code", "pre", "blockquote", "ul", "ol", "li",
    "a", "table", "thead", "tbody", "tr", "th", "td", "h1", "h2", "h3", "h4", "h5", "h6",
}  # fmt: skip
ALLOWED_ATTRIBUTES = {"href", "rel", "class", "start", "style"}
SAFE_SCHEMES = {"http", "https", "mailto"}


class Markup(HTMLParser):
    def __init__(self, html: str) -> None:
        super().__init__()
        self.tags: list[str] = []
        self.attributes: list[tuple[str, str | None]] = []
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        self.tags.append(tag)
        self.attributes += attrs


def assert_inert(html: str) -> None:
    markup = Markup(html)
    assert set(markup.tags) <= ALLOWED_TAGS
    for name, value in markup.attributes:
        assert name in ALLOWED_ATTRIBUTES
        if name == "href":
            assert value.startswith("#") or value.split(":", 1)[0].lower() in SAFE_SCHEMES
