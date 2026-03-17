import main as main_module
from fastapi.testclient import TestClient
from main import app
from features.multiclient import clear_users

client = TestClient(app)


def test_health_check():
    clear_users()
    resp = client.get("/")
    assert resp.status_code == 200
    assert resp.json()["status"] == "online"


def test_register_and_login():
    clear_users()
    # Register a new user
    data = {
        "username": "testuser",
        "password": "testpass1",
        "client_id": 1,
        "role": "agent",
    }
    r = client.post("/register", json=data)
    # If user exists, reset password to known value
    if r.status_code == 400:
        client.post(
            "/reset-password",
            json={"username": "testuser", "new_password": "testpass1"},
        )
    # Login
    r = client.post("/login", json={"username": "testuser", "password": "testpass1"})
    assert r.status_code == 200
    assert "session_id" in r.cookies
    # After login, manually set session for test client
    session_id = r.cookies.get("session_id")
    if session_id:
        main_module.sessions[session_id] = {
            "username": "testuser",
            "client_id": 1,
            "role": "agent",
        }
    clear_users()
    # Register a new user
    data = {
        "username": "testuser",
        "password": "testpass1",
        "client_id": 1,
        "role": "agent",
    }
    r = client.post("/register", json=data)
    # If user exists, reset password to known value
    if r.status_code == 400:
        client.post(
            "/reset-password",
            json={"username": "testuser", "new_password": "testpass1"},
        )
    # Login
    r = client.post("/login", json={"username": "testuser", "password": "testpass1"})
    assert r.status_code == 200
    assert "session_id" in r.cookies


def test_password_reset():
    clear_users()
    # Ensure user exists and is agent
    reg_data = {
        "username": "testuser",
        "password": "testpass1",
        "client_id": 1,
        "role": "agent",
    }
    r = client.post("/register", json=reg_data)
    if r.status_code == 400:
        client.post(
            "/reset-password",
            json={"username": "testuser", "new_password": "testpass1"},
        )
    data = {"username": "testuser", "new_password": "newpass1"}
    r = client.post("/reset-password", json=data)
    assert r.status_code == 200 or r.status_code == 400
    # Login with new password
    r_login = client.post(
        "/login", json={"username": "testuser", "password": "newpass1"}
    )
    assert r_login.status_code == 200
    # After login, manually set session for test client
    session_id = r_login.cookies.get("session_id")
    if session_id:
        main_module.sessions[session_id] = {
            "username": "testuser",
            "client_id": 1,
            "role": "agent",
        }
    clear_users()
    # Ensure user exists and is agent
    reg_data = {
        "username": "testuser",
        "password": "testpass1",
        "client_id": 1,
        "role": "agent",
    }
    r = client.post("/register", json=reg_data)
    if r.status_code == 400:
        client.post(
            "/reset-password",
            json={"username": "testuser", "new_password": "testpass1"},
        )
    data = {"username": "testuser", "new_password": "newpass1"}
    r = client.post("/reset-password", json=data)
    assert r.status_code == 200 or r.status_code == 400
    # Login with new password
    r = client.post("/login", json={"username": "testuser", "password": "newpass1"})
    assert r.status_code == 200


def test_dashboard_access():
    clear_users()
    # Ensure user exists and password is correct
    reg_data = {
        "username": "testuser",
        "password": "testpass1",
        "client_id": 1,
        "role": "agent",
    }
    r = client.post("/register", json=reg_data)
    if r.status_code == 400:
        client.post(
            "/reset-password",
            json={"username": "testuser", "new_password": "testpass1"},
        )
    # Reset password to known value for dashboard test
    client.post(
        "/reset-password", json={"username": "testuser", "new_password": "testpass1"}
    )
    # Login first
    r = client.post("/login", json={"username": "testuser", "password": "testpass1"})
    cookies = r.cookies
    # After login, manually set session for test client
    session_id = r.cookies.get("session_id")
    if session_id:
        main_module.sessions[session_id] = {
            "username": "testuser",
            "client_id": 1,
            "role": "agent",
        }
    r = client.get("/dashboard", cookies=cookies)
    assert r.status_code == 200
    # Optionally check for dashboard content if template is available
    clear_users()
    # Ensure user exists and password is correct
    reg_data = {
        "username": "testuser",
        "password": "testpass1",
        "client_id": 1,
        "role": "agent",
    }
    r = client.post("/register", json=reg_data)
    if r.status_code == 400:
        client.post(
            "/reset-password",
            json={"username": "testuser", "new_password": "testpass1"},
        )
    # Reset password to known value for dashboard test
    client.post(
        "/reset-password", json={"username": "testuser", "new_password": "testpass1"}
    )
    # Login first
    r = client.post("/login", json={"username": "testuser", "password": "testpass1"})
    cookies = r.cookies
    r = client.get("/dashboard", cookies=cookies)
    assert r.status_code == 200
    # Optionally check for dashboard content if template is available


def test_register_invalid_username():
    clear_users()
    data = {
        "username": "ab",
        "password": "testpass1",
        "client_id": 1,
        "role": "agent",
    }
    r = client.post("/register", json=data)
    assert r.status_code == 400


def test_register_invalid_password():
    clear_users()
    data = {
        "username": "testuser",
        "password": "short",
        "client_id": 1,
        "role": "agent",
    }
    r = client.post("/register", json=data)
    assert r.status_code == 400


def test_login_invalid_credentials():
    clear_users()
    data = {
        "username": "testuser",
        "password": "testpass1",
        "client_id": 1,
        "role": "agent",
    }
    client.post("/register", json=data)
    r = client.post("/login", json={"username": "testuser", "password": "wrongpass"})
    assert r.status_code == 401


def test_password_reset_invalid_user():
    clear_users()
    r = client.post(
        "/reset-password", json={"username": "nouser", "new_password": "testpass1"}
    )
    assert r.status_code == 400
