"""Sign-up approval, admin rules, the audit log and each user's own chats over HTTP."""

import pytest
from fixtures.accounts import PASSWORD, add_user, audit_events, signed_in, signed_in_admin
from fixtures.html import assert_inert
from probes.injections import OBEDIENT_ANSWERS

from robodocs.server.users.events import AuditAction
from robodocs.storage.sql.models import ADMIN

WRONG = "this is not the password"


def user_id(admin, name):
    users = admin.client.get("/api/admin/users", params={"q": name}).json()["users"]
    return next(u["id"] for u in users if u["username"] == name)


def confirm(password=PASSWORD):
    return {"password": password}


def test_a_sign_up_is_a_request_that_cannot_sign_in_until_approved(accounts_app):
    reply = accounts_app.client.post(
        "/api/auth/signup", json={"username": "newbie", "password": PASSWORD, "note": "student"}
    )
    assert reply.status_code == 201
    attempt = accounts_app.client.post(
        "/api/auth/login", json={"username": "newbie", "password": PASSWORD}
    )
    assert attempt.status_code == 401
    assert "approval" in attempt.json()["error"]


def test_an_admin_approves_a_request_and_then_the_user_can_sign_in(accounts_app):
    boss = signed_in_admin(accounts_app)
    accounts_app.client.post("/api/auth/signup", json={"username": "newbie", "password": PASSWORD})
    pending = boss.client.get("/api/admin/users", params={"status": "pending"}).json()
    assert [u["username"] for u in pending["users"]] == ["newbie"]
    assert pending["pending"] == 1
    target = pending["users"][0]["id"]
    reply = boss.client.post(f"/api/admin/users/{target}/approve", json=confirm())
    assert reply.status_code == 200
    assert reply.json()["status"] == "active"
    again = accounts_app.new_client().post(
        "/api/auth/login", json={"username": "newbie", "password": PASSWORD}
    )
    assert again.status_code == 200


def test_a_sign_up_with_a_taken_name_is_a_409_in_any_case(accounts_app):
    add_user(accounts_app, "alice")
    reply = accounts_app.client.post(
        "/api/auth/signup", json={"username": "ALICE", "password": PASSWORD}
    )
    assert reply.status_code == 409


def test_sign_up_can_be_switched_off(start_app):
    app = start_app(accounts=True, auth={"signup": False})
    reply = app.client.post("/api/auth/signup", json={"username": "newbie", "password": PASSWORD})
    assert reply.status_code == 404


def test_an_admin_can_reject_a_request_and_the_name_is_free_again(accounts_app):
    boss = signed_in_admin(accounts_app)
    accounts_app.client.post("/api/auth/signup", json={"username": "newbie", "password": PASSWORD})
    target = user_id(boss, "newbie")
    assert boss.client.post(f"/api/admin/users/{target}/reject", json=confirm()).status_code == 200
    assert boss.client.get(f"/api/admin/users/{target}").status_code == 404


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("GET", "/api/admin/users"),
        ("GET", "/api/admin/audit"),
        ("POST", "/api/admin/users/1/approve"),
        ("POST", "/api/admin/users/1/delete"),
        ("POST", "/api/admin/users/1/password-reset"),
        ("PATCH", "/api/admin/users/1"),
    ],
)
def test_an_ordinary_user_gets_403_on_every_admin_route(accounts_app, method, path):
    alice = signed_in(accounts_app)
    reply = alice.client.request(method, path, json=confirm() if method != "GET" else None)
    assert reply.status_code == 403
    assert reply.json()["error"] == "admins only"


def test_without_a_session_the_admin_routes_are_401(accounts_app):
    assert accounts_app.client.get("/api/admin/users").status_code == 401


def test_an_admin_without_two_factor_is_refused_until_it_is_on(accounts_app):
    admin = signed_in(accounts_app, "boss", ADMIN)
    reply = admin.client.get("/api/admin/users")
    assert reply.status_code == 403
    assert reply.json()["code"] == "two_factor_required"
    admin.turn_on_two_factor()
    assert admin.client.get("/api/admin/users").status_code == 200


