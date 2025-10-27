import pytest
import pytest_asyncio # Import the specific decorator
import asyncio
from httpx import AsyncClient
from typing import AsyncGenerator # Use AsyncGenerator for typing

from app.main import app # Import your FastAPI app instance
from app.config import settings
from app.database import connect_to_mongo, close_mongo_connection # Import DB lifecycle functions

# Override database for testing (if needed, but for now we use the main one)

@pytest.fixture(scope="session")
def event_loop():
    """Create an instance of the default event loop for the session."""
    # Use asyncio.new_event_loop() for session scope if policy allows
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        loop = asyncio.new_event_loop()
    yield loop
    loop.close()

# Use pytest_asyncio.fixture for async fixtures
@pytest_asyncio.fixture(scope="session")
async def test_client() -> AsyncGenerator[AsyncClient, None]:
    """
    Creates an async test client that talks to your FastAPI app.
    Handles the app's lifespan events (startup/shutdown).
    Yields the client instance.
    """
    # Connect to DB before creating client
    await connect_to_mongo()
    async with AsyncClient(app=app, base_url="http://test") as client:
        yield client # Yield the client itself
    # Close DB connection after tests are done
    await close_mongo_connection()


@pytest_asyncio.fixture(scope="session")
async def auth_client(test_client: AsyncClient) -> AsyncClient:
    """
    Provides an authenticated test client by logging in the seed admin user.
    Depends on the properly yielded test_client.
    Returns the client instance, now authenticated.
    """
    login_data = {
        "username": settings.SEED_ADMIN_EMAIL,
        "password": settings.SEED_ADMIN_PASSWORD
    }
    # Use the yielded test_client here
    response = await test_client.post("/api/auth/login", data=login_data)

    if response.status_code != 200:
        # Provide more details on failure
        raise Exception(
            f"Failed to log in test client. Status: {response.status_code}, Response: {response.text}"
        )

    token = response.json()["access_token"]
    # Add auth header directly to the client instance for subsequent requests
    test_client.headers["Authorization"] = f"Bearer {token}"
    return test_client # Return the client instance