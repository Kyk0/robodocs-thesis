"""Sign-in, lockout, two-factor login, session cookie and session lifetime over HTTP."""

import pyotp
import pytest
from fixtures.accounts import PASSWORD, TOTP_STEP_S, add_user, signed_in

WRONG = "this is not the password"


def test_a_correct_password_signs_in_and_sets_the_session_cookie_sr12(accounts_app):
    alice = add_user(accounts_app, "alice")
    reply = alice.login()
    assert reply.status_code == 200
    assert reply.json() == {
        "ok": True,
        "two_factor_required": False,
        "pending_token": None,
        "password_change_required": False,
    }
    assert alice.client.get("/api/auth/me").json()["username"] == "alice"


def test_the_session_cookie_is_http_only_strict_and_secure_when_configured_sr12(start_app):
    app = start_app(accounts=True, auth={"cookie_secure": True})
    add_user(app, "alice")
    reply = app.client.post("/api/auth/login", json={"username": "alice", "password": PASSWORD})
    cookie = reply.headers["set-cookie"].lower()
    assert cookie.startswith("rag_session=")
    assert "httponly" in cookie
    assert "samesite=strict" in cookie
    assert "secure" in cookie
    assert "path=/" in cookie


def test_the_cookie_is_not_marked_secure_when_the_setting_is_off_sr12(accounts_app):
    add_user(accounts_app, "alice")
    reply = accounts_app.client.post(
        "/api/auth/login", json={"username": "alice", "password": PASSWORD}
    )
    assert "secure" not in reply.headers["set-cookie"].lower().replace("samesite", "")


def test_a_wrong_password_and_an_unknown_user_get_the_same_answer_sr13(accounts_app):
    add_user(accounts_app, "alice")
    client = accounts_app.client
    wrong = client.post("/api/auth/login", json={"username": "alice", "password": WRONG})
    unknown = client.post("/api/auth/login", json={"username": "nobody", "password": WRONG})
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json()
    assert "set-cookie" not in wrong.headers


def test_an_account_locks_after_too_many_wrong_passwords_even_for_the_right_one_sr13(start_app):
    app = start_app(accounts=True, auth={"max_failed_logins": 3})
    alice = add_user(app, "alice")
    for _ in range(3):
        assert alice.login(WRONG).status_code == 401
    assert alice.login().status_code == 401


def test_a_locked_account_can_sign_in_again_after_the_lockout_ends_sr13(start_app):
    app = start_app(accounts=True, auth={"max_failed_logins": 2, "lockout_seconds": 600})
    alice = add_user(app, "alice")
    for _ in range(2):
        alice.login(WRONG)
    app.clock.advance(601)
    assert alice.login().status_code == 200


def test_a_successful_login_resets_the_failure_count_sr13(start_app):
    app = start_app(accounts=True, auth={"max_failed_logins": 3})
    alice = add_user(app, "alice")
    for _ in range(2):
        alice.login(WRONG)
    assert alice.login().status_code == 200
    for _ in range(2):
        alice.login(WRONG)
    assert alice.login().status_code == 200


def test_sign_in_attempts_from_one_client_are_rate_limited_sr04(start_app):
    app = start_app(accounts=True, auth={"login_attempts_per_min": 3})
    statuses = [
        app.client.post(
            "/api/auth/login", json={"username": f"u{i}", "password": WRONG}
        ).status_code
        for i in range(5)
    ]
    assert statuses == [401, 401, 401, 429, 429]


def test_a_request_without_a_session_is_401_in_accounts_mode(accounts_app):
    assert accounts_app.client.get("/api/auth/me").status_code == 401
    assert accounts_app.client.post("/api/retrieve", json={"question": "spin"}).status_code == 401


def test_a_forged_session_cookie_is_refused_sr12(accounts_app):
    accounts_app.client.cookies.set("rag_session", "not-a-real-token")
    assert accounts_app.client.get("/api/auth/me").status_code == 401


def test_login_needs_the_csrf_header_sr12(accounts_app):
    add_user(accounts_app, "alice")
    bare = accounts_app.new_client(csrf=False)
    reply = bare.post("/api/auth/login", json={"username": "alice", "password": PASSWORD})
    assert reply.status_code == 403


