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


async def _call_search(
    client: httpx.AsyncClient,
    *,
    tool: str,
    query: str,
    limit: int,
    parser,
    extra_args: dict | None = None,
) -> tuple[list[SearchHit], SearchError | None]:
    args = {"query": query, "display": limit}
    if extra_args:
        args.update(extra_args)
    try:
        text = await call_tool(tool, args, client=client)
    except MCPError as exc:
        # MCP 는 '결과 없음' 을 isError=true + [NOT_FOUND] 로 반환한다. 실패가 아니므로 빈 결과로 처리.
        if is_not_found(str(exc)):
            return [], None
        return [], SearchError(scope="law" if tool == "search_law" else "decision", message=str(exc))
    if is_not_found(text):
        return [], None
    return parser(text), None


def _merge_unique(sources: list[list[SearchHit]], limit: int) -> list[SearchHit]:
    seen: set[str] = set()
    merged: list[SearchHit] = []
    for bucket in sources:
        for hit in bucket:
            key = hit.get("id") or hit.get("title", "")
            if key and key not in seen:
                seen.add(key)
                merged.append(hit)
            if len(merged) >= limit:
                return merged
    return merged


async def _search_with_fallback(
    client: httpx.AsyncClient,
    *,
    tool: str,
    query: str,
    limit: int,
    parser,
    extra_args: dict | None = None,
) -> tuple[list[SearchHit], SearchError | None]:
    """전체 쿼리로 먼저 시도하고, 0건이면 토큰별 OR 검색으로 폴백.

    법제처 API 가 공백 구분 키워드를 AND 로 묶는 한계 보완. 예: '산업안전 과태료'
    → 0건 → '산업안전' + '과태료' 각각 조회 후 합집합.
    """
    hits, err = await _call_search(
        client, tool=tool, query=query, limit=limit, parser=parser, extra_args=extra_args
    )
    if hits or err:
        return hits, err

    tokens = [t for t in query.split() if len(t) >= 2]
    if len(tokens) <= 1:
        return [], None

    results: list[list[SearchHit]] = []
    for token in tokens[:3]:
        sub_hits, _ = await _call_search(
            client, tool=tool, query=token, limit=limit, parser=parser, extra_args=extra_args
        )
        if sub_hits:
            results.append(sub_hits)
    return _merge_unique(results, limit), None


async def _run_search_law(client: httpx.AsyncClient, query: str, limit: int) -> tuple[list[SearchHit], SearchError | None]:
    return await _search_with_fallback(
        client, tool="search_law", query=query, limit=limit, parser=parse_search_law
    )


async def _run_search_decisions(
    client: httpx.AsyncClient, query: str, limit: int
) -> tuple[list[SearchHit], SearchError | None]:
    return await _search_with_fallback(
        client,
        tool="search_decisions",
        query=query,
        limit=limit,
        parser=parse_search_precedents,
        extra_args={"domain": "precedent"},
    )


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
