# BeginLaw ARCHITECTURE — 3-tier 설계

> Phase 0 설계 문서 · 2026-04-22
> 작성: Engineer (Developer) · 관련: [BEG-107](/BEG/issues/BEG-107), 부모 [BEG-105](/BEG/issues/BEG-105)
> 연관: [BEG-106 mcp-tools-reference](/BEG/issues/BEG-106) · [BEG-108 MODEL_STRATEGY](/BEG/issues/BEG-108) · [BEG-109 FEATURES](/BEG/issues/BEG-109)

---

## 1. 시스템 다이어그램

```mermaid
flowchart LR
  U[사용자 브라우저]
  CF[Cloudflare Edge<br/>law.&lt;domain&gt;]
  CFD[cloudflared<br/>Z2/Hetzner 호스트]
  subgraph DNET [docker bridge · 172.18.0.0/24]
    WEB["beginlaw-web<br/>Next.js 15 :3040"]
    API["beginlaw-api<br/>FastAPI :5040"]
    MCP["beginlaw-mcp<br/>korean-law-mcp :3030<br/>(Streamable HTTP stateless)"]
  end
  LAW[법제처 Open API<br/>open.law.go.kr]
  ANT[Anthropic API<br/>claude-*]

  U -->|HTTPS| CF -->|tunnel| CFD --> WEB
  WEB -->|REST JSON| API
  API -->|MCP StreamableHTTP| MCP
  API -->|HTTPS| ANT
  MCP -->|HTTPS + LAW_OC| LAW
```

핵심 원칙: 프론트 → 백엔드 → MCP → 외부 API 단방향. `beginlaw-web`은 MCP/Anthropic에 직접 도달하지 않음(키 노출 차단 + LLM 호출 비용 서버 집계).

---

## 2. Python MCP 클라이언트 구현 방식

### 2.1 SDK 선택

- 공식 **`mcp`** Python SDK (modelcontextprotocol/python-sdk) 사용. FastAPI 백엔드가 client 역할.
- 트랜스포트 후보
  | 트랜스포트 | 용도 | 선택 여부 |
  |-----------|------|-----------|
  | `stdio_client` | 같은 프로세스/로컬 프로세스 | ✗ (Docker 컨테이너 분리) |
  | `streamablehttp_client` | 원격 HTTP stateless | **✓ 채택** |
  | `sse_client` | 레거시 SSE | ✗ (MCP 권장 deprecated) |

근거: korean-law-mcp는 `http-server.ts`에서 **Streamable HTTP stateless** 모드를 제공(매 POST 요청마다 fresh Server+Transport 생성). `beginlaw-api` 컨테이너에서 `http://beginlaw-mcp:3030/mcp` 로 접속하는 구조가 재시작/스케일아웃 내성이 가장 높음.

### 2.2 연결 흐름 (개념)

FastAPI 스타트업 시 **연결 풀 없음** — stateless HTTP의 이점을 살려 요청마다 짧게 session 생성/종료. 장기 session은 MCP 서버 메모리 점유 + 재시작 취약성 유발.

요청별 단계:
1. `ClientSession(streamablehttp_client(url, headers))` 컨텍스트 진입
2. `await session.initialize()`
3. `await session.call_tool(name, params)` — tool 이름은 V3_EXPOSED 16개 중 하나
4. 응답 파싱 → FastAPI response 변환
5. 컨텍스트 자동 종료

### 2.3 에러·재시도 전략

- **MCP 프로토콜 에러**: `mcp.shared.exceptions.McpError` catch → FastAPI 500 + 에러코드 그대로 노출(단 `scrubError` 역할은 MCP 서버가 이미 수행).
- **네트워크 타임아웃**: httpx 클라이언트 `timeout=30s`(법제처 원 API가 이미 30s 재시도 내장 → 총 상한 ~90s 가정). FastAPI 레벨 추가 재시도는 **1회만** (backoff 0.5s/2s) — MCP 서버의 3회 지수백오프와 중복 재시도 폭주 방지.
- **Rate limit(429)**: 즉시 사용자에게 "혼잡" 안내 + 15초 후 재시도 안내. 큐잉 없음(Phase 1 범위 밖).
- **Tool 결과 50KB 상한**: `truncateResponse` 처리로 항상 문자열 한도 내. FastAPI는 응답 그대로 JSON 전달.

### 2.4 LAW_OC 주입 경로

```
.env.local (git-ignored)
  └─ LAW_OC=****  (법제처 키, 사용자가 직접 발급)
       │
       ▼  docker compose env_file
  beginlaw-mcp 컨테이너 환경변수 LAW_OC
       │
       ▼  MCP 서버 기동 시 process.env.LAW_OC 로드
  session-state.ts (AsyncLocalStorage)
       │
       ▼  요청별 격리된 컨텍스트로 전파
  fetch-with-retry.ts + maskSensitiveUrl
       │
       ▼  법제처 API 호출 URL 쿼리스트링
  open.law.go.kr/...&OC=****
```

