from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    DATABASE_URL: str = "sqlite:///./survey.db"
    REDIS_URL: str = "redis://localhost:6379/0"
    ANTHROPIC_API_KEY: str = ""
    UPLOAD_DIR: str = "./uploads"
    OUTPUT_DIR: str = "./outputs"
    # หน้า PDF ที่มีลายมือ (0-indexed) — ปรับตาม survey จริง
    HANDWRITTEN_PAGE: int = 0
    HANDWRITTEN_QUESTIONS: list[str] = ["suggestion", "problem"]
    # DPI สำหรับ render PDF เป็น image
    RENDER_DPI: int = 300

    class Config:
        env_file = ".env"


settings = Settings()
