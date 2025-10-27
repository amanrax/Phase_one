from fastapi import Depends, HTTPException, status, Header
from typing import List, Optional
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.database import get_database
from app.utils.security import SecurityUtils
from app.models.user import UserInDB, UserRole
from app.routes.auth import oauth2_scheme # <-- Import the scheme

async def get_current_user(
    db: AsyncIOMotorDatabase = Depends(get_database),
    # --- MODIFY THIS LINE ---
    token: str = Depends(oauth2_scheme) # Depend on the OAuth2 scheme
    # ------------------------
) -> UserInDB:
    """
    Dependency to get the current authenticated user from the token provided
    via the OAuth2PasswordBearer scheme.
    Decodes the JWT token and fetches the user document from the database.
    Raises HTTPException if the token is invalid, expired, or the user is not found.
    """
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    # ... (rest of the exceptions remain the same) ...
    not_found_exception = HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail="User not found"
    )
    inactive_exception = HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail="Inactive user"
    )

    # --- REMOVE HEADER READING LOGIC ---
    # No longer need to manually parse the header
    # if authorization is None: ...
    # try: ... except ValueError: ...
    # --- END REMOVAL ---

    payload = SecurityUtils.decode_token(token)
    if payload is None:
        raise credentials_exception

    email: Optional[str] = payload.get("sub")
    token_type: Optional[str] = payload.get("type")

    if email is None or token_type != "access":
        raise credentials_exception

    user_doc = await db.users.find_one({"email": email})
    if user_doc is None:
        raise not_found_exception

    # Directly create UserInDB to handle potential type issues during load
    try:
        user = UserInDB(**user_doc)
    except Exception as e: # Catch potential Pydantic validation errors on load
        print(f"Error creating UserInDB from DB doc: {e}") # Log error for debugging
        raise HTTPException(status_code=500, detail="Internal server error processing user data.")


    if not user.is_active:
        raise inactive_exception

    return user


def require_role(allowed_roles: List[UserRole]):
    """
    Dependency factory that returns a dependency function to check user roles.
    Ensures the current user has at least one of the allowed roles.
    More robust comparison.
    """
    # Convert allowed roles (enums) to a set of strings ONCE when the dependency is created
    allowed_roles_str_set = set(role.value for role in allowed_roles)

    async def role_checker(current_user: UserInDB = Depends(get_current_user)):
        # Convert user's roles (could be strings or enums from DB) to a set of strings
        # Handle potential None or non-list roles field gracefully
        user_roles_list = getattr(current_user, 'roles', [])
        if user_roles_list is None:
             user_roles_list = []
        user_roles_str_set = set(str(role) for role in user_roles_list)

        # Check for intersection
        if not user_roles_str_set.intersection(allowed_roles_str_set):
            # Log for debugging
            print(f"Role Check Failed: User Roles={user_roles_str_set}, Required Roles={allowed_roles_str_set}")
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                # Use the original enum values for the error message for clarity
                detail=f"Access denied. Required roles: {[role.value for role in allowed_roles]}",
            )
        # Log success for debugging
        print(f"Role Check Succeeded: User Roles={user_roles_str_set}, Required Roles={allowed_roles_str_set}")
        return current_user # Return the user object if authorized

    return role_checker