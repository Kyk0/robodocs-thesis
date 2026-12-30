"""A moved page is shown with its new link; the prompt keeps the stored URL."""

import json

from robodocs.server.common import links

QUESTION = {"question": "rclpy spin_once callback", "stack": "ROS 2 Jazzy"}


def test_the_shown_link_is_fixed_and_the_prompt_is_not(running, tmp_path, monkeypatch):
    stored = running.client.post("/api/ask", json=QUESTION).json()["hits"][0]["url"]
    new = "https://docs.test/new.html"
    path = tmp_path / "fixes.json"
    path.write_text(json.dumps({"moved": {stored.partition("#")[0]: new}, "dead_anchors": {}}))
    monkeypatch.setattr(links, "DATA", path)
    links._fixes.cache_clear()
    try:
        asked = running.client.post("/api/ask", json=QUESTION).json()
        found = running.client.post("/api/retrieve", json=QUESTION).json()
    finally:
        links._fixes.cache_clear()
    assert asked["hits"][0]["url"].startswith(new)
    assert found["hits"][0]["url"].startswith(new)
    before, after = (messages for messages, _ in running.chat.calls)
    assert before == after
    assert stored in after[-1]["content"]
