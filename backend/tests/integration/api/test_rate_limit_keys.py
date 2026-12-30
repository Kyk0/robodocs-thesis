"""Question and retrieval limits behind the SSH tunnel: every request comes from 127.0.0.1."""

from fixtures.accounts import add_user

QUESTION = {"question": "rclpy spin_once"}
LOCAL = "127.0.0.1"


def _signed_in_locally(app, name):
    person = add_user(app, name)
    person.client = app.new_client(address=LOCAL)
    assert person.login().status_code == 200
    return person


def _statuses(client, n):
    return [client.post("/api/retrieve", json=QUESTION).status_code for _ in range(n)]


def test_two_users_from_127_0_0_1_have_separate_limits_sr04(start_app):
    app = start_app(accounts=True, limits={"rate_limit_per_min": 2})
    alice = _signed_in_locally(app, "alice")
    bob = _signed_in_locally(app, "bob")
    assert _statuses(alice.client, 3) == [200, 200, 429]
    assert _statuses(bob.client, 3) == [200, 200, 429]


def test_one_user_from_127_0_0_1_gets_429_with_retry_after_sr04(start_app):
    app = start_app(accounts=True, limits={"rate_limit_per_min": 3})
    alice = _signed_in_locally(app, "alice")
    replies = [alice.client.post("/api/retrieve", json=QUESTION) for _ in range(5)]
    assert [r.status_code for r in replies] == [200, 200, 200, 429, 429]
    assert int(replies[-1].headers["retry-after"]) >= 1


def test_a_users_limit_follows_the_user_not_the_session_sr04(start_app):
    app = start_app(accounts=True, limits={"rate_limit_per_min": 1})
    alice = _signed_in_locally(app, "alice")
    assert _statuses(alice.client, 2) == [200, 429]
    second = app.new_client(address=LOCAL)
    alice.client = second
    assert alice.login().status_code == 200
    assert _statuses(second, 1) == [429]


def test_the_question_burst_limit_is_per_user_on_127_0_0_1_sr04(start_app):
    app = start_app(accounts=True, limits={"ask_rate_burst": 1, "ask_rate_per_min": 1})
    alice = _signed_in_locally(app, "alice")
    bob = _signed_in_locally(app, "bob")
    ask = {"question": "How do I spin an rclpy node?"}
    assert alice.client.post("/api/ask", json=ask).status_code == 200
    assert alice.client.post("/api/ask", json=ask).status_code == 429
    assert bob.client.post("/api/ask", json=ask).status_code == 200


def test_unsigned_local_requests_share_one_limit_sr04(start_app):
    app = start_app(limits={"rate_limit_per_min": 2})
    local = app.new_client(address=LOCAL)
    assert _statuses(local, 3) == [200, 200, 429]
    assert _statuses(app.new_client(address="::1"), 1) == [429]


def test_a_forwarded_address_is_still_its_own_key_sr04(start_app):
    app = start_app(
        server={"access_code": "twelve-chars-or-more"}, limits={"rate_limit_per_min": 1}
    )
    local = app.new_client(address=LOCAL)
    auth = {"Authorization": "Bearer twelve-chars-or-more"}
    codes = [
        local.post(
            "/api/retrieve", json=QUESTION, headers={**auth, "X-Forwarded-For": ip}
        ).status_code
        for ip in ("203.0.113.1", "203.0.113.2", "203.0.113.1")
    ]
    assert codes == [200, 200, 429]


def test_sign_in_attempts_from_127_0_0_1_stay_limited_sr04(start_app):
    app = start_app(accounts=True, auth={"login_attempts_per_min": 2})
    local = app.new_client(address=LOCAL)
    wrong = {"password": "this is not the password"}
    codes = [
        local.post("/api/auth/login", json={"username": f"u{i}", **wrong}).status_code
        for i in range(4)
    ]
    assert codes == [401, 401, 429, 429]
