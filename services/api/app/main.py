"""BeginLaw API — Phase 1-C.1 /search 통합 엔드포인트.

/api/search 는 korean-law-mcp 의 search_law + search_decisions(precedent) 를
병렬 호출해 법령·판례 통합 결과를 반환한다. ANTHROPIC_API_KEY 불필요.
"""

from __future__ import annotations

import asyncio
import os
from typing import List, Literal

import httpx
from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, Field

from .mcp_client import MCPError, call_tool
from .search_parsers import (
    SearchHit,
    is_not_found,
    parse_search_law,
    parse_search_precedents,
)

MCP_URL = os.environ.get("MCP_URL", "http://beginlaw-mcp:3040/mcp")
MCP_BASE = MCP_URL.rsplit("/mcp", 1)[0] or "http://beginlaw-mcp:3040"

app = FastAPI(title="BeginLaw API", version="0.2.0")


class HealthResponse(BaseModel):
    status: str
    service: str = "beginlaw-api"
    version: str = "0.2.0"


class MCPStatus(BaseModel):
    mcp_reachable: bool
    mcp_base: str
    detail: str | None = None


class SearchResultItem(BaseModel):
    type: Literal["law", "decision", "ordinance", "interpretation"] = Field(
        description="결과 유형"
    )
    title: str
    date: str = ""
    summary: str = ""
    sourceUrl: str = ""
    id: str = ""


class SearchError(BaseModel):
    scope: Literal["law", "decision"]
    message: str


class SearchResponse(BaseModel):
    query: str
    count: int
    results: List[SearchResultItem]
    errors: List[SearchError] = Field(default_factory=list)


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
    except Exception as exc:  # noqa: BLE001
        return MCPStatus(mcp_reachable=False, mcp_base=MCP_BASE, detail=str(exc))


async def _run_search_law(client: httpx.AsyncClient, query: str, limit: int) -> tuple[list[SearchHit], SearchError | None]:
    try:
        text = await call_tool("search_law", {"query": query, "display": limit}, client=client)
    except MCPError as exc:
        # MCP 는 '검색 결과 없음' 을 isError=true + [NOT_FOUND] 텍스트로 반환한다.
        # 이는 실패가 아니라 정상적인 '0건' 이므로 빈 결과로 처리.
        if is_not_found(str(exc)):
            return [], None
        return [], SearchError(scope="law", message=str(exc))
    if is_not_found(text):
        return [], None
    return parse_search_law(text), None


async def _run_search_decisions(
    client: httpx.AsyncClient, query: str, limit: int
) -> tuple[list[SearchHit], SearchError | None]:
    try:
        text = await call_tool(
            "search_decisions",
            {"domain": "precedent", "query": query, "display": limit},
            client=client,
        )
    except MCPError as exc:
        if is_not_found(str(exc)):
            return [], None
        return [], SearchError(scope="decision", message=str(exc))
    if is_not_found(text):
        return [], None
    return parse_search_precedents(text), None


@app.get("/search", response_model=SearchResponse)
async def api_search(
    q: str = Query(..., min_length=1, max_length=100, description="검색 키워드"),
    limit: int = Query(10, ge=1, le=30, description="유형별 최대 결과 수"),
) -> SearchResponse:
    query = q.strip()
    if not query:
        raise HTTPException(status_code=400, detail="검색어를 입력하세요.")

    async with httpx.AsyncClient() as client:
        law_task = _run_search_law(client, query, limit)
        dec_task = _run_search_decisions(client, query, limit)
        (laws, law_err), (decs, dec_err) = await asyncio.gather(law_task, dec_task)

    results: list[SearchResultItem] = []
    # 법령을 먼저 노출 — 대부분의 쿼리에서 법령이 판례보다 우선 참조됨
    for hit in laws:
        results.append(SearchResultItem(**hit))
    for hit in decs:
        results.append(SearchResultItem(**hit))

    errors = [e for e in (law_err, dec_err) if e is not None]

    return SearchResponse(query=query, count=len(results), results=results, errors=errors)
