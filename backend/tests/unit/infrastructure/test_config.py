import re
from pathlib import Path

import pytest

from prism.infrastructure.config import Settings, load_settings


def _example_values(repo_root: Path) -> dict[str, str]:
    lines = (repo_root / ".env.example").read_text(encoding="utf-8").splitlines()
    pairs = (line.split("=", 1) for line in lines if line and not line.startswith("#"))
    return {key.strip(): value.strip() for key, value in pairs}


def _compose_keys(repo_root: Path) -> set[str]:
    text = (repo_root / "compose.yaml").read_text(encoding="utf-8")
    return set(re.findall(r"(?<!\$)\$\{([A-Z0-9_]+)", text))


def _setting_keys() -> set[str]:
    return {name.upper() for name in Settings.model_fields}


@pytest.fixture
def example_env(repo_root: Path, monkeypatch: pytest.MonkeyPatch) -> dict[str, str]:
    values = _example_values(repo_root)
    for key in _setting_keys():
        monkeypatch.delenv(key, raising=False)
    for key, value in values.items():
        monkeypatch.setenv(key, value)
    return values


def test_env_example의_키는_설정_클래스와_compose가_읽는_키와_같다(repo_root: Path) -> None:
    assert set(_example_values(repo_root)) == _setting_keys() | _compose_keys(repo_root)


def test_설정_클래스의_키는_모두_compose가_api_컨테이너에_넘긴다(repo_root: Path) -> None:
    compose = (repo_root / "compose.yaml").read_text(encoding="utf-8")
    api_service = compose.split("\n  api:\n", 1)[1].split("\nvolumes:", 1)[0]
    passed = set(re.findall(r"^      ([A-Z0-9_]+):", api_service, re.MULTILINE))

    assert _setting_keys() <= passed


def test_env_example을_그대로_쓰면_설정을_읽는다(example_env: dict[str, str]) -> None:
    settings = load_settings()

    assert settings.postgres_host == example_env["POSTGRES_HOST"]
    assert settings.postgres_port == int(example_env["POSTGRES_PORT"])


def test_키가_없으면_키_이름을_알리고_종료한다(
    example_env: dict[str, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("POSTGRES_HOST")

    with pytest.raises(SystemExit) as exit_info:
        load_settings()

    assert "POSTGRES_HOST" in str(exit_info.value)


@pytest.mark.parametrize(
    ("key", "value"),
    [("POSTGRES_PORT", "오천"), ("POSTGRES_PORT", "0"), ("POSTGRES_PASSWORD", "")],
)
def test_값의_형식이_틀리면_키_이름을_알리고_종료한다(
    example_env: dict[str, str], monkeypatch: pytest.MonkeyPatch, key: str, value: str
) -> None:
    monkeypatch.setenv(key, value)

    with pytest.raises(SystemExit) as exit_info:
        load_settings()

    assert key in str(exit_info.value)


def test_비밀번호는_설정을_출력해도_드러나지_않는다(example_env: dict[str, str]) -> None:
    assert example_env["POSTGRES_PASSWORD"] not in repr(load_settings())