def test_an_admin_action_with_the_wrong_password_is_refused_and_changes_nothing(accounts_app):
    boss = signed_in_admin(accounts_app)
    add_user(accounts_app, "alice")
    target = user_id(boss, "alice")
    reply = boss.client.post(f"/api/admin/users/{target}/delete", json=confirm(WRONG))
    assert reply.status_code == 403
    assert reply.json()["code"] == "reauth_failed"
    assert boss.client.get(f"/api/admin/users/{target}").status_code == 200


def test_every_admin_write_needs_the_password_in_its_body(accounts_app):
    boss = signed_in_admin(accounts_app)
    add_user(accounts_app, "alice")
    target = user_id(boss, "alice")
    assert boss.client.post(f"/api/admin/users/{target}/delete", json={}).status_code == 400


def test_an_admin_write_needs_the_csrf_header(accounts_app):
    boss = signed_in_admin(accounts_app)
    add_user(accounts_app, "alice")
    target = user_id(boss, "alice")
    bare = accounts_app.new_client(csrf=False)
    bare.cookies.set("rag_session", boss.client.cookies.get("rag_session"))
    reply = bare.post(f"/api/admin/users/{target}/delete", json=confirm())
    assert reply.status_code == 403
    assert boss.client.get(f"/api/admin/users/{target}").status_code == 200


def test_an_admin_cannot_remove_themselves_or_the_last_admin(accounts_app):
    boss = signed_in_admin(accounts_app)
    me = boss.client.get("/api/auth/me").json()["id"]
    reply = boss.client.post(f"/api/admin/users/{me}/delete", json=confirm())
    assert reply.status_code == 409
    assert reply.json()["code"] in ("self_action", "last_admin")
    assert boss.client.get(f"/api/admin/users/{me}").status_code == 200


def test_created_users_get_a_one_time_password_that_must_be_changed_at_once(accounts_app):
    boss = signed_in_admin(accounts_app)
    reply = boss.client.post("/api/admin/users", json={"username": "carol", **confirm()})
    assert reply.status_code == 201
    assert reply.headers["cache-control"] == "no-store"
    temporary = reply.json()["temporary_password"]
    carol = accounts_app.new_client()
    login = carol.post("/api/auth/login", json={"username": "carol", "password": temporary})
    assert login.json()["password_change_required"] is True
    assert carol.post("/api/retrieve", json={"question": "spin"}).status_code == 403


def test_a_password_reset_ends_the_sessions_of_that_user(accounts_app):
    boss = signed_in_admin(accounts_app)
    alice = signed_in(accounts_app)
    target = user_id(boss, "alice")
    reply = boss.client.post(f"/api/admin/users/{target}/password-reset", json=confirm())
    assert reply.status_code == 200
    assert alice.client.get("/api/auth/me").status_code == 401
    assert alice.login().status_code == 401


def test_disabling_a_user_signs_them_out_and_keeps_them_out(accounts_app):
    boss = signed_in_admin(accounts_app)
    alice = signed_in(accounts_app)
    target = user_id(boss, "alice")
    reply = boss.client.patch(
        f"/api/admin/users/{target}", json={"status": "disabled", **confirm()}
    )
    assert reply.status_code == 200
    assert alice.client.get("/api/auth/me").status_code == 401
    assert alice.login().status_code == 401


def test_audit_log_records_sign_ins_failures_and_admin_actions_sr14(accounts_app):
    boss = signed_in_admin(accounts_app)
    alice = add_user(accounts_app, "alice")
    alice.login(WRONG)
    alice.login()
    target = user_id(boss, "alice")
    boss.client.post(f"/api/admin/users/{target}/delete", json=confirm(WRONG))
    boss.client.post(f"/api/admin/users/{target}/sessions/revoke", json=confirm())
    events = {e for e, _, _ in audit_events(accounts_app)}
    assert {
        AuditAction.LOGIN_OK,
        AuditAction.LOGIN_FAILED,
        AuditAction.TWO_FACTOR_ENABLED,
        AuditAction.REAUTH_FAILED,
        AuditAction.SESSIONS_REVOKED,
    } <= events


