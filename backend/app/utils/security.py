from datetime import datetime, timedelta
from jose import jwt, JWTError
from passlib.context import CryptContext
from pydantic import EmailStr
from app.config import settings

# 1. Password Hashing Setup
# We use bcrypt as the hashing algorithm
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

class SecurityUtils:
    @staticmethod
    def hash_password(password: str) -> str:
        """Hashes a plain-text password."""
        # Note: Passlib handles the salt automatically
        return pwd_context.hash(password)

    @staticmethod
    def verify_password(plain_password: str, hashed_password: str) -> bool:
        """Verifies a plain-text password against a hash."""
        return pwd_context.verify(plain_password, hashed_password)

    # 2. JWT Token Creation
    @staticmethod
    def create_token(subject: str | EmailStr, expires_delta: timedelta, token_type: str) -> str:
        """
        Creates a new JWT token (Access or Refresh).
        """
        expire = datetime.utcnow() + expires_delta
        to_encode = {
            "exp": expire,
            "sub": str(subject),
            "type": token_type  # We'll use this to distinguish 'access' from 'refresh'
        }
        encoded_jwt = jwt.encode(
            to_encode, settings.JWT_SECRET, algorithm=settings.JWT_ALGORITHM
        )
        return encoded_jwt

    @staticmethod
    def create_access_token(subject: str | EmailStr) -> str:
        """Helper to create a short-lived access token."""
        expires_delta = timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
        return SecurityUtils.create_token(subject, expires_delta, token_type="access")

    @staticmethod
    def create_refresh_token(subject: str | EmailStr) -> str:
        """Helper to create a long-lived refresh token."""
        expires_delta = timedelta(minutes=settings.REFRESH_TOKEN_EXPIRE_MINUTES)
        return SecurityUtils.create_token(subject, expires_delta, token_type="refresh")

    # 3. JWT Token Decoding
    @staticmethod
    def decode_token(token: str) -> dict | None:
        """
        Decodes a JWT token.
        Returns the payload if valid, None otherwise.
        """
        try:
            payload = jwt.decode(
                token, settings.JWT_SECRET, algorithms=[settings.JWT_ALGORITHM]
            )
            return payload
        except JWTError:
            return None