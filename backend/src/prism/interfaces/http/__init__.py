"""HTTP 진입점. uvicorn 은 이 패키지의 app 을 띄운다."""

from prism.interfaces.http.app import CONTRACT_VERSION, app, create_app

__all__ = ["CONTRACT_VERSION", "app", "create_app"]
