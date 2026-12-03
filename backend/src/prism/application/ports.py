"""유스케이스가 바깥 기능을 쓸 때 받는 포트. 구현은 infrastructure 에 있다."""

from typing import Protocol


class Tokenizer(Protocol):
    def tokenize(self, text: str) -> list[str]:
        """키워드 검색에 쓸 토큰을 돌려준다."""
        ...


class Embedder(Protocol):
    async def embed_documents(self, texts: list[str]) -> list[list[float]]:
        """저장할 원문의 임베딩을 입력 순서대로 돌려준다."""
        ...
