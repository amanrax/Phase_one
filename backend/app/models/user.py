from pydantic import BaseModel, EmailStr, Field
from typing import List, Optional
from datetime import datetime
import enum

# Define the allowed roles
class UserRole(str, enum.Enum):
    ADMIN = "ADMIN"
    OPERATOR = "OPERATOR"

class UserBase(BaseModel):
    email: EmailStr
    roles: List[UserRole] = Field(default_factory=lambda: [UserRole.OPERATOR])
    is_active: bool = True

class UserCreate(UserBase):
    password: str

class UserOut(UserBase):
    """Model for sending user data to the client (no password)"""
    email: EmailStr # Make email required
    created_at: datetime
    updated_at: Optional[datetime] = None

class UserInDB(UserBase):
    """Model for storing user data in the database (with hashed password)"""
    password_hash: str
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: Optional[datetime] = None

class Token(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str
    user: UserOut