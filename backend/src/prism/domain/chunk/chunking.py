from dataclasses import replace

from prism.domain.chunk.source_record import SourceRecord


def split_record(record: SourceRecord, max_chars: int) -> list[SourceRecord]:
    """원문이 max_chars 를 넘으면 줄 경계에서 나눈다.

    나눈 조각의 source_ref 는 원래 값 뒤에 ~1, ~2 를 붙인다. 넘지 않으면 그대로 돌려준다.
    빈 줄과 줄 끝 공백은 버리고 들여쓰기는 남긴다.
    """
    if max_chars <= 0:
        raise ValueError("max_chars 는 1 이상이어야 한다")
    if len(record.content) <= max_chars:
        return [record]

    pieces = _pack(_units(record.content, max_chars), max_chars)
    if len(pieces) == 1:
        return [replace(record, content=pieces[0])]
    return [
        replace(record, source_ref=f"{record.source_ref}~{number}", content=piece)
        for number, piece in enumerate(pieces, start=1)
    ]


def _units(content: str, max_chars: int) -> list[str]:
    """빈 줄을 뺀 줄 목록. 한 줄이 max_chars 를 넘으면 그 줄만 길이로 자른다."""
    units: list[str] = []
    for line in content.splitlines():
        line = line.rstrip()
        units.extend(line[start : start + max_chars] for start in range(0, len(line), max_chars))
    return units


def _pack(units: list[str], max_chars: int) -> list[str]:
    pieces: list[str] = []
    current = ""
    for unit in units:
        joined = f"{current}\n{unit}" if current else unit
        if len(joined) <= max_chars:
            current = joined
        else:
            pieces.append(current)
            current = unit
    if current:
        pieces.append(current)
    return pieces
