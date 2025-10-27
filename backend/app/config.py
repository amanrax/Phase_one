import os
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    # This points to the .env file in the 'backend' folder
    model_config = SettingsConfigDict(
        env_file=os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), 'backend', '.env'),
        env_file_encoding='utf-8',
        extra='ignore'
    )
    
    # MongoDB
    MONGO_URI: str
    MONGO_DB: str

    # Redis (for Celery)
    REDIS_URL: str

    # JWT Authentication
    JWT_SECRET: str
    JWT_ALGORITHM: str
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_MINUTES: int = 10080 # 7 days

    # Initial Admin User
    SEED_ADMIN_EMAIL: str
    SEED_ADMIN_PASSWORD: str

# Create a single, globally accessible settings instance
settings = Settings()