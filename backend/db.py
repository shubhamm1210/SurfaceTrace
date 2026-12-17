from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL, create_engine
from sqlalchemy.orm import Session


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file="../.env", extra="ignore")
    postgres_user: str
    postgres_password: str
    postgres_host: str
    postgres_db: str
    postgres_port: int = 5432
    frontend_origins: list[str] = []


config = Settings()
url = URL.create("postgresql+psycopg", config.postgres_user, config.postgres_password,
                 config.postgres_host, config.postgres_port, config.postgres_db)
engine = create_engine(url, pool_pre_ping=True, pool_timeout=3,
                       connect_args={"connect_timeout": 3, "options": "-c timezone=UTC"})


def session():
    with Session(engine) as db:
        yield db
