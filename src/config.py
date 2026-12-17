from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "Admissions Document Extractor"
    environment: str = "development"
    debug: bool = True
    swagger_enable: bool = True
    cors_allowed_origins: str = ""

    # Database
    db_host: str = "localhost"
    db_port: int = 5432
    db_user: str = "postgres"
    db_pass: str = "postgres"
    db_name: str = "postgres"
    database_url: str | None = None

    @property
    def sync_database_url(self) -> str:
        if self.database_url:
            return self.database_url.replace("postgresql+asyncpg://", "postgresql://")
        return f"postgresql://{self.db_user}:{self.db_pass}@{self.db_host}:{self.db_port}/{self.db_name}"

    @property
    def async_database_url(self) -> str:
        if self.database_url:
            return self.database_url
        return f"postgresql+asyncpg://{self.db_user}:{self.db_pass}@{self.db_host}:{self.db_port}/{self.db_name}"

    # Redis / arq (leave unset/empty to run tasks in-process in the background)
    redis_host: str | None = None
    redis_port: int = 6379

    # Storage
    storage_provider: str = "local"  # "local" or "s3"
    storage_local_dir: str = "./storage_uploads"
    s3_bucket_name: str = "admissions-dossiers"
    s3_access_key: str = "test"
    s3_secret_key: str = "test"
    s3_service_url: str | None = "http://localhost:8333"
    s3_public_url: str | None = None
    s3_region: str = "us-east-1"

    # AI Provider
    ai_provider: str = "stub"  # "stub" or "litellm"
    ai_api_key: str | None = None
    ai_model_name: str = "gemini/gemini-3.1-flash-lite"
    ai_api_base: str | None = None

    # JWT Security
    jwt_key: str = "super_secret_dev_key_change_in_production_12345!"
    jwt_issuer: str = "AdmissionsService"
    jwt_audience: str = "AdmissionsClients"
    jwt_algorithm: str = "HS256"
    auth_api_key: str | None = None

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()
