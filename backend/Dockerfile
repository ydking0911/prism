# 빌드 컨텍스트는 저장소 루트다 (compose.yaml 참고).
FROM ghcr.io/astral-sh/uv:0.13.12 AS uv

FROM python:3.13.18-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    TZ=Asia/Seoul \
    UV_PROJECT_ENVIRONMENT=/opt/venv \
    UV_LINK_MODE=copy \
    PATH="/opt/venv/bin:$PATH"

COPY --from=uv /uv /usr/local/bin/uv

WORKDIR /app/backend

# 의존성은 잠금 파일 그대로 설치한다. 소스보다 먼저 복사해 캐시를 살린다.
COPY backend/pyproject.toml backend/uv.lock ./
RUN uv sync --frozen --no-install-project

COPY backend/ ./
RUN uv sync --frozen

# 테스트가 코드와 대조하는 파일과 주제 팩
COPY .env.example compose.yaml /app/
COPY docs/api-contract.md docs/db-schema.md /app/docs/
COPY topic_packs/ /app/topic_packs/

RUN useradd --create-home prism && chown -R prism /app
USER prism

EXPOSE 8000
CMD ["sh", "-c", "alembic upgrade head && exec uvicorn prism.interfaces.http:app --host 0.0.0.0 --port 8000"]
