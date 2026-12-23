import pytest

from src.config import load_settings
from tests.conftest import PASSWORD

EMAIL = "ana@example.com"


async def register(client, email=EMAIL, password=PASSWORD):
    return await client.post("/auth/register", json={"email": email, "password": password})


async def login(client, email=EMAIL, password=PASSWORD):
    return await client.post("/auth/token", data={"username": email, "password": password})


async def refresh(client, tokens):
    return await client.post("/auth/refresh", json={"refresh_token": tokens["refresh_token"]})


def bearer(tokens):
    return {"Authorization": f"Bearer {tokens['access_token']}"}


@pytest.fixture
async def tokens(client):
    await register(client)
    return (await login(client)).json()


async def test_register_and_login(client):
    assert (await register(client)).status_code == 201

    response = await login(client)
    assert response.status_code == 200
    tokens = response.json()
    assert set(tokens) == {"access_token", "refresh_token", "token_type"}

    profile = (await client.get("/users/me", headers=bearer(tokens))).json()
    assert profile["email"] == EMAIL
    assert profile["role"] == "user"


async def test_register_rejects_duplicates_and_invalid_passwords(client):
    await register(client)

    assert (await register(client)).status_code == 400
    assert (await register(client, "otra@example.com", "corta")).status_code == 422
    assert (await register(client, "otra@example.com", "ñ" * 40)).status_code == 422


async def test_login_rejects_wrong_password(client, tokens):
    assert (await login(client, password="incorrecta")).status_code == 401
    assert (await login(client, email="nadie@example.com")).status_code == 401


async def test_refresh_returns_a_valid_access_token(client, tokens):
    # Dos pestañas del navegador pueden renovar a la vez con el mismo refresh token.
    for _ in range(2):
        response = await refresh(client, tokens)
        assert response.status_code == 200
        assert (await client.get("/users/me", headers=bearer(response.json()))).status_code == 200


async def test_new_login_closes_the_previous_session(client, tokens):
    new_tokens = (await login(client)).json()

    assert (await client.get("/users/me", headers=bearer(new_tokens))).status_code == 200
    assert (await client.get("/users/me", headers=bearer(tokens))).status_code == 401
    assert (await refresh(client, tokens)).status_code == 401


async def test_access_token_is_not_valid_as_refresh_token(client, tokens):
    response = await refresh(client, {"refresh_token": tokens["access_token"]})
    assert response.status_code == 401


async def test_logout_invalidates_both_tokens(client, tokens):
    assert (await client.post("/auth/logout", headers=bearer(tokens))).status_code == 200

    assert (await client.get("/users/me", headers=bearer(tokens))).status_code == 401
    assert (await refresh(client, tokens)).status_code == 401


async def test_password_change_invalidates_previous_session(client, tokens):
    response = await client.post(
        "/users/me/change-password",
        headers=bearer(tokens),
        json={"old_password": PASSWORD, "new_password": "otra-clave-larga"},
    )
    assert response.status_code == 200
    assert "msg" in response.json()

    assert (await refresh(client, tokens)).status_code == 401
    assert (await client.get("/users/me", headers=bearer(tokens))).status_code == 401
    assert (await client.get("/users/me", headers=bearer(response.json()))).status_code == 200
    assert (await login(client)).status_code == 401
    assert (await login(client, password="otra-clave-larga")).status_code == 200


async def test_login_is_rate_limited(client, tokens):
    codes = [(await login(client, email="nadie@example.com")).status_code for _ in range(11)]

    assert codes[-1] == 429
    assert 429 not in codes[:9]


@pytest.mark.parametrize("secret_key", [None, "corta"])
def test_settings_require_a_long_secret_key(monkeypatch, tmp_path, secret_key):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("DATABASE_URL", "postgresql+asyncpg://usuario:privada@localhost/db")
    if secret_key is None:
        monkeypatch.delenv("SECRET_KEY")
    else:
        monkeypatch.setenv("SECRET_KEY", secret_key)

    with pytest.raises(RuntimeError, match="SECRET_KEY") as error:
        load_settings()
    assert "privada" not in str(error.value)
