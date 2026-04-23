# korean-law-mcp 도구 카탈로그 — BeginLaw 연동용

> 대상 레포: `chrisryugj/korean-law-mcp` (v3.5.x)
> 정리자: Researcher (부동산/리서치), 2026-04-22
> 원본 소스: `src/tool-registry.ts` · `docs/API.md` · `docs/ARCHITECTURE.md` · `docs/DEVELOPMENT.md` · `CLAUDE.md`
> 관련 이슈: [BEG-106](/BEG/issues/BEG-106), 부모 [BEG-105](/BEG/issues/BEG-105)

---

## 0. 개요 & 핵심 숫자

| 항목 | 값 |
|------|-----|
| 전체 등록 도구 | **92개** (`allTools[]`) — 이슈 제목의 "58개"는 옛 카운트, 실제는 92개 |
| MCP 노출 도구 | **16개** (`V3_EXPOSED`) |
| 내부 전문 도구 | **76개** — `discover_tools` + `execute_tool` 프록시 경유 |
| 체인 도구 | 8개 (`chain_*`) |
| 시나리오 | 7개 (`penalty`/`customs`/`manual`/`delegation`/`impact`/`timeline`/`compliance`) |
| 법제처 원 API | 41개 (`lawSearch.do`, `lawService.do`) |

**노출 전략**: 체인 8개 + 핵심 조회/검색 5개 + 통합 2개 + 메타 2개 + verify 1개 = **16개만 Claude/LLM에 직접 노출**. 나머지 76개는 2-step (discover → execute) 왕복으로 접근. (목적: 컨텍스트 윈도우 절약 + 체인 자동 라우팅 유도.)

**killer feature**: `verify_citations` — 사용자/AI가 쓴 텍스트에서 "민법 제750조" 같은 조문 인용을 추출, 법제처 DB에 실제로 존재하는지 교차검증. v3.5에서 추가. BeginLaw `/draft` 결과 후처리에 필수.

---

## 1. V3_EXPOSED 16개 도구 (MCP 직접 노출)

BeginLaw FastAPI 백엔드가 MCP 클라이언트로 접속하면 이 16개만 `ListTools` 응답에 포함된다.

### 1.1 체인 도구 (8개) — `/search` + `/draft` 주력

여러 API를 자동 조합해 복합 리서치를 한 번에. 단일 조회로 답이 되면 쓰지 말 것.

| 도구 | 주요 입력 | 응답 크기 (예상) | 시나리오 | BeginLaw UX |
|------|-----------|------------------|----------|-------------|
| `chain_full_research` | `query` (자연어) | 대(30~50KB) | `customs` | `/search` 폴백 (도메인 불명) |
| `chain_law_system` | `lawName` 또는 `mst` | 중(10~30KB) | `delegation`, `impact` | `/analyze` 법체계 파악 |
| `chain_action_basis` | `action` (처분명) | 중(15~30KB) | `penalty` | `/draft` 행정처분 이의제기 |
| `chain_dispute_prep` | `dispute` (쟁송명) | 대(30~50KB) | — | `/draft` 불복/소송 준비 |
| `chain_amendment_track` | `lawName`, `articleNo?` | 중(10~25KB) | `timeline` | `/analyze` 개정이력 추적 |
| `chain_ordinance_compare` | `topic` + `region?` | 중(15~30KB) | `compliance` | `/search` 조례 비교 연구 |
| `chain_procedure_detail` | `procedure` (절차명) | 중(15~30KB) | `manual` | `/search` 절차·서식 |
| `chain_document_review` | `text` (문서 본문) | 중(15~30KB) | — | `/analyze` 계약서 리스크 |

**시나리오 플래그**: 체인 도구는 `scenario` 파라미터로 전문 타겟팅.
- `penalty`: 과태료/과징금/영업정지 금액·1·2·3차 위반 기준 + 감경 판례 + 행심 인용률
- `customs`: 관세 3법(관세/FTA특례/대외무역) + 관세청 해석 + FTA 조약 + 조세심판 관세건
- `manual`: 훈령/예규/고시(내부지침) + 우리 지자체 조례 특칙 + FAQ 해석례 — 일선 공무원 매뉴얼용
- `delegation`: 위임은 있는데 미제정된 하위법령 감시(감사원용)
- `impact`: 법령 개정 시 연쇄 영향받는 하위법령/조례 탐지(입법영향평가용)
- `timeline`: 제정~현재 구간별 판례/해석례 시계열(소급적용 쟁점용)
- `compliance`: 상위법 적합성 검증(지자체 법제심사용) + 위헌/위법 선례 + 권익위 심판례

