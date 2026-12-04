"""Cohere Embed API (v2) 어댑터. https://docs.cohere.com/reference/embed"""

import httpx2

_URL = "https://api.cohere.com/v2/embed"
# 한 번에 보낼 수 있는 texts 개수의 상한
_BATCH_SIZE = 96


class EmbeddingError(Exception):
    """임베딩 호출 실패. 메시지에 API 키를 넣지 않는다."""


class CohereEmbedder:
    def __init__(
        self, *, client: httpx2.AsyncClient, api_key: str, model: str, dimensions: int
    ) -> None:
        self._client = client
        self._api_key = api_key
        self._model = model
        self._dimensions = dimensions

    async def embed_documents(self, texts: list[str]) -> list[list[float]]:
        embeddings: list[list[float]] = []
        for start in range(0, len(texts), _BATCH_SIZE):
            embeddings.extend(await self._embed(texts[start : start + _BATCH_SIZE]))
        return embeddings

    async def _embed(self, texts: list[str]) -> list[list[float]]:
        try:
            response = await self._client.post(
                _URL,
                headers={"Authorization": f"Bearer {self._api_key}"},
                json={
                    "model": self._model,
                    "input_type": "search_document",
                    "texts": texts,
                    "embedding_types": ["float"],
                    "output_dimension": self._dimensions,
                },
            )
        except httpx2.HTTPError as error:
            raise EmbeddingError(f"Cohere에 연결하지 못했다: {type(error).__name__}") from None

        if response.status_code != 200:
            raise EmbeddingError(
                f"Cohere가 {response.status_code}로 응답했다: {_error_message(response)}"
            )

        try:
            embeddings = response.json()["embeddings"]["float"]
        except (ValueError, KeyError, TypeError):
            raise EmbeddingError("Cohere 응답에 embeddings.float 이 없다") from None
        if len(embeddings) != len(texts):
            raise EmbeddingError(f"임베딩 {len(embeddings)}개가 왔다. 보낸 원문은 {len(texts)}개다")
        if any(len(embedding) != self._dimensions for embedding in embeddings):
            raise EmbeddingError(f"임베딩 차원이 {self._dimensions}이 아니다")
        return embeddings


def _error_message(response: httpx2.Response) -> str:
    try:
        message = response.json().get("message")
    except (ValueError, AttributeError):
        message = None
    return str(message) if message else "설명 없음"
