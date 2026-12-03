import json
from collections.abc import Callable

import httpx2
import pytest

from prism.infrastructure.embedding import CohereEmbedder, EmbeddingError

_KEY = "test-key-not-real"
_DIMENSIONS = 4

Handler = Callable[[httpx2.Request], httpx2.Response]


def _embedder(handler: Handler) -> CohereEmbedder:
    client = httpx2.AsyncClient(transport=httpx2.MockTransport(handler))
    return CohereEmbedder(client=client, api_key=_KEY, model="embed-test", dimensions=_DIMENSIONS)


def _ok(request: httpx2.Request) -> httpx2.Response:
    texts = json.loads(request.content)["texts"]
    vectors = [[float(len(text))] * _DIMENSIONS for text in texts]
    return httpx2.Response(200, json={"id": "1", "embeddings": {"float": vectors}})


async def test_문서에_적힌_주소와_본문으로_요청한다() -> None:
    seen: list[httpx2.Request] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        seen.append(request)
        return _ok(request)

    embeddings = await _embedder(handler).embed_documents(["가", "나다"])

    request = seen[0]
    assert request.method == "POST"
    assert str(request.url) == "https://api.cohere.com/v2/embed"
    assert request.headers["Authorization"] == f"Bearer {_KEY}"
    assert json.loads(request.content) == {
        "model": "embed-test",
        "input_type": "search_document",
        "texts": ["가", "나다"],
        "embedding_types": ["float"],
        "output_dimension": _DIMENSIONS,
    }
    assert embeddings == [[1.0] * _DIMENSIONS, [2.0] * _DIMENSIONS]


async def test_96개씩_나눠_보내고_순서를_지킨다() -> None:
    sizes: list[int] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        sizes.append(len(json.loads(request.content)["texts"]))
        return _ok(request)

    texts = ["가" * (index % 5 + 1) for index in range(200)]

    embeddings = await _embedder(handler).embed_documents(texts)

    assert sizes == [96, 96, 8]
    assert [embedding[0] for embedding in embeddings] == [float(len(text)) for text in texts]


async def test_원문이_없으면_호출하지_않는다() -> None:
    def handler(request: httpx2.Request) -> httpx2.Response:
        raise AssertionError("호출하면 안 된다")

    assert await _embedder(handler).embed_documents([]) == []


async def test_오류_응답은_상태와_설명을_알리고_키는_드러내지_않는다() -> None:
    def handler(request: httpx2.Request) -> httpx2.Response:
        return httpx2.Response(401, json={"message": "invalid api token"})

    with pytest.raises(EmbeddingError) as error:
        await _embedder(handler).embed_documents(["가"])

    assert "401" in str(error.value)
    assert "invalid api token" in str(error.value)
    assert _KEY not in str(error.value)


async def test_연결_실패도_키를_드러내지_않는다() -> None:
    def handler(request: httpx2.Request) -> httpx2.Response:
        raise httpx2.ConnectError(f"실패 Bearer {_KEY}", request=request)

    with pytest.raises(EmbeddingError) as error:
        await _embedder(handler).embed_documents(["가"])

    assert _KEY not in str(error.value)
    assert error.value.__cause__ is None


@pytest.mark.parametrize(
    "body",
    [
        {"embeddings": {"float": []}},
        {"embeddings": {"float": [[0.0, 0.0]]}},
        {"embeddings": {}},
    ],
)
async def test_개수나_차원이_다른_응답은_거부한다(body: dict[str, object]) -> None:
    def handler(request: httpx2.Request) -> httpx2.Response:
        return httpx2.Response(200, json=body)

    with pytest.raises(EmbeddingError):
        await _embedder(handler).embed_documents(["가"])