def test_audit_entries_name_who_did_what_to_whom_sr14(accounts_app):
    boss = signed_in_admin(accounts_app)
    add_user(accounts_app, "alice")
    target = user_id(boss, "alice")
    boss.client.post(f"/api/admin/users/{target}/sessions/revoke", json=confirm())
    assert (AuditAction.SESSIONS_REVOKED, "boss", "alice") in audit_events(accounts_app)


def test_the_audit_page_is_newest_first_and_holds_no_address_sr14(accounts_app):
    boss = signed_in_admin(accounts_app)
    page = boss.client.get("/api/admin/audit").json()
    assert page["total"] == len(page["entries"]) >= 2
    ids = [e["id"] for e in page["entries"]]
    assert ids == sorted(ids, reverse=True)
    assert all(e["ip"] is None for e in page["entries"])


def test_audit_entries_never_hold_a_password_or_a_code_sr14(accounts_app):
    boss = signed_in_admin(accounts_app)
    alice = add_user(accounts_app, "alice")
    alice.login(WRONG)
    text = boss.client.get("/api/admin/audit").text
    assert WRONG not in text
    assert PASSWORD not in text
    assert boss.secret not in text


def test_a_refused_admin_request_is_audited_as_denied_sr14(accounts_app):
    alice = signed_in(accounts_app)
    alice.client.get("/api/admin/users")
    assert (AuditAction.DENIED, "alice", "alice") in audit_events(accounts_app)


def test_the_audit_log_cannot_be_changed_over_http(accounts_app):
    boss = signed_in_admin(accounts_app)
    for method in ("POST", "PUT", "PATCH", "DELETE"):
        reply = boss.client.request(method, "/api/admin/audit", json={})
        assert reply.status_code in (404, 405)


def test_a_user_sees_only_their_own_chats_sr16(accounts_app):
    alice = signed_in(accounts_app, "alice")
    bob = signed_in(accounts_app, "bob")
    chat = alice.client.post("/api/chats", json={"title": "mine"}).json()["id"]
    assert [c["title"] for c in alice.client.get("/api/chats").json()["chats"]] == ["mine"]
    assert bob.client.get("/api/chats").json()["chats"] == []
    assert bob.client.get(f"/api/chats/{chat}").status_code == 404
    assert bob.client.delete(f"/api/chats/{chat}").status_code == 404
    assert alice.client.get(f"/api/chats/{chat}").status_code == 200


def test_a_question_cannot_be_added_to_another_users_chat_sr16(accounts_app):
    alice = signed_in(accounts_app, "alice")
    bob = signed_in(accounts_app, "bob")
    chat = alice.client.post("/api/chats", json={"title": "mine"}).json()["id"]
    reply = bob.client.post("/api/ask", json={"question": "spin_once", "chat_id": chat})
    assert reply.status_code == 200
    assert "chat_id" not in reply.json() or reply.json()["chat_id"] is None
    assert alice.client.get(f"/api/chats/{chat}").json()["messages"] == []


def test_an_answer_is_saved_in_a_new_chat_with_its_question_and_sources(accounts_app):
    alice = signed_in(accounts_app)
    reply = alice.client.post(
        "/api/ask", json={"question": "rclpy spin_once", "stack": "ROS 2 Jazzy"}
    )
    chat = alice.client.get(f"/api/chats/{reply.json()['chat_id']}").json()
    assert [m["role"] for m in chat["messages"]] == ["user", "assistant"]
    assert chat["messages"][0]["content"] == "rclpy spin_once"
    assert chat["messages"][1]["sources"]


@pytest.mark.parametrize("answer", OBEDIENT_ANSWERS)
def test_a_hostile_answer_is_stored_as_text_and_served_as_safe_html_sr02(accounts_app, answer):
    accounts_app.chat.answer = answer
    alice = signed_in(accounts_app)
    reply = alice.client.post("/api/ask", json={"question": "rclpy spin_once"})
    html = reply.json()["answer_html"]
    saved = alice.client.get(f"/api/chats/{reply.json()['chat_id']}").json()["messages"][1]
    assert_inert(html)
    assert_inert(saved["answer_html"])
    assert saved["content"] == answer