def test_a_session_ends_after_the_idle_timeout_sr12(start_app):
    app = start_app(accounts=True, auth={"session_idle_seconds": 600})
    alice = signed_in(app)
    app.clock.advance(599)
    assert alice.client.get("/api/auth/me").status_code == 200
    app.clock.advance(601)
    assert alice.client.get("/api/auth/me").status_code == 401


def test_activity_keeps_a_session_alive_until_the_absolute_timeout_sr12(start_app):
    app = start_app(
        accounts=True, auth={"session_idle_seconds": 600, "session_absolute_seconds": 1500}
    )
    alice = signed_in(app)
    for _ in range(2):
        app.clock.advance(500)
        assert alice.client.get("/api/auth/me").status_code == 200
    app.clock.advance(500)
    assert alice.client.get("/api/auth/me").status_code == 401


def test_logout_ends_the_session_on_the_server_not_only_the_cookie_sr12(accounts_app):
    alice = signed_in(accounts_app)
    token = alice.client.cookies.get("rag_session")
    assert alice.client.post("/api/auth/logout").status_code == 200
    alice.client.cookies.set("rag_session", token)
    assert alice.client.get("/api/auth/me").status_code == 401


def test_a_password_change_ends_the_other_sessions_but_keeps_this_one(accounts_app):
    first = signed_in(accounts_app)
    second = accounts_app.new_client()
    second.post("/api/auth/login", json={"username": "alice", "password": PASSWORD})
    new = "a different long password"
    reply = first.client.post("/api/auth/password", json={"current": PASSWORD, "new": new})
    assert reply.status_code == 200
    assert first.client.get("/api/auth/me").status_code == 200
    assert second.get("/api/auth/me").status_code == 401
    assert first.login(PASSWORD).status_code == 401
    assert first.login(new).status_code == 200


@pytest.mark.parametrize(
    ("current", "new"),
    [(WRONG, "a different long password"), (PASSWORD, "short"), (PASSWORD, PASSWORD)],
)
def test_a_password_change_with_a_wrong_current_or_weak_new_password_is_refused_sr10(
    accounts_app, current, new
):
    alice = signed_in(accounts_app)
    reply = alice.client.post("/api/auth/password", json={"current": current, "new": new})
    assert reply.status_code in (400, 401, 403)
    assert alice.login().status_code == 200


def test_a_password_of_fewer_than_twelve_characters_is_refused_at_sign_up_sr10(accounts_app):
    reply = accounts_app.client.post(
        "/api/auth/signup", json={"username": "newbie", "password": "elevenchars"}
    )
    assert reply.status_code == 400
    assert "12" in reply.json()["error"]


def enrolled(app):
    alice = signed_in(app)
    alice.turn_on_two_factor()
    return alice


def test_enrolling_needs_a_valid_code_before_two_factor_is_switched_on_sr11(accounts_app):
    alice = signed_in(accounts_app)
    secret = alice.client.post("/api/auth/2fa/enroll").json()["secret"]
    wrong = alice.client.post("/api/auth/2fa/confirm", json={"code": "000000"})
    assert wrong.status_code == 400
    assert alice.client.get("/api/auth/me").json()["totp_enabled"] is False
    accounts_app.clock.advance(TOTP_STEP_S)
    code = pyotp.TOTP(secret).at(accounts_app.clock())
    assert alice.client.post("/api/auth/2fa/confirm", json={"code": code}).status_code == 200
    assert alice.client.get("/api/auth/me").json()["totp_enabled"] is True


def test_the_secret_and_the_recovery_codes_are_never_cached_sr11(accounts_app):
    alice = signed_in(accounts_app)
    enrol = alice.client.post("/api/auth/2fa/enroll")
    assert enrol.headers["cache-control"] == "no-store"
    assert enrol.json()["otpauth_uri"].startswith("otpauth://totp/")


def test_with_two_factor_on_a_password_alone_does_not_sign_in_sr11(accounts_app):
    alice = enrolled(accounts_app)
    fresh = accounts_app.new_client()
    reply = fresh.post("/api/auth/login", json={"username": "alice", "password": PASSWORD})
    assert reply.json()["two_factor_required"] is True
    assert "set-cookie" not in reply.headers
    assert fresh.get("/api/auth/me").status_code == 401
    assert alice.login().status_code == 200


