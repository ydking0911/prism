import pytest

from prism.infrastructure.tokenizer import KiwiTokenizer


@pytest.fixture(scope="module")
def tokenizer() -> KiwiTokenizer:
    return KiwiTokenizer(user_words=["롤백"])


def test_명사는_남기고_조사와_어미는_버린다(tokenizer: KiwiTokenizer) -> None:
    tokens = tokenizer.tokenize("롤백 후에는 세션 캐시를 비워 남은 오류 세션을 정리한다.")

    assert {"롤백", "세션", "캐시", "오류", "정리"} <= set(tokens)
    assert not {"를", "을", "에는", "는", "다", "."} & set(tokens)


def test_조사가_달라도_같은_토큰이_나온다(tokenizer: KiwiTokenizer) -> None:
    assert "세션" in tokenizer.tokenize("세션이 끊겼다")
    assert "세션" in tokenizer.tokenize("세션을 정리했다")


def test_영문은_소문자로_맞춘다(tokenizer: KiwiTokenizer) -> None:
    tokens = tokenizer.tokenize("ERROR api-gw SessionValidationError 발생")

    assert "error" in tokens
    assert "sessionvalidationerror" in tokens
    assert all(token == token.lower() for token in tokens)