### 1.2 기본 법령 조회 (3개)

| 도구 | 용도 | 주요 입력 | 응답 크기 | BeginLaw UX |
|------|------|-----------|-----------|-------------|
| `search_law` | 법령명 키워드검색 → `lawId`, `mst` 확보 | `query` | 소(2~5KB, 최대 100건) | `/search` 진입 단계 |
| `get_law_text` | 조문 전문 조회 | `mst` or `lawId`, `jo?` | 중(5~20KB, 조문당 ≤5000자) | `/draft` 근거조문 인용 |
| `get_annexes` | 별표/서식 조회 + HWPX/HWP 본문 추출 | `lawName`, `bylSeq?` | 중~대 (HWP 표 Markdown 변환) | `/search` 금액·요건표, `/draft` 서식 |

### 1.3 통합 결정례 (2개)

17개 도메인을 단일 인터페이스로 통합. `domain` 파라미터로 타겟팅.

| 도구 | 용도 | 주요 입력 | 응답 크기 | BeginLaw UX |
|------|------|-----------|-----------|-------------|
| `search_decisions` | 17도메인 통합 검색 | `query`, `domain` | 중(5~20KB) | `/search` 판례/해석례 |
| `get_decision_text` | 17도메인 전문 조회 | `id`, `domain`, `full?` | 중(10~30KB, `full=false` 시 계단식 축약; 토큰 74% 감축) | `/draft` 판례 인용 |

**지원 도메인** (17개): `precedent`(판례) · `interpretation`(법령해석례) · `constitutional`(헌재) · `admin_appeal`(행심) · `tax_tribunal`(조세심판) · `customs_interpretation`(관세) · `ftc`(공정위) · `pipc`(개인정보위) · `nlrc`(노동위) · `acr`(권익위) · `appeal_review`(소청심사) · `acr_special_appeal`(권익위 특별) · `school_rule`(학칙) · `public_corp_rule`(공사공단) · `public_institution_rule`(공공기관) · `treaty`(조약) · `english_law`(영문법령)

### 1.4 메타 도구 (2개)

| 도구 | 용도 | 주요 입력 | BeginLaw UX |
|------|------|-----------|-------------|
| `discover_tools` | 76개 내부 도구 카테고리 검색 | `keyword?`, `category?` | 내부용 — 체인으로 부족할 때 |
| `execute_tool` | `discover_tools` 결과를 프록시 실행 | `tool_name`, `params` | 내부용 — 비노출 도구 호출 |

### 1.5 인용 검증 (1개) — Killer Feature

| 도구 | 용도 | 주요 입력 | 응답 크기 | BeginLaw UX |
|------|------|-----------|-----------|-------------|
| `verify_citations` | 텍스트 내 모든 법령 인용을 추출 → 법제처 DB 교차검증 | `text` (필수), `strict?` | 소~중(검증 결과 리스트) | **`/draft` 후처리 필수** — LLM 환각 방지 |

**BeginLaw 통합 패턴**:
```
/draft → LLM이 소장 초안 생성 → verify_citations(초안.text)
  → 존재하지 않는 조문 ['상법 제999조'] 검출 시 사용자에게 경고 또는 재생성
```

---

## 2. 76개 내부 전문 도구 (execute_tool 프록시 경유)

카테고리별로 분할. BeginLaw가 특정 도메인 직접 호출이 필요하면 `execute_tool`로.

### 2.1 법령 조회 상세 (10개)

| 도구 | 용도 | 주요 입력 |
|------|------|-----------|
| `get_article_detail` | 제38조 제2항 제3호 같은 항·호·목 단위 | `mst`/`lawId`, `jo`, `hang?`, `ho?`, `mok?` |
| `search_all` | 법령+행정규칙+자치법규 동시 검색 | `query` |
| `advanced_search` | 법령종류/부처/시행일 필터 | `query` + 필터 |
| `suggest_law_names` | 법령명 자동완성 | `partialName` |
| `get_law_tree` | 법령 목차 구조(편·장·절) | `mst`/`lawId` |
| `get_law_system_tree` | 상위법·하위법 관계 | `lawName` |
| `get_law_statistics` | 최근 개정 법령 TOP N | `days`, `topN` |
| `get_batch_articles` | 여러 조문 일괄 조회 | `mst`+`articles[]` 또는 `laws[]` |
| `get_article_with_precedents` | 조문 + 관련 판례 동시 | `mst`/`lawId`, `jo` |
| `parse_jo_code` / `get_law_abbreviations` | JO코드 변환 / 약칭 목록 | 유틸 |