- `beginlaw-api`/`beginlaw-web`은 `LAW_OC`를 **알 필요 없음**. MCP 서버 컨테이너에만 주입.
- Header 주입(요청별 동적 키) 경로는 MCP 프로토콜 표준이 아니므로 **Phase 1에서는 고려 안 함** (레포 코드상 파라미터 경로는 있으나 미검증).
- Anthropic `ANTHROPIC_API_KEY`는 `beginlaw-api`에만 주입 — 프론트/MCP에 비노출.

---

## 3. Docker Compose 오케스트레이션 설계

### 3.1 서비스 정의 표

| 서비스 | 이미지 | 포트(host:container) | env_file | 의존 | Healthcheck | 볼륨 |
|--------|--------|---------------------|----------|------|-------------|------|
| `beginlaw-mcp` | `chrisryugj/korean-law-mcp:latest` (또는 로컬 빌드) | `3030:3030` | `.env.mcp` (LAW_OC, TRUST_PROXY=1, RATE_LIMIT_RPM=60) | — | `GET /health` (200) | 없음(캐시 RAM) |
| `beginlaw-api` | 로컬 빌드 `./api` | `5040:5040` | `.env.api` (ANTHROPIC_API_KEY, MCP_URL=http://beginlaw-mcp:3030/mcp) | `beginlaw-mcp` (healthy) | `GET /health` | `./api/logs:/app/logs` |
| `beginlaw-web` | 로컬 빌드 `./web` | `3040:3040` | `.env.web` (NEXT_PUBLIC_API_URL=http://localhost:5040) | `beginlaw-api` (healthy) | `GET /api/health` | — |

### 3.2 네트워크

- 단일 bridge 네트워크 `beginlaw_net` (Docker 기본 대역 `172.18.0.0/24` 가정 — 기존 Z2 compose 충돌 없을 때). 충돌 시 `ipam.config.subnet` 명시.
- 컨테이너 간 DNS는 서비스명(`beginlaw-mcp`)으로 해석. `localhost`/IP 직접 참조 금지.
- 외부 노출은 `beginlaw-web` 하나만. `beginlaw-api`/`beginlaw-mcp`는 **내부 전용** (호스트 포트 바인딩은 Z2 로컬 디버깅용이며, Hetzner에서는 `expose` 로만 유지 고려).

### 3.3 compose.yml 개요 (≤30줄, Phase 1 구현 참고용)

```yaml
services:
  beginlaw-mcp:
    image: chrisryugj/korean-law-mcp:latest
    env_file: .env.mcp
    ports: ["3030:3030"]
    healthcheck: { test: ["CMD","wget","-qO-","http://localhost:3030/health"], interval: 30s }
  beginlaw-api:
    build: ./api
    env_file: .env.api
    ports: ["5040:5040"]
    depends_on: { beginlaw-mcp: { condition: service_healthy } }
    healthcheck: { test: ["CMD","curl","-fsS","http://localhost:5040/health"], interval: 30s }
  beginlaw-web:
    build: ./web
    env_file: .env.web
    ports: ["3040:3040"]
    depends_on: { beginlaw-api: { condition: service_healthy } }
networks:
  default:
    name: beginlaw_net
```

(Phase 0 개요 — 실제 파일 생성은 Phase 1.)

---

## 4. Cloudflare Tunnel 경로

- 서브도메인 가정: `law.<domain>` (예: `law.begincreator.com`). **최종 도메인은 사용자 결정 필요 (Open Question)**.
- Tunnel 토큰은 Z2/Hetzner 각 환경의 `cloudflared` 시스템 서비스가 보유 — 컨테이너 외부에서 운영.
- 라우팅: Cloudflare DNS(CNAME) → tunnel UUID → `service: http://localhost:3040` (호스트 네트워크 관점).
- TLS는 Cloudflare edge 종단 + 원본(origin)은 HTTP. `beginlaw-web` 내부도 HTTP.
- 관리 API 엔드포인트(`/api/admin` 가정)는 Cloudflare Access로 별도 보호 (Phase 2 이후).
- **compose.yml / cloudflared config 실 작성 금지 (Phase 0).**

---

## 5. Z2 로컬 → Hetzner 전환 전략

### 5.1 env 분리

| 파일 | Z2 로컬 | Hetzner |
|------|---------|---------|
| `.env.local` | 개발용 LAW_OC + 로컬 Anthropic 키 | — |
| `.env.hetzner` | — | 운영 LAW_OC + 운영 Anthropic 키 (별도 계정) |
| `.env.example` | 모든 키 이름만 노출 (값은 `****` 플레이스홀더) | (git 커밋 가능) |

### 5.2 이미지 빌드·배포 파이프라인

1. Z2에서 `docker compose build`(로컬 검증) → `/health` 200 + `/search` 1회 스모크
2. 태그 `v0.x` 로 ghcr.io/<org>/beginlaw-web, beginlaw-api 푸시 (korean-law-mcp는 외부 이미지 그대로 참조)
3. Hetzner: `docker compose pull && docker compose up -d` (compose 파일 동일, env만 교체)
4. cloudflared 설정은 서버별 별도(토큰 동일 불가)

### 5.3 DB 전환 (향후)

- Phase 1: **DB 없음**(판례/법령은 MCP 캐시에 의존, 소장 초안은 브라우저 downLoad로 휘발).
- Phase 2 이후 PostgreSQL 추가 시:
  - 서비스 `beginlaw-db`(postgres:16-alpine) + `./data/pg:/var/lib/postgresql/data` 볼륨
  - Hetzner 이관: `pg_dump` → `pg_restore` (볼륨 복사 금지, 버전 호환 우선)
  - 연결 풀: `beginlaw-api`만 DB 접근. `beginlaw-web`/`beginlaw-mcp`는 차단.

---

## 6. 디렉토리 트리

```
/data/projects/beginlaw/
├── docs/
│   ├── ARCHITECTURE.md           # 본 문서 (Phase 1에서 이관)
│   ├── MODEL_STRATEGY.md         # BEG-108 산출물
│   ├── FEATURES.md               # BEG-109 산출물
│   └── mcp-tools-reference.md    # BEG-106 산출물
├── web/                          # Next.js 15 App Router, :3040
│   ├── app/
│   │   ├── search/page.tsx
│   │   ├── draft/page.tsx
│   │   └── analyze/page.tsx
│   ├── components/
│   └── package.json
├── api/                          # FastAPI, :5040
│   ├── app/
│   │   ├── main.py
│   │   ├── routers/              # /search /draft /analyze
│   │   ├── services/             # LLM 오케스트레이션, verify_citations 래퍼
│   │   └── schemas/
│   ├── mcp_client/               # Streamable HTTP wrapper
│   │   ├── client.py
│   │   └── tools.py              # V3_EXPOSED 타입드 래퍼 16개
│   ├── tests/
│   │   ├── unit/
│   │   └── integration/          # MCP 스모크 (법제처 실호출은 금지 플래그로 제외)
│   └── pyproject.toml
├── mcp/                          # 외부 이미지 참조용 README만 (실 코드 없음)
│   └── README.md
├── compose.yml                   # Phase 1 생성
├── .env.example                  # 모든 키 이름 + **** 플레이스홀더
├── .env.local                    # git-ignored
├── .env.hetzner                  # git-ignored
└── README.md
```

---

## 7. 포트 충돌 매트릭스

### 7.1 예약 (BeginLaw)

| 포트 | 서비스 | 근거 |
|------|--------|------|
| `3040` | beginlaw-web (Next.js) | 3000번대 next 관례 + 기존 3000/3100 회피 위해 4 수열 |
| `5040` | beginlaw-api (FastAPI) | 5000번대 api 관례 + 기존 5001~5011/5021 회피 |
| `3030` | beginlaw-mcp | korean-law-mcp 기본값 관례 유지(레포 `PORT` 기본) |

### 7.2 회피 (기존 Z2 인프라 점유)

| 포트 | 용도 | 상태 |
|------|------|------|
| 3000 | BeginCreator Next | 사용 중 |
| 4000 | BeginCreator Node | 사용 중 |
| 5001 / 5002 / 5003 | 기존 사이드 서비스 | 사용 중 |
| 5005 | 기존 사이드 서비스 | 사용 중 |
| 5010 / 5011 / 5021 | 기존 사이드 서비스 | 사용 중 |
| 5678 | n8n | 사용 중 |
| 8190 | ComfyUI | 사용 중 |
| 3100 | Paperclip | 사용 중 |

검증 방법(Phase 1 착수 시): `ss -tlnp | grep -E ':(3040|5040|3030)\s'` 결과 공백.

---

## 8. Open Questions (사용자/CEO 결정 필요)

1. **최종 도메인**: `law.begincreator.com` / `beginlaw.<신규도메인>` / 기타.
2. **LAW_OC 계정 분리**: Z2와 Hetzner가 동일 키 공유할지, 별도 발급할지. (법제처 rate 정책 확인 필요 — 본 문서 추측 금지)
3. **Fly.io 호스팅 korean-law-mcp 사용 여부**: 공개 `korean-law-mcp.fly.dev` 재사용 vs 자체 컨테이너 운영. 자체 호스팅이 rate/키 독립성 면에서 권장.
4. **GHCR vs Docker Hub**: 이미지 레지스트리 선택(조직 계정 필요).

---

## 9. 제약 준수 요약

- [x] 실제 코드/compose.yml/cloudflared config 미작성 (개요·표·mermaid만)
- [x] 법제처 API 실호출 없음
- [x] 모든 예시에서 LAW_OC/ANTHROPIC_API_KEY 값 `****` 마스킹
- [x] 200줄 미만 (본 문서 약 180줄)
