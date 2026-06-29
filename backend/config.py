from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    DEEPSEEK_API_KEY: str
    DEEPSEEK_BASE_URL: str = "https://api.deepseek.com"
    DB_HOST: str = "localhost"
    DB_PORT: int = 5433
    DB_USER: str = "synapse"
    DB_PASSWORD: str = ""
    DB_NAME: str = "second_brain"
    NEO4J_URI: str = "bolt://localhost:7687"
    NEO4J_USER: str = "neo4j"
    NEO4J_PASSWORD: str = ""
    REDIS_URL: str = "redis://localhost:6379/0"
    VAULT_PATH: str = "F:/面试项目/自进化AI知识库/vault"
    CONFIG_PATH: str = "F:/面试项目/自进化AI知识库/config"
    RERANKER_URL: str = "http://localhost:9000"
    AI_CHAT_MODEL: str = "deepseek-chat"
    AI_EMBEDDING_MODEL: str = "deepseek-chat"
    CORS_ORIGINS: list[str] = ["http://localhost:4321", "http://127.0.0.1:4321"]

    @property
    def DATABASE_URL(self) -> str:
        return f"postgresql+asyncpg://{self.DB_USER}:{self.DB_PASSWORD}@{self.DB_HOST}:{self.DB_PORT}/{self.DB_NAME}"

    @property
    def DATABASE_URL_SYNC(self) -> str:
        return f"postgresql+psycopg2://{self.DB_USER}:{self.DB_PASSWORD}@{self.DB_HOST}:{self.DB_PORT}/{self.DB_NAME}"

    class Config:
        env_file = "../.env"
        extra = "ignore"


settings = Settings()
