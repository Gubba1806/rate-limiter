from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    REDIS_URL: str = "redis://localhost:6379"
    
    # Rate Limit Defaults
    DEFAULT_RATE: float = 1.0
    DEFAULT_CAPACITY: float = 5.0
    
    # Circuit Breaker Config
    FAIL_OPEN_ON_REDIS_ERROR: bool = True

    class Config:
        env_file = ".env"

settings = Settings()
