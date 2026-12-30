"""Links shown to people: moved pages, missing section anchors, and what stays unchanged."""

import json

import pytest

from robodocs.server.common import links

PAGE = "https://docs.test/page.html"
OLD = "https://docs.test/_part.html"
WHOLE = "https://docs.test/_whole.html"


@pytest.fixture(autouse=True)
def fixes(tmp_path, monkeypatch):
    data = {
        "moved": {OLD: f"{PAGE}#part", WHOLE: PAGE},
        "dead_anchors": {PAGE: ["gone", "with space"]},
    }
    path = tmp_path / "fixes.json"
    path.write_text(json.dumps(data))
    monkeypatch.setattr(links, "DATA", path)
    links._fixes.cache_clear()
    yield
    links._fixes.cache_clear()


@pytest.mark.parametrize(
    ("stored", "shown"),
    [
        (f"{PAGE}#gone", PAGE),
        (f"{PAGE}#with%20space", PAGE),
        (f"{PAGE}#there", f"{PAGE}#there"),
        (PAGE, PAGE),
        (OLD, f"{PAGE}#part"),
        (f"{WHOLE}#there", f"{PAGE}#there"),
        (f"{WHOLE}#gone", PAGE),
        ("https://other.test/x#gone", "https://other.test/x#gone"),
    ],
)
def test_the_link_shown_for_a_stored_url(stored, shown):
    assert links.fix_link(stored) == shown


def test_an_answer_gets_fixed_links_in_its_sources_and_checks():
    event = {
        "hits": [{"url": f"{PAGE}#gone", "source_url": None}],
        "pages": [{"url": OLD}],
        "verify": {"cited_urls": [f"{PAGE}#gone", PAGE]},
    }
    fixed = links.fix_event(event)
    assert fixed["hits"][0] == {"url": PAGE, "source_url": None}
    assert fixed["pages"][0]["url"] == f"{PAGE}#part"
    assert fixed["verify"]["cited_urls"] == [PAGE]


def test_events_without_links_pass_unchanged():
    assert links.fix_event({"event": "token", "text": "x"}) == {"event": "token", "text": "x"}