### 2.2 판례 전용 (5개)

| 도구 | 용도 | 주요 입력 |
|------|------|-----------|
| `search_precedents` | 대법원 판례 검색 | `query` |
| `get_precedent_text` | 판례 전문 | `id` |
| `summarize_precedent` | 판례 요약 | `id` |
| `extract_precedent_keywords` | 키워드 추출 | `id` |
| `find_similar_precedents` | 유사 판례 | `id` or `query` |

**토큰 최적화**: `decision-compact.ts`의 `compactBody`/`densify`/`stripRepeatedSummary`/`compactLongSections` 후처리로 판례 본문 74% 감축. BeginLaw는 기본적으로 `full=false` 유지 권장.

### 2.3 법령해석례 (2개)

| 도구 | 용도 | 주요 입력 |
|------|------|-----------|
| `search_interpretations` | 법제처 해석례 검색 | `query` |
| `get_interpretation_text` | 해석례 전문 | `id` |

### 2.4 자치법규·조례 (6개)

| 도구 | 용도 | 주요 입력 |
|------|------|-----------|
| `search_ordinance` | 조례/규칙 검색 | `query` (지역명 포함 권장) |
| `get_ordinance` | 조례/규칙 전문 | `ordinSeq`, `jo?` |
| `get_linked_ordinances` | 법령 → 연계 자치법규 | `lawName`/`mst` |
| `get_linked_ordinance_articles` | 법령-조례 조문 연계 | `mst`, `jo` |
| `get_delegated_laws` | 위임법령(시행령/규칙 미제정) | `department?` |
| `get_linked_laws_from_ordinance` | 조례 → 상위법령 | `ordinSeq` |

**Fallback 패턴** (CLAUDE.md 근거):
```
search_ordinance("광진구 휴직") → 없음
  → search_law("지방공무원법") → mst 획득
  → get_law_text(mst, jo="006300") → 제63조(휴직)
```
BeginLaw는 `/search`에서 조례 miss 시 상위법 자동 체크아웃 로직 권장.

### 2.5 행정규칙 (3개)

| 도구 | 용도 | 주요 입력 |
|------|------|-----------|
| `search_admin_rule` | 훈령/예규/고시/지침 | `query`, `knd?`(1=훈령/2=예규/3=고시) |
| `get_admin_rule` | 행정규칙 전문 | `id` |
| `compare_admin_rule_old_new` | 행정규칙 신구법 비교 | `query` or `id` |

### 2.6 헌법재판소 / 행정심판 (4개)

| 도구 | 용도 | 주요 입력 |
|------|------|-----------|
| `search_constitutional_decisions` | 헌재 결정례 검색 | `query` |
| `get_constitutional_decision_text` | 헌재 결정례 전문 | `id` |
| `search_admin_appeals` | 행정심판례 검색 | `query` |
| `get_admin_appeal_text` | 행심 전문 | `id` |

### 2.7 조세·관세 (4개)

| 도구 | 용도 | 주요 입력 |
|------|------|-----------|
| `search_tax_tribunal_decisions` | 조세심판원 결정례 | `query`, `taxType?` |
| `get_tax_tribunal_decision_text` | 조세심판 전문 | `id` |
| `search_customs_interpretations` | 관세청 법령해석 | `query` |
| `get_customs_interpretation_text` | 관세 해석례 전문 | `id` |

### 2.8 위원회 결정문 (8개)

| 도구 | 용도 |
|------|------|
| `search_ftc_decisions` / `get_ftc_decision_text` | 공정거래위원회 |
| `search_pipc_decisions` / `get_pipc_decision_text` | 개인정보보호위원회 |
| `search_nlrc_decisions` / `get_nlrc_decision_text` | 중앙노동위원회 |
| `search_acr_decisions` / `get_acr_decision_text` | 국민권익위원회 |

