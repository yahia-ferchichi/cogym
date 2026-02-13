from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    llm_model: str = "ollama/llama3.1"
    llm_api_base: str = "http://localhost:11434"
    llm_api_key: str = ""
    database_url: str = "sqlite:///./cogym.db"

    model_config = {"env_file": ".env"}


settings = Settings()
