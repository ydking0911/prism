import json
import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from prism.interfaces.http import CONTRACT_VERSION, create_app


@pytest.fixture
def client() -> TestClient:
    # with 문 없이 쓰면 lifespan 이 돌지 않아 DB 없이 테스트할 수 있다.
    return TestClient(create_app())


@pytest.fixture(scope="module")
def contract(repo_root: Path) -> str:
    return (repo_root / "docs" / "api-contract.md").read_text(encoding="utf-8")


def _document_version(contract: str) -> str:
    match = re.search(r"^\| 버전 \| v([\d.]+) \|$", contract, re.MULTILINE)
    assert match, "api-contract.md 머리말에 버전이 없다"
    return match.group(1)


def _top_level_fields(contract: str, heading: str) -> set[str]:
    section = contract.split(f"### {heading}\n", 1)[1]
    section = re.split(r"^#{2,3} ", section, maxsplit=1, flags=re.MULTILINE)[0]
    return set(re.findall(r"^\| 1 \| (\w+) \|", section, re.MULTILINE))


def test_health_응답의_필드가_계약_문서와_같다(client: TestClient, contract: str) -> None:
    response = client.get("/api/health")

    assert response.status_code == 200
    assert set(response.json()) == _top_level_fields(contract, "GET /api/health")
    assert response.json()["status"] == "ok"


def test_계약_버전이_문서와_FastAPI와_health에서_같다(client: TestClient, contract: str) -> None:
    document_version = _document_version(contract)

    assert CONTRACT_VERSION == document_version
    assert client.get("/openapi.json").json()["info"]["version"] == document_version
    assert client.get("/api/health").json()["contract_version"] == document_version


def test_Mock_fixture의_계약_버전이_문서와_같다(repo_root: Path, contract: str) -> None:
    fixtures = sorted((repo_root / "topic_packs").glob("*/fixtures/*.json"))
    versions = {
        path.name: content["contract_version"]
        for path in fixtures
        if "contract_version" in (content := json.loads(path.read_text(encoding="utf-8")))
    }

    assert versions, "contract_version 이 들어 있는 fixture 가 없다"
    assert set(versions.values()) == {_document_version(contract)}, versions
