import os
import sys
from pymongo import MongoClient
from datetime import datetime
from app.models.user import UserRole

# --- Add app directory to Python path ---
# This is a bit of a hack to allow this script to import 'app' modules
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
# ----------------------------------------

from app.config import settings
from app.utils.security import SecurityUtils
from app.models.user import UserRole

def seed_admin_user():
    """
    Checks if the admin user from .env exists, and creates/updates it.
    This uses a *synchronous* client because it runs before the main async app.
    """
    print("Attempting to seed admin user...")
    try:
        client = MongoClient(settings.MONGO_URI)
        db = client[settings.MONGO_DB]
        users_collection = db.users
        
        email = settings.SEED_ADMIN_EMAIL.lower()
        
        # Check if user already exists
        existing_user = users_collection.find_one({"email": email})
        
        hashed_password = SecurityUtils.hash_password(settings.SEED_ADMIN_PASSWORD)
        
        admin_user_data = {
            "email": email,
            "password_hash": hashed_password,
            "roles": [UserRole.ADMIN.value, UserRole.OPERATOR.value], # Admin has both roles
            "is_active": True,
            "created_at": datetime.utcnow(),
            "updated_at": datetime.utcnow()
        }
        
        if existing_user:
            # Update existing admin (e.g., if password in .env changed)
            users_collection.update_one(
                {"email": email},
                {"$set": admin_user_data}
            )
            print(f"Admin user '{email}' was updated.")
        else:
            # Create new admin
            users_collection.insert_one(admin_user_data)
            print(f"Admin user '{email}' was successfully seeded.")
            
        client.close()

    except Exception as e:
        print(f"Error while seeding admin: {e}")
        # We don't want to crash the container, so we just log the error
        pass

if __name__ == "__main__":
    seed_admin_user()