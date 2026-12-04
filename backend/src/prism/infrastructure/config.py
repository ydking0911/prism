"""환경 변수를 읽는 유일한 곳. 다른 코드는 Settings 를 인자로 받는다."""

import sys

from pydantic import Field, SecretStr, ValidationError
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """코드가 읽는 환경 변수. 필드 이름의 대문자가 키 이름이고 기본값은 두지 않는다.

    외부 API 키는 비워 둘 수 있다. 비어 있으면 그 기능만 건너뛴다.
    """

    model_config = SettingsConfigDict(frozen=True, extra="ignore")

    postgres_host: str = Field(min_length=1)
    postgres_port: int = Field(gt=0, lt=65536)
    postgres_db: str = Field(min_length=1)
    postgres_user: str = Field(min_length=1)
    postgres_password: SecretStr = Field(min_length=1)
    embedding_api_key: SecretStr
    embedding_model: str = Field(min_length=1)
    llm_api_key: SecretStr
    llm_model: str = Field(min_length=1)


def load_settings() -> Settings:
    """환경 변수를 검증해 돌려준다. 빠지거나 형식이 틀린 키가 있으면 키 이름을 알리고 종료한다."""
    try:
        return Settings()
    except ValidationError as error:
        keys = sorted({str(item["loc"][0]).upper() for item in error.errors()})
        sys.exit(
            f"환경 변수가 없거나 형식이 틀렸습니다: {', '.join(keys)}. "
            ".env.example 을 보고 .env 를 고치세요."
        )