### 2.9 학칙·공사공단·공공기관 규정 (6개)

| 도구 | 용도 |
|------|------|
| `search_school_rules` / `get_school_rule_text` | 학칙(대학교·고등학교) |
| `search_public_corp_rules` / `get_public_corp_rule_text` | 지방공사공단 |
| `search_public_institution_rules` / `get_public_institution_rule_text` | 공공기관 |

### 2.10 특별행정심판 (4개)

| 도구 | 용도 |
|------|------|
| `search_appeal_review_decisions` / `get_appeal_review_decision_text` | 소청심사(공무원 징계) |
| `search_acr_special_appeals` / `get_acr_special_appeal_text` | 권익위 특별행심 |

### 2.11 조약·영문법령·용어사전 (5개)

| 도구 | 용도 |
|------|------|
| `search_treaties` / `get_treaty_text` | 조약 (한/영 선택) |
| `search_english_law` / `get_english_law_text` | 영문 법령 |
| `search_legal_terms` | 법령용어 사전 |

### 2.12 법령용어 지식베이스 (7개)

| 도구 | 용도 |
|------|------|
| `get_legal_term_kb` | 법령용어 KB 검색 (동음이의어·용어관계) |
| `get_legal_term_detail` | 용어 상세정보 |
| `get_daily_term` | 일상용어(월세, 뺑소니) → 법령용어 매핑 |
| `get_daily_to_legal` / `get_legal_to_daily` | 일상↔법령 용어 매핑 |
| `get_term_articles` | 용어 사용 조문 목록 |
| `get_related_laws` | 용어 관련 법령 |

**BeginLaw 활용**: `/search` 입력이 "월세 못 받으면" 같은 일상어일 때 `get_daily_to_legal`로 "차임" → "민법 제618조" 매핑 → `search_law` 체인 구성 가능.

### 2.13 비교·이력·분석 (9개)

| 도구 | 용도 |
|------|------|
| `compare_old_new` | 신구법 대조표 |
| `get_three_tier` | 3단비교(법률-시행령-시행규칙) |
| `compare_articles` | 두 법령 조문 비교 |
| `get_article_history` / `get_law_history` | 조문/법령 개정 이력 |
| `get_historical_law` / `search_historical_law` | 연혁법령 |
| `get_external_links` | 법령 외부 참조 링크 |
| `parse_article_links` | 조문 내 법령 참조 추출 |

### 2.14 AI 검색·문서분석 (2개)

| 도구 | 용도 | BeginLaw UX |
|------|------|-------------|
| `search_ai_law` | 자연어로 조문 의미검색 | `/search` 자연어 대체 |
| `analyze_document` | 계약서/약관 리스크 탐지 (`risk-rules.ts` 기반) | `/analyze` 진입점 |

---

## 3. 시나리오 7종 상세 (chain 파라미터 전용)

체인 도구의 `scenario` 플래그로만 활성화. `src/tools/scenarios/*.ts` 7개 모듈 + `detectScenario()` 자동 감지.

| 시나리오 | 연동 체인 | 추가 수집 내용 | 타겟 사용자 | BeginLaw 매핑 |
|----------|-----------|---------------|-------------|---------------|
| `penalty` | `chain_action_basis` | 금액별표 + 1·2·3차 위반 + 감경 판례 + 행심 인용률 | 처분 담당 공무원·피처분자 | `/draft` 과태료 이의 |
| `customs` | `chain_full_research` | 관세 3법 + 관세청 해석 + FTA 조약 + 조세심판 | 수입업체·관세사 | `/search` 관세 |
| `manual` | `chain_procedure_detail` | 훈령/예규/고시 + 지자체 조례 특칙 + FAQ 해석 | 일선 공무원 | `/search` 절차 매뉴얼 |
| `delegation` | `chain_law_system` | 위임조문 vs 미제정 하위법령 | 감사원·입법감시 | `/analyze` 법체계 |
| `impact` | `chain_law_system` | 법령 개정 연쇄 영향 (하위법령/조례) | 입법영향평가 | `/analyze` 개정영향 |
| `timeline` | `chain_amendment_track` | 구간별 판례·해석례 시계열 | 소급적용 쟁점 | `/analyze` 이력 |
| `compliance` | `chain_ordinance_compare` | 위헌/위법 선례 + 권익위 심판례 | 지자체 법제심사 | `/analyze` 조례 적합성 |

