"""한국어 형태소 분석으로 키워드 검색용 토큰을 만든다."""

from collections.abc import Sequence

from kiwipiepy import Kiwi

# 뜻을 가진 품사만 남긴다: 명사, 수사, 용언 어간, 어근, 외국어, 숫자, 일련번호.
_KEPT_TAGS = frozenset({"NNG", "NNP", "NR", "VV", "VA", "XR", "SL", "SH", "SN", "W_SERIAL"})


class KiwiTokenizer:
    def __init__(self, user_words: Sequence[str] = ()) -> None:
        """user_words 는 한 단어로 다룰 용어다. 사전에 없어 쪼개지는 말을 넣는다."""
        self._kiwi = Kiwi()
        for word in user_words:
            self._kiwi.add_user_word(word, "NNG")

    def tokenize(self, text: str) -> list[str]:
        """저장할 때와 검색할 때 같은 함수를 써야 토큰이 맞는다. 영문은 소문자로 맞춘다."""
        return [
            token.form.lower() for token in self._kiwi.tokenize(text) if token.tag in _KEPT_TAGS
        ]
