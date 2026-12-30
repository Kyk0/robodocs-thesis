"""Headers, limits, access code and throttling that apply to the whole app."""

import pytest

from robodocs.server.common.middleware import CSP

QUESTION = {"question": "rclpy spin_once"}
CODE = "twelve-chars-or-more"


def test_every_answer_carries_the_security_headers_sr15(running):
    headers = running.client.get("/health").headers
    assert headers["content-security-policy"] == CSP
    assert headers["x-content-type-options"] == "nosniff"
    assert headers["x-frame-options"] == "DENY"
    assert headers["referrer-policy"] == "no-referrer"
    assert headers["cache-control"] == "no-store"
    assert "server" not in headers


def test_the_content_security_policy_allows_no_inline_script_or_other_origins_sr15():
    assert "script-src 'self'" in CSP
    assert "'unsafe-inline'" not in CSP
    assert "default-src 'none'" in CSP
    assert "frame-ancestors 'none'" in CSP


def test_error_answers_carry_the_security_headers_too_sr15(running):
    reply = running.client.get("/api/nothing-here")
    assert reply.status_code == 404
    assert reply.headers["x-content-type-options"] == "nosniff"
    assert "content-security-policy" in reply.headers


def test_hsts_is_sent_only_behind_an_https_proxy_sr15(running):
    assert "strict-transport-security" not in running.client.get("/health").headers
    behind = running.client.get("/health", headers={"X-Forwarded-Proto": "https"})
    assert "strict-transport-security" in behind.headers


def test_too_many_request_headers_are_refused_with_431_sr03(start_app):
    app = start_app(limits={"max_header_count": 10})
    extra = {f"X-Pad-{i}": "1" for i in range(20)}
    assert app.client.get("/health", headers=extra).status_code == 431


def test_a_very_long_header_is_refused_with_431_sr03(start_app):
    app = start_app(limits={"max_header_bytes": 200})
    assert app.client.get("/health", headers={"X-Long": "x" * 300}).status_code == 431


def test_a_body_sent_in_chunks_is_refused_at_the_limit_sr03(start_app):
    app = start_app(limits={"max_body_bytes": 100})

    def chunks():
        for _ in range(10):
            yield b"x" * 50

    reply = app.client.post(
        "/api/ask", content=chunks(), headers={"Content-Type": "application/json"}
    )
    assert reply.status_code in (400, 413)


@pytest.mark.xfail(
    strict=True,
    reason="a chunked body over the limit is answered 400 (body parse error), not 413",
)
def test_a_body_sent_in_chunks_over_the_limit_is_a_413_sr03(start_app):
    app = start_app(limits={"max_body_bytes": 100})
    reply = app.client.post(
        "/api/ask",
        content=(b"x" * 50 for _ in range(10)),
        headers={"Content-Type": "application/json"},
    )
    assert reply.status_code == 413


def test_a_cross_site_request_with_a_foreign_origin_is_refused_sr06(running):
    reply = running.client.post(
        "/api/retrieve", json=QUESTION, headers={"Origin": "https://evil.test"}
    )
    assert reply.status_code == 403
    assert "CORS" in reply.json()["error"]


def test_an_origin_listed_in_cors_origins_is_allowed_sr06(start_app):
    app = start_app(server={"cors_origins": "https://site.test"})
    reply = app.client.post("/api/retrieve", json=QUESTION, headers={"Origin": "https://site.test"})
    assert reply.status_code == 200


def test_a_state_changing_request_needs_the_x_requested_with_header_sr12(running):
    bare = running.new_client(csrf=False)
    reply = bare.post("/api/retrieve", json=QUESTION)
    assert reply.status_code == 403
    assert "X-Requested-With" in reply.json()["error"]


def test_access_code_mode_refuses_requests_without_the_code_sr06(start_app):
    app = start_app(server={"access_code": CODE})
    assert app.client.post("/api/retrieve", json=QUESTION).status_code == 401
    wrong = {"Authorization": "Bearer wrong-wrong-wrong"}
    assert app.client.post("/api/retrieve", json=QUESTION, headers=wrong).status_code == 401
    right = {"Authorization": f"Bearer {CODE}"}
    assert app.client.post("/api/retrieve", json=QUESTION, headers=right).status_code == 200


def test_the_health_check_needs_no_access_code(start_app):
    assert start_app(server={"access_code": CODE}).client.get("/health").status_code == 200


def test_a_proxied_request_to_a_server_without_a_code_is_refused_sr06(running):
    reply = running.client.post(
        "/api/retrieve", json=QUESTION, headers={"X-Forwarded-For": "203.0.113.5"}
    )
    assert reply.status_code == 403
    assert "RAG_ACCESS_CODE" in reply.json()["error"]


def test_repeated_wrong_access_codes_from_one_client_are_throttled_sr04(start_app):
    app = start_app(server={"access_code": CODE})
    headers = {"Authorization": "Bearer wrong-wrong-wrong", "X-Forwarded-For": "203.0.113.7"}
    statuses = [
        app.client.post("/api/retrieve", json=QUESTION, headers=headers).status_code
        for _ in range(40)
    ]
    assert 429 in statuses


def test_requests_over_the_rate_limit_get_429_with_retry_after_sr04(start_app):
    app = start_app(server={"access_code": CODE}, limits={"rate_limit_per_min": 3})
    headers = {"Authorization": f"Bearer {CODE}", "X-Forwarded-For": "203.0.113.9"}
    replies = [app.client.post("/api/retrieve", json=QUESTION, headers=headers) for _ in range(5)]
    assert [r.status_code for r in replies] == [200, 200, 200, 429, 429]
    assert int(replies[-1].headers["retry-after"]) >= 1


def test_each_client_has_its_own_rate_limit_sr04(start_app):
    app = start_app(server={"access_code": CODE}, limits={"rate_limit_per_min": 1})
    auth = {"Authorization": f"Bearer {CODE}"}
    for address, expected in (("203.0.113.1", 200), ("203.0.113.2", 200), ("203.0.113.1", 429)):
        reply = app.client.post(
            "/api/retrieve", json=QUESTION, headers={**auth, "X-Forwarded-For": address}
        )
        assert reply.status_code == expected