**자동 감지**: `query`에 특정 키워드 있으면 자동 매핑 (예: "과태료" → `penalty`, "관세" → `customs`). 명시 지정도 가능.

---

## 4. BeginLaw UX 매핑 요약 (/search, /draft, /analyze)

### 4.1 `/search` — 질문 → 법령·판례 검색

**기본 파이프라인**:
```
입력 → search_law (법령명 명확) or chain_full_research (자연어)
     → search_decisions (판례·해석례) 병렬
     → get_law_text + get_decision_text로 필요한 전문 pull
```

**주력 도구**: `chain_full_research`, `search_law`, `search_decisions`, `search_ai_law`(자연어), `search_ordinance`(지역명 포함 시)

### 4.2 `/draft` — 소장/답변서/이의신청서 작성

**기본 파이프라인**:
```
사용자 상황 입력 → chain_action_basis(처분) or chain_dispute_prep(소송)
  → get_law_text (근거조문) + get_decision_text (유사 판례)
  → LLM 초안 생성
  → verify_citations (초안.text) ← 필수 후처리
  → 검증 실패 인용 교체 or 재생성
```

**주력 도구**: `chain_action_basis`, `chain_dispute_prep`, `get_law_text`, `get_decision_text`, `get_annexes`(서식), `verify_citations`

### 4.3 `/analyze` — 문서 리스크 분석 & 법체계 파악

**파이프라인 A (문서 분석)**:
```
계약서 text → chain_document_review
  → analyze_document (리스크 탐지)
  → 탐지 조항별로 search_law + search_decisions
  → 리스크 리포트
```

**파이프라인 B (법체계 파악)**:
```
법령명 → chain_law_system (scenario=delegation or impact)
  → 3단비교 + 위임조문 + 하위법령 + 별표
  → 체계도 반환
```

**주력 도구**: `chain_document_review`, `analyze_document`, `chain_law_system`, `chain_amendment_track`(개정 이력), `chain_ordinance_compare`(조례 적합성)

---

## 5. BeginLaw 클라이언트 고려사항 (인프라)

### 5.1 API 키 흐름 (LAW_OC)

