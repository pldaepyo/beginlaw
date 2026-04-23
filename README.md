# BeginLaw

한국 법률 리서치 · 소장 작성 서비스 (Phase 1-A 부트스트랩)

```
사용자 → Next.js (:3030) → FastAPI (:5040) → korean-law-mcp (:3040) → 법제처 Open API
```

- `beginlaw-web` — Next.js 15 UI (호스트 포트 **3030**)
- `beginlaw-api` — FastAPI MCP 클라이언트 + Anthropic 프록시 (호스트 포트 **5040**)
- `beginlaw-mcp` — [korean-law-mcp](https://github.com/chrisryugj/korean-law-mcp) Streamable HTTP 래퍼 (호스트 포트 **3040**)

## Quick Start (1 command)

```bash
cp .env.example .env.local
# .env.local 편집: LAW_OC=beginlaw, ANTHROPIC_API_KEY=sk-ant-xxx
docker compose up -d --build
```

검증:

```bash
curl http://localhost:3040/health          # beginlaw-mcp
curl http://localhost:5040/health          # beginlaw-api
curl http://localhost:3030                  # beginlaw-web 랜딩
curl "http://localhost:5040/search?q=전세%20보증금%20반환"  # 통합 검색 API
# 브라우저: http://localhost:3030/search?q=전세%20보증금%20반환
```

## 구조

```
beginlaw/
├── compose.yml                  # 3-tier 오케스트레이션
├── .env.example                 # 환경변수 플레이스홀더
├── services/
│   ├── web/                     # Next.js 15 UI
│   ├── api/                     # FastAPI 백엔드
│   └── mcp/                     # korean-law-mcp 래퍼 (빌드 시 upstream clone)
├── docs/                        # Phase 0 설계 문서 미러
│   ├── architecture.md          # BEG-107
│   ├── model-strategy.md        # BEG-108
│   ├── features.md              # BEG-109
│   └── mcp-tools-reference.md   # BEG-106
└── .github/workflows/build.yml  # GHCR 3-image 파이프라인
```

## 포트

| 서비스 | Host | Container |
|--------|------|-----------|
| beginlaw-web | 3030 | 3030 |
| beginlaw-api | 5040 | 5040 |
| beginlaw-mcp | 3040 | 3040 |

회피 포트 12종(3000/4000/5001-5003/5005/5010/5011/5021/5678/8190/3100)과 충돌 없음.

## 환경변수

- `LAW_OC` — 법제처 Open API 식별자 (공개 문자열, 기본 `beginlaw`)
- `ANTHROPIC_API_KEY` — Anthropic API 키 (API 서비스에만 주입, 절대 커밋 금지)

## GHCR 이미지

- `ghcr.io/pldaepyo/beginlaw-web:latest`
- `ghcr.io/pldaepyo/beginlaw-api:latest`
- `ghcr.io/pldaepyo/beginlaw-mcp:latest`

`main` 푸시 또는 `v*` 태그에서 자동 빌드(`.github/workflows/build.yml`).

## Phase 1-C.1 — /search 통합 검색 (현재)

- `beginlaw-web` 에 `/search` 페이지 추가. 법령·판례를 단일 화면에서 카드 리스트로 렌더링.
- `beginlaw-api` 에 `GET /search?q=<키워드>&limit=<N>` 엔드포인트 추가. `korean-law-mcp` 의 `search_law` + `search_decisions(domain=precedent)` 를 병렬 호출해 통합.
- LLM 불필요 (ANTHROPIC_API_KEY 무관). 법제처 공개 API 만 사용.
- 변호사법 §109 고지 배너 및 결과 하단 주의 문구 유지.

## 다음 단계 (Phase 1-C.2+)

LLM 요약·쟁점 추출(`/draft`, `/analyze` 페이지 및 API)은 ANTHROPIC_API_KEY 수령 후 별도 이슈에서 구현한다.

## Credits

- MCP 원본: [chrisryugj/korean-law-mcp](https://github.com/chrisryugj/korean-law-mcp) (MIT)
- 설계 문서: Phase 0 (BEG-105 하위)

## License

MIT — `LICENSE` 참조.
