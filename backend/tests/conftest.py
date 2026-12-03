from pathlib import Path

import pytest

# 이미지 안에서는 /app, 호스트에서는 저장소 루트다.
_REPO_ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="session")
def repo_root() -> Path:
    return _REPO_ROOT


@pytest.fixture(scope="session")
def backend_root() -> Path:
    return _REPO_ROOT / "backend"
