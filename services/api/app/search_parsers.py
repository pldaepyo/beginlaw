"""Text → structured JSON 파서.

korean-law-mcp 의 search_law / search_decisions 도구는 LLM 소비용 텍스트 블록을
반환한다. /api/search 는 구조화된 결과가 필요하므로 아래 파서로 핵심 필드를
추출한다. 출력 포맷 변경 시(툴 업그레이드) 이 파일만 수정하면 된다.
"""

from __future__ import annotations

import html
import re
from typing import Iterator, TypedDict

LAW_VIEWER_URL = "https://www.law.go.kr/LSW/lsInfoP.do"
PREC_VIEWER_URL = "https://www.law.go.kr/LSW/precInfoP.do"
LAW_GO_KR = "https://www.law.go.kr"


def _normalize_url(raw: str) -> str:
    """HTML 엔티티 디코딩 + 상대경로(`/DRF/...`) 를 법제처 절대 URL 로 정규화."""
    if not raw:
        return ""
    url = html.unescape(raw.strip())
    if url.startswith("/"):
        return f"{LAW_GO_KR}{url}"
    return url


class SearchHit(TypedDict, total=False):
    type: str
    title: str
    date: str
    summary: str
    sourceUrl: str
    id: str


def _format_date(raw: str) -> str:
    """'YYYYMMDD' 또는 'YYYY.MM.DD' 등을 'YYYY-MM-DD' 로 정규화."""
    digits = re.sub(r"\D", "", raw or "")
    if len(digits) == 8:
        return f"{digits[0:4]}-{digits[4:6]}-{digits[6:8]}"
    return raw.strip() if raw else ""


def parse_search_law(text: str) -> list[SearchHit]:
    """search_law 텍스트 출력을 파싱.

    예상 포맷:
      검색 결과 (총 N건[, 확장쿼리: "X"]):

      1. 법령명
         - 법령ID: XXX
         - MST: YYY
         - 공포일: YYYYMMDD
         - 구분: 법률
    """
    # "💡 다음:" 이후는 힌트이므로 컷
    body = text.split("💡", 1)[0]
    # 첫 헤더 라인 제거
    body = re.sub(r"^검색 결과.*?:\s*\n", "", body, count=1)

    hits: list[SearchHit] = []
    # 개별 아이템 블록: "1. 제목\n   - 법령ID: ...\n   - MST: ...\n   - 공포일: ...\n   - 구분: ..."
    pattern = re.compile(
        r"^\s*\d+\.\s+(?P<title>.+?)\s*\n"
        r"(?:\s+-\s+[^:\n]+:\s+[^\n]*\n){0,6}",
        re.MULTILINE,
    )
    for m in pattern.finditer(body):
        block = m.group(0)
        title = m.group("title").strip()
        law_id = _field(block, "법령ID")
        mst = _field(block, "MST")
        date = _format_date(_field(block, "공포일"))
        kind = _field(block, "구분")

        identifier = mst or law_id
        source_url = (
            f"{LAW_VIEWER_URL}?lsiSeq={mst}" if mst else f"{LAW_VIEWER_URL}?lsId={law_id}" if law_id else ""
        )
        hits.append(
            SearchHit(
                type="law",
                title=title,
                date=date,
                summary=f"{kind} · MST {mst}" if kind or mst else "",
                sourceUrl=source_url,
                id=identifier,
            )
        )
    return hits


def parse_search_precedents(text: str) -> list[SearchHit]:
    """search_decisions(domain=precedent) 텍스트를 파싱.

    예상 포맷:
      판례 검색 결과 (총 N건, 1페이지)[ [기간: ...]]:

      [판례일련번호] 판례명
        사건번호: ...
        법원: ...
        선고일: YYYYMMDD
        판결유형: ...
        링크: URL
    """
    body = text.split("💡", 1)[0]
    body = re.sub(r"^판례 검색 결과.*?:\s*\n", "", body, count=1)

    hits: list[SearchHit] = []
    for block in _split_blocks(body, start_marker=re.compile(r"^\[\d+\]")):
        header = re.match(r"^\[(?P<id>\d+)\]\s+(?P<title>.+)", block)
        if not header:
            continue
        case_no = _field(block, "사건번호")
        court = _field(block, "법원")
        date = _format_date(_field(block, "선고일"))
        verdict = _field(block, "판결유형")
        link = _field(block, "링크")
        summary_parts = [p for p in [court, case_no, verdict] if p and p != "N/A"]
        hits.append(
            SearchHit(
                type="decision",
                title=header.group("title").strip(),
                date=date,
                summary=" · ".join(summary_parts),
                sourceUrl=_normalize_url(link) or f"{PREC_VIEWER_URL}?precSeq={header.group('id')}",
                id=header.group("id"),
            )
        )
    return hits


def _field(block: str, label: str) -> str:
    m = re.search(rf"{re.escape(label)}\s*:\s*([^\n]*)", block)
    if not m:
        return ""
    value = m.group(1).strip()
    return "" if value in {"N/A", "알 수 없음", ""} else value


def _split_blocks(body: str, *, start_marker: re.Pattern[str]) -> Iterator[str]:
    current: list[str] = []
    for line in body.splitlines():
        if start_marker.match(line) and current:
            yield "\n".join(current)
            current = [line]
        else:
            current.append(line)
    if current:
        yield "\n".join(current)


def is_not_found(text: str) -> bool:
    """툴이 'NOT_FOUND' 시그널 또는 '결과가 없습니다' 메시지를 반환했는지 판정."""
    return "[NOT_FOUND]" in text or "검색 결과가 없습니다" in text