- **필수 환경변수**: `LAW_OC` = 법제처 OpenAPI 키 (https://open.law.go.kr/LSO/openApi/guideResult.do)
- **요청별 격리**: `lib/session-state.ts`의 AsyncLocalStorage로 HTTP 요청마다 API 키 분리 (race condition 방지)
- **로그 보호**: `lib/fetch-with-retry.ts`의 `maskSensitiveUrl()`로 URL 내 API 키 마스킹. BeginLaw가 에러 로그 릴레이할 때 원본 URL 노출 금지
- **HTTP 에러 응답**: `http-server.ts`의 `scrubError()` 경유 → 키 누출 차단

**BeginLaw 연동 옵션**:
1. **Fly.io 원격 호출**: `https://korean-law-mcp.fly.dev/mcp` (MCP StreamableHTTP stateless) — 단일 공용 API 키, rate limit 공유
2. **자체 호스팅 (권장)**: 각 BeginLaw 환경에서 Docker 구동 + 별도 `LAW_OC` 주입. 법제처 계정 분리 시 권장
3. **요청별 동적 키**: MCP 클라이언트가 `apiKey` 파라미터 전달 → session-state가 해당 요청에만 적용 (문서 미확인 — 코드는 지원하지만 BeginLaw 용례는 팀 확정 필요)

### 5.2 LRU 캐시 특성

| 구분 | TTL | 비고 |
|------|-----|------|
| 검색 결과 | 1시간 | `cache.ts` LRU, 최대 100 엔트리 |
| 법령 전문 | 24시간 | 동일 캐시, 만료 우선 eviction |
| `lawtext:` 네임스페이스 | — | `law-text.ts` 전용, 문자열 키 |
| `batch:` 네임스페이스 | — | `batch-articles.ts` 전용, JSON 객체 키 |

**BeginLaw 주의**:
- **캐시 warm-up 불가**: 첫 호출은 법제처 API 원점. 사용자 체감 지연 최소화 위해 인기 법령(민법·상법·근로기준법) 프리로드 스크립트 고려
- **캐시 키 충돌 금지**: 타입이 다른 네임스페이스에 같은 키 쓰지 말 것 (CLAUDE.md 규칙 10)
- **Fly.io auto-suspend**: 256MB 메모리, suspend 시 캐시 소실. BeginLaw가 꾸준히 healthcheck 찌르면 suspend 방지 가능

### 5.3 응답 크기 한계

| 제한 | 값 |
|------|-----|
| 모든 도구 최종 응답 | `truncateResponse()` 50KB 제한 |
| 조문 내용 | 5,000자 |
| 판례 전문 | 10,000자 |
| 검색 결과 | 100건 |

**BeginLaw 주의**: 체인 도구는 섹션 다수 결합 → 50KB 근접. LLM에 그대로 투입 시 컨텍스트 낭비 위험. `/search` UX에서 검색 결과만 필요하면 개별 `search_*` 도구가 효율적.

### 5.4 네트워크 내성

- **타임아웃**: 30초 (`fetch-with-retry.ts`)
- **재시도**: 3회 지수 백오프
- **Rate limit**: `RATE_LIMIT_RPM` 환경변수 (기본 60 req/min IP당)
- **CORS**: `CORS_ORIGIN` (기본 `*`, 프로덕션 명시 권장)
- **Body limit**: `MCP_BODY_LIMIT` 기본 `100kb`

**BeginLaw 주의**: 체인 도구는 내부에서 5~10회 API 호출 → 단일 체인 한 번이 rate limit 상당 부분 소진. 고트래픽 환경은 자체 호스팅 권장.

### 5.5 v3.5 후처리 축약 (토큰 절감)

`decision-compact.ts` → `compactLongSections` 후처리가 판례/해석례 본문 74% 감축.

- `full=false` (기본) → 축약본 반환
- `full=true` → 원본 반환 (특수용도)

**BeginLaw 주의**: LLM 소비용은 `full=false`, 사용자에게 원문 보여줄 때만 `full=true`. 자체 compact 미구현 도메인은 `unified-decisions.ts`의 `ALREADY_COMPACTED` set 기준으로 자동 편입.

---

## 6. 미확인·추측 금지 항목 (제약 준수)

다음은 본 정리 시점에 확인되지 않아 BeginLaw 구현 전 레포 코드/이슈에서 재확인 필요:

- **`chain_*` 정확한 Zod 입력 스키마**: 본 문서는 `tool-registry.ts`의 설명 주석 기반. 실제 파라미터명/타입은 각 체인의 `*Schema` 정의(`src/tools/chains.ts`)에서 확인 필요 — **문서 미확인**
- **`scenario` 자동감지 키워드 매핑 규칙**: `tools/scenarios/index.ts`의 `detectScenario()` 로직 상세 — **문서 미확인** (필요 시 별도 태스크로 파싱)
- **`verify_citations` strict 모드 정확한 동작**: `tools/verify-citations.ts` 소스 직접 확인 필요 — **문서 미확인**
- **요청별 API 키 주입 방법**: MCP 프로토콜상 `apiKey` 파라미터 경로가 모든 도구에 노출되는지, 환경변수만 쓸지 — BeginLaw 팀 아키텍처 결정 필요
- **각 도구별 정확한 응답 크기**: 법제처 실호출 없이는 추정치. 본 문서의 "응답 크기" 열은 50KB 절대 상한 기준의 경험적 구간 — **실호출 벤치마크는 BEG-108/BEG-109 구현 단계에서**

---

## 7. 참조 및 다음 단계

- **소스 위치**: `src/tool-registry.ts:75-677` (`allTools[]`), `src/tool-registry.ts:714-723` (`V3_EXPOSED`)
- **체인 구현**: `src/tools/chains.ts`, `src/tools/scenarios/index.ts` + 7개 시나리오 모듈
- **인용 검증**: `src/tools/verify-citations.ts`
- **문서**: `docs/API.md`, `docs/ARCHITECTURE.md`, `docs/DEVELOPMENT.md`, `CLAUDE.md`
- **관련 이슈**:
  - [BEG-108](/BEG/issues/BEG-108) MODEL_STRATEGY — 본 문서 4.2절 `verify_citations` 연동 근거
  - [BEG-109](/BEG/issues/BEG-109) FEATURES — 본 문서 4절 `/search`·`/draft`·`/analyze` 매핑 근거
- **Phase 1 이관**: Z2 repo 생성 시 본 문서를 `docs/mcp-tools-reference.md`로 이관
