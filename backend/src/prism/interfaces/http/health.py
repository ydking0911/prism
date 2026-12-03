from typing import Literal

from fastapi import APIRouter, Request
from pydantic import BaseModel

router = APIRouter()


class HealthResponse(BaseModel):
    status: Literal["ok"]
    contract_version: str


@router.get("/health", response_model=HealthResponse)
async def get_health(request: Request) -> HealthResponse:
    return HealthResponse(status="ok", contract_version=request.app.version)
