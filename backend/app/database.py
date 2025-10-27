from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase
from .config import settings

class Database:
    """
    Manages the MongoDB connection and provides a database instance.
    The client is initialized during the FastAPI startup event.
    """
    client: AsyncIOMotorClient = None

db = Database()

async def connect_to_mongo():
    """Connects to MongoDB during FastAPI startup."""
    print("Connecting to MongoDB...")
    db.client = AsyncIOMotorClient(settings.MONGO_URI)
    print("Successfully connected to MongoDB!")

async def close_mongo_connection():
    """Closes the MongoDB connection during FastAPI shutdown."""
    print("Closing MongoDB connection...")
    db.client.close()
    print("MongoDB connection closed.")

def get_database() -> AsyncIOMotorDatabase:
    """
    Returns the database instance.
    Raises an exception if the client is not initialized.
    """
    if db.client is None:
        raise Exception("Database client not initialized. Call connect_to_mongo first.")
    return db.client[settings.MONGO_DB]