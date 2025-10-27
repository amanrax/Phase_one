from fastapi import APIRouter, Depends, HTTPException, status, Body
from fastapi.security import OAuth2PasswordRequestForm, OAuth2PasswordBearer # <-- Import OAuth2PasswordBearer
from motor.motor_asyncio import AsyncIOMotorDatabase
from app.database import get_database
from app.models.user import UserInDB, UserOut, Token, UserRole
from app.utils.security import SecurityUtils
from datetime import datetime

router = APIRouter()

# --- ADD THIS LINE ---
# This defines the security scheme. The tokenUrl points to our login endpoint.
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login")
# --------------------

@router.post("/login", response_model=Token)
async def login_for_access_token(
    db: AsyncIOMotorDatabase = Depends(get_database),
    form_data: OAuth2PasswordRequestForm = Depends()
):
    # ... rest of the login function remains the same ...
    # 1. Find the user by email (which is the 'username')
    user_doc = await db.users.find_one({"email": form_data.username.lower()})

    if not user_doc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            # Add WWW-Authenticate header for OAuth2 compatibility
            headers={"WWW-Authenticate": "Bearer"},
        )

    user = UserInDB(**user_doc)

    # 2. Verify the password
    if not SecurityUtils.verify_password(form_data.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
             detail="Inactive user"
        )

    # 3. Create tokens
    access_token = SecurityUtils.create_access_token(user.email)
    refresh_token = SecurityUtils.create_refresh_token(user.email)

    # 4. Return tokens and user info (use model_dump for Pydantic V2)
    user_out = UserOut(**user.model_dump())
    return Token(
        access_token=access_token,
        refresh_token=refresh_token,
        token_type="bearer",
        user=user_out
    )

# We will create /refresh and /me endpoints later.