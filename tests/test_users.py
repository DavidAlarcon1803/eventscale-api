from sqlalchemy import select

from src.create_admin import create_admin, email_address, promote
from src.models import User, UserRole


async def test_update_own_profile(client, buyer):
    _, headers = buyer
    response = await client.patch("/users/me", headers=headers, json={"full_name": "Ana Ruiz"})

    assert response.status_code == 200
    assert response.json()["full_name"] == "Ana Ruiz"
    assert "hashed_password" not in response.json()


async def test_admin_routes_reject_regular_users(client, buyer, ticket):
    user, headers = buyer
    requests = [
        ("GET", "/users/", None),
        ("PATCH", f"/users/{user.id}/admin-update", {"role": "admin"}),
        ("POST", "/events/create", {}),
        ("POST", f"/admin/tickets/{ticket.id}/release", None),
    ]
    for method, url, body in requests:
        assert (await client.request(method, url, json=body)).status_code == 401
        assert (await client.request(method, url, json=body, headers=headers)).status_code == 403


async def test_list_and_search_users(client, admin, buyer):
    _, headers = admin

    assert len((await client.get("/users/", headers=headers)).json()) == 2
    found = (await client.get("/users/", headers=headers, params={"search": "ANA@"})).json()
    assert [user["email"] for user in found] == ["ana@example.com"]
    response = await client.get("/users/", headers=headers, params={"limit": 1000})
    assert response.status_code == 422


async def test_deactivated_user_loses_access(client, admin, buyer):
    _, admin_headers = admin
    user, user_headers = buyer
    url = f"/users/{user.id}/admin-update"

    response = await client.patch(url, headers=admin_headers, json={"is_active": False})
    assert response.json()["is_active"] is False
    assert (await client.get("/users/me", headers=user_headers)).status_code == 401


async def test_admin_cannot_lock_themselves_out(client, admin):
    user, headers = admin
    for changes in ({"role": "user"}, {"is_active": False}):
        response = await client.patch(
            f"/users/{user.id}/admin-update", headers=headers, json=changes
        )
        assert response.status_code == 400


async def test_create_admin_command(db, buyer):
    await create_admin("nuevo@example.com", "una-clave-larga")
    assert await promote(email_address("ana@EXAMPLE.com"))
    assert not await promote("nadie@example.com")

    admins = await db.scalars(select(User.email).where(User.role == UserRole.ADMIN))
    assert set(admins) == {"nuevo@example.com", "ana@example.com"}
