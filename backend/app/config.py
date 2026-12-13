from pydantic_settings import BaseSettings
class Settings(BaseSettings):
    DATABASE_URL: str = "sqlite:///./dev.db"
    JWT_SECRET: str = "change-me"
    JWT_EXPIRE_MIN: int = 30
    ADMIN_EMAIL: str = "admin@banksphere.test"
    S3_BUCKET: str = ""
    S3_ENDPOINT: str = ""
    CORS_ORIGINS: str = "http://localhost:5173"
settings = Settings()
