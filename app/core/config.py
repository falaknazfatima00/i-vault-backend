from pydantic_settings import BaseSettings
from typing import Optional

class Settings(BaseSettings):
    PROJECT_NAME: str = "i-Vault Backend"
    API_V1_STR: str = "/api/v1"
    
    # Security
    SECRET_KEY: str
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 1440
    
    # Database URL override
    DATABASE_URL: Optional[str] = None
    
    # Individual components (Fallbacks)
    MYSQL_USER: str = "postgres"
    MYSQL_PASSWORD: str = "password"
    MYSQL_DATABASE: str = "ivault_db"
    MYSQL_HOST: str = "db"
    
    @property
    def ASYNC_DATABASE_URL(self) -> str:
        if self.DATABASE_URL:
            url = self.DATABASE_URL
            # Handle the postgres:// vs postgresql:// quirk
            if url.startswith("postgres://"):
                url = url.replace("postgres://", "postgresql+asyncpg://", 1)
            elif url.startswith("postgresql://"):
                url = url.replace("postgresql://", "postgresql+asyncpg://", 1)
            
            # Ensure it HAS the asyncpg driver
            if "postgresql+asyncpg://" not in url:
                url = url.replace("postgresql://", "postgresql+asyncpg://", 1)

            # Strip any query parameters like sslmode that confuse asyncpg
            if "?" in url:
                url = url.split("?")[0]
                
            return url
        return f"postgresql+asyncpg://{self.MYSQL_USER}:{self.MYSQL_PASSWORD}@{self.MYSQL_HOST}/{self.MYSQL_DATABASE}"

    model_config = {
        "env_file": ".env",
        "case_sensitive": True,
        "extra": "ignore"
    }

settings = Settings()