def test_a_wrong_second_factor_code_is_refused_sr11(accounts_app):
    enrolled(accounts_app)
    fresh = accounts_app.new_client()
    pending = fresh.post(
        "/api/auth/login", json={"username": "alice", "password": PASSWORD}
    ).json()["pending_token"]
    reply = fresh.post("/api/auth/2fa", json={"pending_token": pending, "code": "123456"})
    assert reply.status_code == 401
    assert fresh.get("/api/auth/me").status_code == 401


def test_a_code_that_was_used_once_cannot_sign_in_again_sr11(accounts_app):
    alice = enrolled(accounts_app)
    code = alice.code()
    for expected in (200, 401):
        client = accounts_app.new_client()
        pending = client.post(
            "/api/auth/login", json={"username": "alice", "password": PASSWORD}
        ).json()["pending_token"]
        reply = client.post("/api/auth/2fa", json={"pending_token": pending, "code": code})
        assert reply.status_code == expected


def test_a_code_from_the_previous_time_step_is_accepted_sr11(accounts_app):
    alice = enrolled(accounts_app)
    accounts_app.clock.advance(2 * TOTP_STEP_S)
    earlier = pyotp.TOTP(alice.secret).at(accounts_app.clock() - TOTP_STEP_S)
    client = accounts_app.new_client()
    pending = client.post(
        "/api/auth/login", json={"username": "alice", "password": PASSWORD}
    ).json()["pending_token"]
    assert (
        client.post("/api/auth/2fa", json={"pending_token": pending, "code": earlier}).status_code
        == 200
    )


def test_a_pending_login_expires_before_the_code_is_sent_sr11(start_app):
    app = start_app(accounts=True, auth={"pending_seconds": 60})
    alice = enrolled(app)
    client = app.new_client()
    pending = client.post(
        "/api/auth/login", json={"username": "alice", "password": PASSWORD}
    ).json()["pending_token"]
    code = alice.code()
    app.clock.advance(61)
    assert (
        client.post("/api/auth/2fa", json={"pending_token": pending, "code": code}).status_code
        == 401
    )


def test_a_recovery_code_signs_in_once_and_then_stops_working_sr11(accounts_app):
    alice = signed_in(accounts_app)
    recovery = alice.turn_on_two_factor()
    results = []
    for _ in range(2):
        client = accounts_app.new_client()
        pending = client.post(
            "/api/auth/login", json={"username": "alice", "password": PASSWORD}
        ).json()["pending_token"]
        reply = client.post(
            "/api/auth/2fa", json={"pending_token": pending, "recovery_code": recovery[0]}
        )
        results.append(reply.status_code)
    assert results == [200, 401]


def test_new_recovery_codes_replace_the_old_ones_and_need_the_password_sr11(accounts_app):
    alice = signed_in(accounts_app)
    old = alice.turn_on_two_factor()
    refused = alice.client.post("/api/auth/2fa/recovery-codes", json={"password": WRONG})
    assert refused.status_code == 403
    new = alice.client.post("/api/auth/2fa/recovery-codes", json={"password": PASSWORD}).json()
    assert set(new["recovery_codes"]).isdisjoint(old)
    client = accounts_app.new_client()
    pending = client.post(
        "/api/auth/login", json={"username": "alice", "password": PASSWORD}
    ).json()["pending_token"]
    reply = client.post("/api/auth/2fa", json={"pending_token": pending, "recovery_code": old[0]})
    assert reply.status_code == 401


def test_two_factor_can_be_switched_off_by_a_user_with_their_password_sr11(accounts_app):
    alice = enrolled(accounts_app)
    assert alice.client.post("/api/auth/2fa/disable", json={"password": WRONG}).status_code == 403
    reply = alice.client.post("/api/auth/2fa/disable", json={"password": PASSWORD})
    assert reply.status_code == 200
    assert reply.json()["totp_enabled"] is False


def test_the_accounts_endpoints_do_not_exist_in_code_mode(running):
    assert (
        running.client.post("/api/auth/login", json={"username": "a", "password": "b"}).status_code
        == 404
    )
    assert running.client.get("/api/auth/me").status_code == 404
    assert running.client.get("/api/chats").status_code == 404


def test_wrong_passwords_in_the_password_form_lock_after_the_configured_number(start_app):
    app = start_app(accounts=True, auth={"max_failed_logins": 2})
    alice = signed_in(app)
    for _ in range(2):
        alice.client.post("/api/auth/password", json={"current": WRONG, "new": "another long one"})
    assert alice.login().status_code == 401
