from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="FREECRAWL_", env_file=".env", extra="ignore")

    api_key: str = ""
    redis_url: str = "redis://localhost:6379/0"
    log_level: str = "INFO"
    max_crawl_depth: int = 10
    max_crawl_pages: int = 1000
    default_timeout: int = 30
    playwright_headless: bool = True
    ollama_base_url: str = "http://localhost:11434"
    ollama_default_model: str = "llama3.2"
    extract_max_chars: int = 8000  # truncate markdown before sending to LLM


settings = Settings()
