from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class DatabaseSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file="config/.env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    db_user: str | None = None
    db_password: SecretStr | None = None
    db_host: str = "localhost"
    db_port: int = 5432
    db_name: str = "postgres"
    db_echo: bool = False

    @property
    def async_url(self) -> str:
        if self.db_user and self.db_password:
            password = self.db_password.get_secret_value()
            return (
                f"postgresql+asyncpg://{self.db_user}:{password}"
                f"@{self.db_host}:{self.db_port}/{self.db_name}"
            )
        return f"postgresql+asyncpg://{self.db_host}:{self.db_port}/{self.db_name}"
