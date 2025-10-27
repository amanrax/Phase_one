import pytest
from httpx import AsyncClient
from app.config import settings # To access seed credentials

# Mark all tests in this file as async
pytestmark = pytest.mark.asyncio

async def test_login_success(test_client: AsyncClient):
    """
    ✅ Test successful login with correct credentials.
    """
    login_data = {
        "username": settings.SEED_ADMIN_EMAIL,
        "password": settings.SEED_ADMIN_PASSWORD
    }
    response = await test_client.post("/api/auth/login", data=login_data)

    assert response.status_code == 200
    data = response.json()
    assert "access_token" in data
    assert "refresh_token" in data
    assert data["token_type"] == "bearer"
    assert data["user"]["email"] == settings.SEED_ADMIN_EMAIL.lower()


async def test_login_wrong_password(test_client: AsyncClient):
    """
    🚫 Test login failure with incorrect password.
    """
    login_data = {
        "username": settings.SEED_ADMIN_EMAIL,
        "password": "wrongpassword"
    }
    response = await test_client.post("/api/auth/login", data=login_data)

    assert response.status_code == 401 # Unauthorized
    assert "Incorrect email or password" in response.text


async def test_login_wrong_email(test_client: AsyncClient):
    """
    🚫 Test login failure with non-existent email.
    """
    login_data = {
        "username": "nosuchuser@example.com",
        "password": settings.SEED_ADMIN_PASSWORD
    }
    response = await test_client.post("/api/auth/login", data=login_data)

    assert response.status_code == 401 # Unauthorized
    assert "Incorrect email or password" in response.text