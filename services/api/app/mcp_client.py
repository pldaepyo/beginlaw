"""MCP Streamable HTTP client.

Minimal JSON-RPC wrapper for korean-law-mcp (stateless streamable-http).
지원: tools/call. initialize 불필요 — 서버가 stateless 모드로 매 요청마다
fresh server/transport 를 생성한다.
"""

from __future__ import annotations

import json
import os
import uuid
from typing import Any, Dict

import httpx

MCP_URL = os.environ.get("MCP_URL", "http://beginlaw-mcp:3040/mcp")
MCP_TIMEOUT_SECONDS = float(os.environ.get("MCP_TIMEOUT_SECONDS", "15"))


class MCPError(Exception):
    """MCP tool 호출 실패를 나타내는 도메인 에러."""

    def __init__(self, message: str, *, code: int | None = None) -> None:
        super().__init__(message)
        self.code = code


def _parse_sse(body: str) -> Dict[str, Any]:
    """SSE 스트림에서 첫 data 이벤트의 JSON을 추출."""
    data_lines: list[str] = []
    for line in body.splitlines():
        if line.startswith("data:"):
            data_lines.append(line[len("data:") :].lstrip())
        elif not line.strip() and data_lines:
            break
    if not data_lines:
        raise MCPError("MCP SSE 응답 파싱 실패: data 이벤트 없음")
    return json.loads("\n".join(data_lines))


async def call_tool(
    name: str,
    arguments: Dict[str, Any],
    *,
    client: httpx.AsyncClient | None = None,
) -> str:
    """MCP tools/call 을 호출하고 첫 번째 text content 를 반환."""
    payload = {
        "jsonrpc": "2.0",
        "id": str(uuid.uuid4()),
        "method": "tools/call",
        "params": {"name": name, "arguments": arguments},
    }
    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json, text/event-stream",
    }

    async def _do(c: httpx.AsyncClient) -> httpx.Response:
        return await c.post(MCP_URL, json=payload, headers=headers, timeout=MCP_TIMEOUT_SECONDS)

    if client is None:
        async with httpx.AsyncClient() as owned:
            response = await _do(owned)
    else:
        response = await _do(client)

    if response.status_code >= 400:
        raise MCPError(
            f"MCP HTTP {response.status_code}: {response.text[:200]}",
            code=response.status_code,
        )

    content_type = response.headers.get("content-type", "")
    if "text/event-stream" in content_type:
        data = _parse_sse(response.text)
    else:
        data = response.json()

    if "error" in data:
        err = data["error"]
        raise MCPError(err.get("message", "알 수 없는 MCP 에러"), code=err.get("code"))

    result = data.get("result") or {}
    if result.get("isError"):
        content = result.get("content") or []
        text = next(
            (c.get("text") for c in content if isinstance(c, dict) and c.get("type") == "text"),
            "도구 호출에 실패했습니다.",
        )
        raise MCPError(text)

    content = result.get("content") or []
    for item in content:
        if isinstance(item, dict) and item.get("type") == "text" and isinstance(item.get("text"), str):
            return item["text"]

    raise MCPError("MCP 응답에 text content 가 없습니다.")
