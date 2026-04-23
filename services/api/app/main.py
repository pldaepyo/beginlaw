"""BeginLaw API — Phase 1-A 부트스트랩 스캐폴드.

실제 MCP 호출/LLM 파이프라인은 Phase 1-B 에서 구현.
현재는 health-check 및 MCP 서버 연결성 진단만 제공.
"""

from __future__ import annotations

import os

import httpx
from fastapi import FastAPI
from pydantic import BaseModel

MCP_URL = os.environ.get("MCP_URL", "http://beginlaw-mcp:3040/mcp")
MCP_BASE = MCP_URL.rsplit("/mcp", 1)[0] or "http://beginlaw-mcp:3040"

app = FastAPI(title="BeginLaw API", version="0.1.0")


class HealthResponse(BaseModel):
    status: str
    service: str = "beginlaw-api"
    version: str = "0.1.0"


class MCPStatus(BaseModel):
    mcp_reachable: bool
    mcp_base: str
    detail: str | None = None


@app.get("/health", response_model=HealthResponse)
async def health() -> HealthResponse:
    return HealthResponse(status="ok")


@app.get("/mcp-status", response_model=MCPStatus)
async def mcp_status() -> MCPStatus:
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            r = await client.get(f"{MCP_BASE}/health")
        return MCPStatus(
            mcp_reachable=r.status_code == 200,
            mcp_base=MCP_BASE,
            detail=None if r.status_code == 200 else f"HTTP {r.status_code}",
        )
    except Exception as exc:  # network failure, DNS failure, etc.
        return MCPStatus(mcp_reachable=False, mcp_base=MCP_BASE, detail=str(exc))
